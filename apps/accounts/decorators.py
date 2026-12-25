from functools import wraps
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied
from django.shortcuts import redirect


def role_required(*allowed_roles):
    """Decorator enforcing authenticated, active, non-suspended user with an allowed role."""

    def decorator(view_func):
        @login_required
        @wraps(view_func)
        def _wrapped(request, *args, **kwargs):
            user = request.user
            if user.is_suspended or not user.is_active or not user.is_account_activated:
                messages.error(request, 'Your account is inactive or suspended.')
                return redirect('accounts:login')
            if getattr(user, 'must_change_password', False):
                messages.warning(request, 'Please change your temporary password before continuing.')
                return redirect('accounts:force_password_change')
            if user.is_superuser and 'ADMIN' in allowed_roles:
                return view_func(request, *args, **kwargs)
            if user.role not in allowed_roles:
                raise PermissionDenied('You do not have permission to access this resource.')
            return view_func(request, *args, **kwargs)

        return _wrapped

    return decorator


admin_required = role_required('ADMIN')
teacher_required = role_required('TEACHER')
student_required = role_required('STUDENT')
