import base64
from datetime import timedelta
from io import BytesIO
import pyotp
import qrcode
from django.conf import settings
from django.contrib import messages
from django.contrib.auth import authenticate, login, logout, update_session_auth_hash
from django.contrib.auth.decorators import login_required
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from apps.notifications.services import notify_admins
from apps.security.models import SecurityLog, UserSession
from apps.security.utils import log_audit_event, log_security_event
from .decorators import admin_required
from .models import TeacherRegistrationRequest, User


def login_view(request):
    if request.user.is_authenticated:
        return redirect('accounts:redirect_dashboard')

    if request.method == 'POST':
        identifier = (request.POST.get('email') or request.POST.get('username') or '').strip()
        password = request.POST.get('password', '')
        candidate = User.objects.filter(email__iexact=identifier).first() or User.objects.filter(username=identifier).first()
        auth_username = candidate.username if candidate else identifier

        if candidate and candidate.is_locked():
            log_security_event(
                request,
                SecurityLog.EventType.ACCOUNT_LOCKED,
                severity=SecurityLog.Severity.WARNING,
                user=candidate,
                username_attempted=identifier,
                details='Login attempt while account is temporarily locked.',
            )
            messages.error(request, 'Account temporarily locked due to multiple failed attempts. Try again later.')
            return render(request, 'accounts/login.html')

        user = authenticate(request, username=auth_username, password=password)
        if user is None:
            if candidate:
                candidate.failed_login_attempts += 1
                max_attempts = getattr(settings, 'MAX_FAILED_LOGIN_ATTEMPTS', 5)
                if candidate.failed_login_attempts >= max_attempts:
                    lock_mins = getattr(settings, 'LOCKOUT_DURATION_MINUTES', 15)
                    candidate.locked_until = timezone.now() + timedelta(minutes=lock_mins)
                    candidate.save(update_fields=['failed_login_attempts', 'locked_until'])
                    log_security_event(
                        request,
                        SecurityLog.EventType.ACCOUNT_LOCKED,
                        severity=SecurityLog.Severity.CRITICAL,
                        user=candidate,
                        username_attempted=identifier,
                        details=f'Account locked for {lock_mins} minutes after {max_attempts} failed attempts.',
                    )
                else:
                    candidate.save(update_fields=['failed_login_attempts'])
                    sev = SecurityLog.Severity.WARNING if candidate.failed_login_attempts >= 3 else SecurityLog.Severity.INFO
                    log_security_event(
                        request,
                        SecurityLog.EventType.LOGIN_FAILED,
                        severity=sev,
                        user=candidate,
                        username_attempted=identifier,
                        details=f'Failed attempt #{candidate.failed_login_attempts}',
                    )
            else:
                log_security_event(
                    request,
                    SecurityLog.EventType.LOGIN_FAILED,
                    severity=SecurityLog.Severity.INFO,
                    username_attempted=identifier,
                    details='Unknown email/username login attempt.',
                )
            messages.error(request, 'Invalid email address or password.')
            return render(request, 'accounts/login.html')

        if user.is_suspended or not user.is_active:
            messages.error(request, 'Your account has been deactivated or suspended. Contact the administrator.')
            return render(request, 'accounts/login.html')

        if not user.is_account_activated:
            messages.warning(request, 'Please activate your account using your activation link first.')
            return render(request, 'accounts/login.html')

        # Reset failed attempts
        user.failed_login_attempts = 0
        user.locked_until = None
        user.save(update_fields=['failed_login_attempts', 'locked_until'])

        # Enforce 2FA if enabled
        if user.two_factor_enabled and user.totp_secret:
            request.session['pending_2fa_user_id'] = user.id
            return redirect('accounts:verify_2fa')

        login(request, user)
        log_security_event(
            request,
            SecurityLog.EventType.LOGIN_SUCCESS,
            severity=SecurityLog.Severity.INFO,
            user=user,
            details=f'Logged in as {user.role}',
        )
        return redirect('accounts:redirect_dashboard')

    return render(request, 'accounts/login.html')


def verify_2fa_view(request):
    user_id = request.session.get('pending_2fa_user_id')
    if not user_id:
        return redirect('accounts:login')
    user = get_object_or_404(User, pk=user_id)

    if request.method == 'POST':
        code = request.POST.get('code', '').strip()
        totp = pyotp.TOTP(user.totp_secret)
        if totp.verify(code, valid_window=1):
            request.session.pop('pending_2fa_user_id', None)
            login(request, user)
            log_security_event(
                request,
                SecurityLog.EventType.LOGIN_SUCCESS,
                severity=SecurityLog.Severity.INFO,
                user=user,
                details='2FA verified login.',
            )
            return redirect('accounts:redirect_dashboard')
        log_security_event(
            request,
            SecurityLog.EventType.TWO_FACTOR_FAILED,
            severity=SecurityLog.Severity.WARNING,
            user=user,
            details='Invalid 2FA TOTP code entered.',
        )
        messages.error(request, 'Invalid authentication code. Please try again.')

    return render(request, 'accounts/verify_2fa.html', {'target_user': user})


@admin_required
def setup_2fa_view(request):
    user = request.user
    if not user.totp_secret:
        user.totp_secret = pyotp.random_base32()
        user.save(update_fields=['totp_secret'])

    totp = pyotp.TOTP(user.totp_secret)
    uri = totp.provisioning_uri(name=user.email or user.username, issuer_name='School Management System')
    img = qrcode.make(uri)
    buf = BytesIO()
    img.save(buf, format='PNG')
    qr_b64 = base64.b64encode(buf.getvalue()).decode('utf-8')

    if request.method == 'POST':
        action = request.POST.get('action')
        if action == 'disable':
            user.two_factor_enabled = False
            user.save(update_fields=['two_factor_enabled'])
            log_audit_event(request, 'Disabled 2FA', 'User', user.id)
            messages.info(request, 'Two-factor authentication has been disabled.')
            return redirect('accounts:setup_2fa')

        code = request.POST.get('code', '').strip()
        if totp.verify(code, valid_window=1):
            user.two_factor_enabled = True
            user.save(update_fields=['two_factor_enabled'])
            log_audit_event(request, 'Enabled 2FA', 'User', user.id)
            messages.success(request, 'Two-factor authentication is now enabled!')
            return redirect('accounts:setup_2fa')
        messages.error(request, 'Invalid 6-digit code. Could not enable 2FA.')

    return render(request, 'accounts/setup_2fa.html', {'qr_b64': qr_b64, 'secret': user.totp_secret})


def logout_view(request):
    if request.user.is_authenticated and request.session.session_key:
        UserSession.objects.filter(session_key=request.session.session_key).update(is_active=False)
    logout(request)
    messages.info(request, 'You have been securely logged out.')
    return redirect('core:home')


@login_required
def redirect_dashboard(request):
    if getattr(request.user, 'must_change_password', False):
        return redirect('accounts:force_password_change')
    if request.user.is_admin_role:
        return redirect('core:admin_dashboard')
    if request.user.is_teacher_role:
        return redirect('teachers:dashboard')
    if request.user.is_student_role:
        return redirect('students:dashboard')
    return redirect('core:home')


@login_required
def force_password_change_view(request):
    if not getattr(request.user, 'must_change_password', False):
        return redirect('accounts:redirect_dashboard')
    if request.method == 'POST':
        new_pw = request.POST.get('new_password', '')
        confirm = request.POST.get('confirm_password', '')
        if len(new_pw) < 8:
            messages.error(request, 'Password must be at least 8 characters long.')
        elif new_pw != confirm:
            messages.error(request, 'Passwords do not match.')
        else:
            request.user.set_password(new_pw)
            request.user.must_change_password = False
            request.user.save()
            update_session_auth_hash(request, request.user)
            messages.success(request, 'Password updated successfully! Welcome to your dashboard.')
            return redirect('accounts:redirect_dashboard')
    return render(request, 'accounts/force_password_change.html')


def activate_account_view(request, token):
    user = get_object_or_404(User, activation_token=token)
    if request.method == 'POST':
        new_password = request.POST.get('password', '')
        confirm = request.POST.get('confirm_password', '')
        if len(new_password) < 8:
            messages.error(request, 'Password must be at least 8 characters long.')
        elif new_password != confirm:
            messages.error(request, 'Passwords do not match.')
        else:
            user.set_password(new_password)
            user.is_account_activated = True
            user.is_active = True
            user.save()
            messages.success(request, 'Your account is activated! You can now log in.')
            return redirect('accounts:login')
    return render(request, 'accounts/activate_account.html', {'target_user': user})


@login_required
def profile_view(request):
    if request.method == 'POST':
        action = request.POST.get('action')
        if action == 'update_profile':
            request.user.first_name = request.POST.get('first_name', '').strip()
            request.user.last_name = request.POST.get('last_name', '').strip()
            request.user.phone = request.POST.get('phone', '').strip()
            if request.FILES.get('avatar'):
                request.user.avatar = request.FILES['avatar']
            request.user.save()
            messages.success(request, 'Profile updated successfully.')
        elif action == 'change_password':
            current = request.POST.get('current_password', '')
            new_pw = request.POST.get('new_password', '')
            confirm = request.POST.get('confirm_password', '')
            if not request.user.check_password(current):
                messages.error(request, 'Current password is incorrect.')
            elif len(new_pw) < 8 or new_pw != confirm:
                messages.error(request, 'New password must be at least 8 characters and match confirmation.')
            else:
                request.user.set_password(new_pw)
                request.user.save()
                update_session_auth_hash(request, request.user)
                messages.success(request, 'Password changed successfully.')
        return redirect('accounts:profile')
    return render(request, 'accounts/profile.html')
