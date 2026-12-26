import secrets
import uuid
from datetime import date
from django.contrib import messages
from django.core.paginator import Paginator
from django.db.models import Count, Q
from django.http import HttpResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from apps.academics.models import AcademicClass, Course, Section, StudyResource, Subject, Timetable
from apps.accounts.decorators import admin_required
from apps.accounts.models import TeacherRegistrationRequest, User
from apps.attendance.models import Attendance
from apps.core.models import Announcement, ContactMessage, Facility, SchoolSettings
from apps.core.pdf_utils import generate_fee_receipt_pdf, generate_marksheet_pdf
from apps.examinations.models import Examination, Marks
from apps.fees.models import Fee, FeeStructure, Payment
from apps.notifications.models import Notification
from apps.security.models import AuditLog, BlockedIP, SecurityLog, UserSession
from apps.security.utils import log_audit_event
from apps.students.models import AdmissionApplication, Enrollment, StudentProfile
from apps.teachers.models import TeacherProfile


@admin_required
def admin_dashboard(request):
    from django.core.cache import cache

    context = cache.get('admin_dashboard_ctx_v1')
    if context is None:
        today = date.today()
        att_agg = Attendance.objects.filter(date=today).aggregate(
            total=Count('id'),
            present=Count('id', filter=Q(status__in=['PRESENT', 'LATE'])),
        )
        present_today = att_agg['present'] or 0
        total_today = att_agg['total'] or 0
        today_att_pct = round((present_today / total_today) * 100, 1) if total_today > 0 else 0

        context = {
            'total_students': StudentProfile.objects.count(),
            'total_teachers': TeacherProfile.objects.count(),
            'total_classes': AcademicClass.objects.count(),
            'total_courses': Course.objects.count(),
            'pending_admissions': AdmissionApplication.objects.filter(status='PENDING').count(),
            'today_present': present_today,
            'today_total': total_today,
            'today_att_pct': today_att_pct,
            'recent_activities': list(AuditLog.objects.select_related('user')[:10]),
            'security_alerts': list(SecurityLog.objects.filter(severity__in=['WARNING', 'CRITICAL'])[:8]),
        }
        cache.set('admin_dashboard_ctx_v1', context, timeout=30)
    return render(request, 'admin_panel/dashboard.html', context)


# ---------- A. STUDENT MANAGEMENT & ADMISSIONS ----------

@admin_required
def admin_students(request):
    if request.method == 'POST':
        action = request.POST.get('action')
        if action == 'add':
            username = request.POST.get('username', '').strip()
            email = request.POST.get('email', '').strip()
            password = request.POST.get('password', '').strip() or 'Student@123'
            if User.objects.filter(username=username).exists():
                messages.error(request, 'Username already exists.')
            else:
                user = User.objects.create_user(
                    username=username,
                    email=email,
                    password=password,
                    first_name=request.POST.get('first_name', '').strip(),
                    last_name=request.POST.get('last_name', '').strip(),
                    phone=request.POST.get('guardian_phone', '').strip(),
                    role=User.Role.STUDENT,
                    is_account_activated=True,
                )
                cls = AcademicClass.objects.filter(id=request.POST.get('academic_class') or None).first()
                sec = Section.objects.filter(id=request.POST.get('section') or None).first()
                adm_no = request.POST.get('admission_number', '').strip() or f"STU-{uuid.uuid4().hex[:6].upper()}"
                student = StudentProfile.objects.create(
                    user=user,
                    admission_number=adm_no,
                    father_name=request.POST.get('father_name', '').strip(),
                    date_of_birth=request.POST.get('date_of_birth') or '2010-01-01',
                    gender=request.POST.get('gender', 'M'),
                    guardian_phone=request.POST.get('guardian_phone', '').strip(),
                    address=request.POST.get('address', '').strip(),
                    academic_class=cls,
                    section=sec,
                )
                if cls:
                    Enrollment.objects.create(student=student, academic_class=cls, section=sec)
                log_audit_event(request, f'Added student {adm_no}', 'StudentProfile', student.id)
                messages.success(request, f'Student {user.get_full_name()} added successfully.')
        elif action == 'edit':
            student = get_object_or_404(StudentProfile, id=request.POST.get('student_id'))
            student.user.first_name = request.POST.get('first_name', '').strip()
            student.user.last_name = request.POST.get('last_name', '').strip()
            student.user.email = request.POST.get('email', '').strip()
            student.user.save()
            student.father_name = request.POST.get('father_name', '').strip()
            student.guardian_phone = request.POST.get('guardian_phone', '').strip()
            student.academic_class = AcademicClass.objects.filter(id=request.POST.get('academic_class') or None).first()
            student.section = Section.objects.filter(id=request.POST.get('section') or None).first()
            student.save()
            log_audit_event(request, f'Updated student {student.admission_number}', 'StudentProfile', student.id)
            messages.success(request, 'Student record updated.')
        elif action == 'toggle_active':
            student = get_object_or_404(StudentProfile, id=request.POST.get('student_id'))
            student.user.is_active = not student.user.is_active
            student.user.save(update_fields=['is_active'])
            log_audit_event(request, f'Toggled student active={student.user.is_active}', 'User', student.user.id)
            messages.info(request, f"Student account {'activated' if student.user.is_active else 'deactivated'}.")
        elif action == 'delete':
            student = get_object_or_404(StudentProfile, id=request.POST.get('student_id'))
            adm_no = student.admission_number
            student.user.delete()
            log_audit_event(request, f'Deleted student {adm_no}', 'StudentProfile', adm_no)
            messages.warning(request, f'Student {adm_no} deleted.')
        return redirect('core:admin_students')

    students = StudentProfile.objects.select_related('user', 'academic_class', 'section').all()
    q = request.GET.get('q', '').strip()
    class_filter = request.GET.get('class_id', '').strip()
    status_filter = request.GET.get('status', '').strip()

    if q:
        students = students.filter(
            Q(admission_number__icontains=q)
            | Q(user__first_name__icontains=q)
            | Q(user__last_name__icontains=q)
            | Q(user__username__icontains=q)
            | Q(user__email__icontains=q)
            | Q(father_name__icontains=q)
        )
    if class_filter:
        students = students.filter(academic_class_id=class_filter)
    if status_filter == 'active':
        students = students.filter(user__is_active=True, user__is_suspended=False)
    elif status_filter == 'inactive':
        students = students.filter(Q(user__is_active=False) | Q(user__is_suspended=True))

    paginator = Paginator(students, 15)
    page_obj = paginator.get_page(request.GET.get('page'))
    classes = AcademicClass.objects.all()
    sections = Section.objects.select_related('academic_class').all()
    return render(request, 'admin_panel/students.html', {
        'students': page_obj,
        'page_obj': page_obj,
        'classes': classes,
        'sections': sections,
        'q': q,
        'class_filter': class_filter,
        'status_filter': status_filter,
    })


@admin_required
def admin_student_detail(request, student_id):
    student = get_object_or_404(StudentProfile.objects.select_related('user', 'academic_class', 'section'), id=student_id)
    if request.method == 'POST':
        action = request.POST.get('action')
        if action == 'assign_class':
            cls = AcademicClass.objects.filter(id=request.POST.get('academic_class') or None).first()
            sec = Section.objects.filter(id=request.POST.get('section') or None).first()
            student.academic_class = cls
            student.section = sec
            student.save(update_fields=['academic_class', 'section'])
            if cls:
                Enrollment.objects.get_or_create(student=student, academic_class=cls, defaults={'section': sec})
            log_audit_event(request, f'Assigned class {cls} to student {student.admission_number}', 'StudentProfile', student.id)
            messages.success(request, 'Student class & section updated.')
        elif action == 'toggle_active':
            student.user.is_active = not student.user.is_active
            student.user.save(update_fields=['is_active'])
            log_audit_event(request, f'Toggled student active={student.user.is_active}', 'User', student.user.id)
            messages.info(request, f"Student account {'activated' if student.user.is_active else 'deactivated'}.")
        return redirect('core:admin_student_detail', student_id=student.id)

    marks = Marks.objects.filter(student=student).select_related('examination', 'subject')
    attendance = Attendance.objects.filter(student=student)[:30]
    fees = Fee.objects.filter(student=student)
    enrollments = Enrollment.objects.filter(student=student).select_related('academic_class', 'section')
    login_logs = SecurityLog.objects.filter(
        user=student.user, event_type__in=['LOGIN_SUCCESS', 'LOGIN_FAILED', 'ACCOUNT_LOCKED']
    )[:15]
    return render(request, 'admin_panel/student_detail.html', {
        'student': student,
        'marks': marks,
        'attendance': attendance,
        'fees': fees,
        'enrollments': enrollments,
        'login_logs': login_logs,
        'classes': AcademicClass.objects.all(),
        'sections': Section.objects.select_related('academic_class').all(),
    })


def _process_admission_decision(request, app, decision, remarks=''):
    """Approve or reject a student admission application."""
    if decision == 'approve' and app.status != 'APPROVED':
        base_username = app.email.split('@')[0].lower().replace('.', '_')
        username = base_username
        counter = 1
        while User.objects.filter(username=username).exists():
            username = f"{base_username}{counter}"
            counter += 1

        parts = app.full_name.split(' ', 1)
        user = User.objects.create_user(
            username=username,
            email=app.email,
            password=uuid.uuid4().hex,
            first_name=parts[0],
            last_name=parts[1] if len(parts) > 1 else '',
            phone=app.guardian_phone,
            role=User.Role.STUDENT,
            is_account_activated=False,
        )
        adm_no = f"ADM-{timezone.now().year}-{app.id:04d}"
        student = StudentProfile.objects.create(
            user=user,
            admission_number=adm_no,
            father_name=app.father_name,
            date_of_birth=app.date_of_birth,
            gender=app.gender,
            guardian_phone=app.guardian_phone,
            address=app.address,
            previous_school=app.previous_school,
            academic_class=app.requested_class,
            photo=app.photo,
        )
        if app.requested_class:
            Enrollment.objects.create(student=student, academic_class=app.requested_class)

        app.status = 'APPROVED'
        app.admin_remarks = remarks
        app.reviewed_by = request.user
        app.reviewed_at = timezone.now()
        app.save()

        activation_url = request.build_absolute_uri(f"/accounts/activate/{user.activation_token}/")
        log_audit_event(request, f'Approved admission {app.id} ({adm_no})', 'AdmissionApplication', app.id)
        messages.success(
            request,
            f"Approved! Student username: {username} | Activation Link: {activation_url}",
        )
    elif decision == 'reject':
        app.status = 'REJECTED'
        app.admin_remarks = remarks
        app.reviewed_by = request.user
        app.reviewed_at = timezone.now()
        app.save()
        log_audit_event(request, f'Rejected admission {app.id}', 'AdmissionApplication', app.id)
        messages.warning(request, f"Application for {app.full_name} rejected.")


@admin_required
def admin_admissions(request):
    if request.method == 'POST':
        app = get_object_or_404(AdmissionApplication, id=request.POST.get('app_id'))
        _process_admission_decision(request, app, request.POST.get('decision'), request.POST.get('admin_remarks', '').strip())
        return redirect('core:admin_admissions')

    applications = AdmissionApplication.objects.select_related('requested_class').all()
    return render(request, 'admin_panel/admissions.html', {'applications': applications})


# ---------- B. TEACHER MANAGEMENT ----------

@admin_required
def admin_teachers(request):
    if request.method == 'POST':
        action = request.POST.get('action')
        if action == 'add':
            full_name = request.POST.get('full_name', '').strip()
            email = request.POST.get('email', '').strip().lower()
            phone = request.POST.get('phone', '').strip()
            username = request.POST.get('username', '').strip()
            if not username:
                base = (email.split('@')[0] if '@' in email else full_name.lower().replace(' ', '_')) or 'teacher'
                base = ''.join(ch for ch in base if ch.isalnum() or ch == '_')[:20] or 'teacher'
                username = base
                idx = 1
                while User.objects.filter(username=username).exists():
                    username = f"{base}{idx}"
                    idx += 1

            if User.objects.filter(username=username).exists():
                messages.error(request, 'Username already exists.')
            elif email and User.objects.filter(email=email).exists():
                messages.error(request, 'A user with this email already exists.')
            else:
                temp_password = secrets.token_urlsafe(9)
                parts = full_name.split(' ', 1) if full_name else [username, '']
                first_name = parts[0]
                last_name = parts[1] if len(parts) > 1 else ''
                user = User.objects.create_user(
                    username=username,
                    email=email,
                    password=temp_password,
                    first_name=first_name,
                    last_name=last_name,
                    phone=phone,
                    role=User.Role.TEACHER,
                    is_account_activated=True,
                    must_change_password=True,
                )
                emp_id = request.POST.get('employee_id', '').strip() or f"TCH-{timezone.now().year}-{uuid.uuid4().hex[:4].upper()}"
                teacher = TeacherProfile.objects.create(
                    user=user,
                    employee_id=emp_id,
                    qualification=request.POST.get('qualification', '').strip(),
                    specialization=request.POST.get('specialization', '').strip(),
                    experience_years=int(request.POST.get('experience_years') or 0),
                    bio=request.POST.get('bio', '').strip(),
                    photo=request.FILES.get('photo'),
                    is_active_teacher=True,
                    is_demo=False,
                )
                cls_ids = request.POST.getlist('assigned_classes')
                if cls_ids:
                    teacher.assigned_classes.set(cls_ids)
                request.session['new_teacher_creds'] = {
                    'name': user.get_full_name() or username,
                    'username': username,
                    'temp_password': temp_password,
                }
                log_audit_event(request, f'Added new teacher {emp_id}', 'TeacherProfile', teacher.id)
                messages.success(request, f'Teacher {user.get_full_name()} created with temporary password (change required on first login).')
        elif action == 'toggle_active':
            teacher = get_object_or_404(TeacherProfile, id=request.POST.get('teacher_id'))
            teacher.user.is_active = not teacher.user.is_active
            teacher.user.save(update_fields=['is_active'])
            teacher.is_active_teacher = teacher.user.is_active and not teacher.user.is_suspended
            teacher.save(update_fields=['is_active_teacher'])
            log_audit_event(request, f'Toggled teacher active={teacher.user.is_active}', 'TeacherProfile', teacher.id)
            messages.info(request, f"Teacher account {'activated' if teacher.user.is_active else 'deactivated'}.")
        elif action == 'toggle_suspend':
            teacher = get_object_or_404(TeacherProfile, id=request.POST.get('teacher_id'))
            teacher.user.is_suspended = not teacher.user.is_suspended
            teacher.user.save(update_fields=['is_suspended'])
            teacher.is_active_teacher = not teacher.user.is_suspended and teacher.user.is_active
            teacher.save(update_fields=['is_active_teacher'])
            log_audit_event(request, f'Toggled teacher suspend={teacher.user.is_suspended}', 'TeacherProfile', teacher.id)
            messages.info(request, 'Teacher account status updated.')
        elif action == 'assign_classes':
            teacher = get_object_or_404(TeacherProfile, id=request.POST.get('teacher_id'))
            teacher.assigned_classes.set(request.POST.getlist('assigned_classes'))
            log_audit_event(request, f'Updated classes for teacher {teacher.employee_id}', 'TeacherProfile', teacher.id)
            messages.success(request, 'Assigned classes updated.')
        elif action == 'delete':
            teacher = get_object_or_404(TeacherProfile, id=request.POST.get('teacher_id'))
            emp_id = teacher.employee_id
            teacher.user.delete()
            log_audit_event(request, f'Deleted teacher {emp_id}', 'TeacherProfile', emp_id)
            messages.warning(request, f'Teacher {emp_id} deleted.')
        return redirect('core:admin_teachers')

    teachers = TeacherProfile.objects.select_related('user').prefetch_related('assigned_classes', 'assigned_subjects').all()
    q = request.GET.get('q', '').strip()
    status_filter = request.GET.get('status', '').strip()
    if q:
        teachers = teachers.filter(
            Q(employee_id__icontains=q)
            | Q(user__first_name__icontains=q)
            | Q(user__last_name__icontains=q)
            | Q(user__username__icontains=q)
            | Q(user__email__icontains=q)
            | Q(specialization__icontains=q)
        )
    if status_filter == 'active':
        teachers = teachers.filter(user__is_active=True, user__is_suspended=False)
    elif status_filter == 'inactive':
        teachers = teachers.filter(Q(user__is_active=False) | Q(user__is_suspended=True))

    paginator = Paginator(teachers, 15)
    page_obj = paginator.get_page(request.GET.get('page'))
    classes = AcademicClass.objects.all()
    new_creds = request.session.pop('new_teacher_creds', None)
    return render(request, 'admin_panel/teachers.html', {
        'teachers': page_obj,
        'page_obj': page_obj,
        'classes': classes,
        'q': q,
        'status_filter': status_filter,
        'new_creds': new_creds,
    })


@admin_required
def admin_teacher_detail(request, teacher_id):
    teacher = get_object_or_404(
        TeacherProfile.objects.select_related('user').prefetch_related('assigned_classes', 'assigned_subjects'),
        id=teacher_id,
    )
    if request.method == 'POST':
        action = request.POST.get('action')
        if action == 'assign':
            teacher.assigned_classes.set(request.POST.getlist('assigned_classes'))
            Subject.objects.filter(teacher=teacher).exclude(id__in=request.POST.getlist('assigned_subjects')).update(teacher=None)
            Subject.objects.filter(id__in=request.POST.getlist('assigned_subjects')).update(teacher=teacher)
            log_audit_event(request, f'Assigned classes/subjects to {teacher.employee_id}', 'TeacherProfile', teacher.id)
            messages.success(request, 'Teacher assignments updated.')
        elif action == 'toggle_active':
            teacher.user.is_active = not teacher.user.is_active
            teacher.user.save(update_fields=['is_active'])
            teacher.is_active_teacher = teacher.user.is_active and not teacher.user.is_suspended
            teacher.save(update_fields=['is_active_teacher'])
            messages.info(request, f"Teacher account {'activated' if teacher.user.is_active else 'deactivated'}.")
        elif action == 'edit_profile':
            teacher.user.first_name = request.POST.get('first_name', '').strip()
            teacher.user.last_name = request.POST.get('last_name', '').strip()
            teacher.user.email = request.POST.get('email', '').strip()
            teacher.user.phone = request.POST.get('phone', '').strip()
            teacher.user.save()
            teacher.qualification = request.POST.get('qualification', '').strip()
            teacher.specialization = request.POST.get('specialization', '').strip()
            teacher.experience_years = int(request.POST.get('experience_years') or 0)
            teacher.bio = request.POST.get('bio', '').strip()
            if request.FILES.get('photo'):
                teacher.photo = request.FILES['photo']
            teacher.save()
            log_audit_event(request, f'Edited teacher {teacher.employee_id}', 'TeacherProfile', teacher.id)
            messages.success(request, 'Teacher profile updated.')
        elif action == 'delete_teacher':
            emp_id = teacher.employee_id
            teacher.user.delete()
            log_audit_event(request, f'Deleted teacher {emp_id}', 'TeacherProfile', emp_id)
            messages.warning(request, f'Teacher {emp_id} deleted.')
            return redirect('core:admin_teachers')
        return redirect('core:admin_teacher_detail', teacher_id=teacher.id)

    login_logs = SecurityLog.objects.filter(
        user=teacher.user, event_type__in=['LOGIN_SUCCESS', 'LOGIN_FAILED', 'ACCOUNT_LOCKED']
    )[:15]
    return render(request, 'admin_panel/teacher_detail.html', {
        'teacher': teacher,
        'classes': AcademicClass.objects.all(),
        'all_subjects': Subject.objects.select_related('academic_class').all(),
        'login_logs': login_logs,
    })


def _process_teacher_request_decision(request, req_obj, decision, admin_notes=''):
    """Approve or reject a teacher registration request."""
    if decision == 'approve' and req_obj.status != 'APPROVED':
        base_username = req_obj.email.split('@')[0].lower().replace('.', '_')
        username = base_username
        c = 1
        while User.objects.filter(username=username).exists():
            username = f"{base_username}{c}"
            c += 1
        parts = req_obj.full_name.split(' ', 1)
        user = User.objects.create_user(
            username=username,
            email=req_obj.email,
            password=uuid.uuid4().hex,
            first_name=parts[0],
            last_name=parts[1] if len(parts) > 1 else '',
            phone=req_obj.phone,
            role=User.Role.TEACHER,
            is_account_activated=False,
        )
        emp_id = f"TCH-{timezone.now().year}-{req_obj.id:04d}"
        TeacherProfile.objects.create(
            user=user,
            employee_id=emp_id,
            qualification=req_obj.qualification,
            specialization=req_obj.specialization,
            experience_years=req_obj.experience_years,
            bio=req_obj.bio,
            photo=req_obj.photo,
        )
        req_obj.status = 'APPROVED'
        req_obj.admin_notes = admin_notes
        req_obj.reviewed_by = request.user
        req_obj.reviewed_at = timezone.now()
        req_obj.save()
        activation_url = request.build_absolute_uri(f"/accounts/activate/{user.activation_token}/")
        log_audit_event(request, f'Approved teacher request {req_obj.id}', 'TeacherRegistrationRequest', req_obj.id)
        messages.success(request, f"Approved! Username: {username} | Activation Link: {activation_url}")
    elif decision == 'reject':
        req_obj.status = 'REJECTED'
        req_obj.admin_notes = admin_notes
        req_obj.reviewed_by = request.user
        req_obj.reviewed_at = timezone.now()
        req_obj.save()
        log_audit_event(request, f'Rejected teacher request {req_obj.id}', 'TeacherRegistrationRequest', req_obj.id)
        messages.warning(request, 'Teacher request rejected.')


@admin_required
def admin_teacher_requests(request):
    if request.method == 'POST':
        req_obj = get_object_or_404(TeacherRegistrationRequest, id=request.POST.get('req_id'))
        _process_teacher_request_decision(request, req_obj, request.POST.get('decision'), request.POST.get('admin_notes', '').strip())
        return redirect('core:admin_teacher_requests')

    requests_list = TeacherRegistrationRequest.objects.all()
    return render(request, 'admin_panel/teacher_requests.html', {'requests_list': requests_list})


# ---------- REQUESTS MANAGEMENT (TABBED) & LOGIN MANAGEMENT ----------

@admin_required
def admin_requests(request):
    active_tab = request.GET.get('tab', 'students')
    if request.method == 'POST':
        req_type = request.POST.get('req_type')
        if req_type == 'student':
            app = get_object_or_404(AdmissionApplication, id=request.POST.get('req_id'))
            _process_admission_decision(request, app, request.POST.get('decision'), request.POST.get('remarks', '').strip())
            return redirect('/admin-panel/requests/?tab=students')
        if req_type == 'teacher':
            req_obj = get_object_or_404(TeacherRegistrationRequest, id=request.POST.get('req_id'))
            _process_teacher_request_decision(request, req_obj, request.POST.get('decision'), request.POST.get('remarks', '').strip())
            return redirect('/admin-panel/requests/?tab=teachers')

    status_filter = request.GET.get('status', '').strip()
    q = request.GET.get('q', '').strip()

    student_reqs = AdmissionApplication.objects.select_related('requested_class').all()
    teacher_reqs = TeacherRegistrationRequest.objects.all()
    if status_filter:
        student_reqs = student_reqs.filter(status=status_filter)
        teacher_reqs = teacher_reqs.filter(status=status_filter)
    if q:
        student_reqs = student_reqs.filter(Q(full_name__icontains=q) | Q(email__icontains=q))
        teacher_reqs = teacher_reqs.filter(Q(full_name__icontains=q) | Q(email__icontains=q))

    student_page = Paginator(student_reqs, 10).get_page(request.GET.get('s_page'))
    teacher_page = Paginator(teacher_reqs, 10).get_page(request.GET.get('t_page'))

    return render(request, 'admin_panel/requests.html', {
        'active_tab': active_tab,
        'student_reqs': student_page,
        'teacher_reqs': teacher_page,
        'pending_students_count': AdmissionApplication.objects.filter(status='PENDING').count(),
        'pending_teachers_count': TeacherRegistrationRequest.objects.filter(status='PENDING').count(),
        'status_filter': status_filter,
        'q': q,
    })


def _handle_login_management(request, role, role_label, redirect_url_name):
    if request.method == 'POST':
        target = get_object_or_404(User, id=request.POST.get('user_id'), role=role)
        action = request.POST.get('action')
        if action == 'toggle_active':
            target.is_active = not target.is_active
            target.save(update_fields=['is_active'])
            messages.info(request, f"{target.username} {'activated' if target.is_active else 'deactivated'}.")
        elif action == 'unlock':
            target.failed_login_attempts = 0
            target.locked_until = None
            target.save(update_fields=['failed_login_attempts', 'locked_until'])
            messages.success(request, f"{target.username} unlocked.")
        elif action == 'revoke_sessions':
            UserSession.objects.filter(user=target, is_active=True).update(is_active=False)
            messages.warning(request, f"All active sessions revoked for {target.username}.")
        log_audit_event(request, f'{role_label} login action {action} on {target.username}', 'User', target.id)
        return redirect(redirect_url_name)

    users_qs = User.objects.filter(role=role).order_by('-last_login', 'username')
    q = request.GET.get('q', '').strip()
    status_filter = request.GET.get('status', '').strip()
    if q:
        users_qs = users_qs.filter(
            Q(username__icontains=q) | Q(email__icontains=q) | Q(first_name__icontains=q) | Q(last_name__icontains=q)
        )
    if status_filter == 'active':
        users_qs = users_qs.filter(is_active=True, is_suspended=False)
    elif status_filter == 'inactive':
        users_qs = users_qs.filter(Q(is_active=False) | Q(is_suspended=True))

    page_obj = Paginator(users_qs, 15).get_page(request.GET.get('page'))
    login_history = SecurityLog.objects.filter(
        user__role=role,
        event_type__in=['LOGIN_SUCCESS', 'LOGIN_FAILED', 'ACCOUNT_LOCKED'],
    ).select_related('user')[:25]

    return render(request, 'admin_panel/login_management.html', {
        'role_label': role_label,
        'users': page_obj,
        'page_obj': page_obj,
        'login_history': login_history,
        'q': q,
        'status_filter': status_filter,
    })


@admin_required
def admin_teacher_logins(request):
    return _handle_login_management(request, User.Role.TEACHER, 'Teacher', 'core:admin_teacher_logins')


@admin_required
def admin_student_logins(request):
    return _handle_login_management(request, User.Role.STUDENT, 'Student', 'core:admin_student_logins')


@admin_required
def admin_resources(request):
    if request.method == 'POST':
        action = request.POST.get('action')
        if action == 'add':
            cls = get_object_or_404(AcademicClass, id=request.POST.get('academic_class'))
            sub = Subject.objects.filter(id=request.POST.get('subject') or None).first()
            res = StudyResource.objects.create(
                title=request.POST.get('title', '').strip(),
                resource_type=request.POST.get('resource_type', 'NOTES'),
                academic_class=cls,
                subject=sub,
                year=request.POST.get('year', '').strip(),
                description=request.POST.get('description', '').strip(),
                file=request.FILES.get('file'),
                external_url=request.POST.get('external_url', '').strip(),
            )
            log_audit_event(request, f'Uploaded FBISE resource {res.title}', 'StudyResource', res.id)
            messages.success(request, 'FBISE study resource added.')
        elif action == 'delete':
            StudyResource.objects.filter(id=request.POST.get('resource_id')).delete()
            messages.info(request, 'Study resource removed.')
        return redirect('core:admin_resources')

    resources = StudyResource.objects.select_related('academic_class', 'subject').all()
    class_id = request.GET.get('class_id', '').strip()
    if class_id:
        resources = resources.filter(academic_class_id=class_id)

    return render(request, 'admin_panel/resources.html', {
        'resources': resources,
        'classes': AcademicClass.objects.all(),
        'subjects': Subject.objects.select_related('academic_class').all(),
        'resource_types': StudyResource.ResourceType.choices,
        'class_id': class_id,
    })


# ---------- C. ACADEMIC MANAGEMENT ----------

@admin_required
def admin_academics(request):
    if request.method == 'POST':
        kind = request.POST.get('kind')
        if kind == 'class':
            AcademicClass.objects.create(
                name=request.POST.get('name').strip(),
                numeric_level=int(request.POST.get('numeric_level') or 1),
                academic_level=request.POST.get('academic_level', AcademicClass.Level.PRIMARY),
                fbise_stream=request.POST.get('fbise_stream', '').strip(),
                description=request.POST.get('description', '').strip(),
            )
            messages.success(request, 'Class created.')
        elif kind == 'section':
            cls = get_object_or_404(AcademicClass, id=request.POST.get('academic_class'))
            Section.objects.create(
                academic_class=cls,
                name=request.POST.get('name').strip(),
                capacity=int(request.POST.get('capacity') or 40),
            )
            messages.success(request, 'Section created.')
        elif kind == 'course':
            cls = AcademicClass.objects.filter(id=request.POST.get('academic_class') or None).first()
            Course.objects.create(
                name=request.POST.get('name').strip(),
                code=request.POST.get('code').strip().upper(),
                academic_class=cls,
                duration=request.POST.get('duration', '1 Academic Year').strip(),
                description=request.POST.get('description', '').strip(),
            )
            messages.success(request, 'Course created.')
        elif kind == 'subject':
            cls = get_object_or_404(AcademicClass, id=request.POST.get('academic_class'))
            teacher = TeacherProfile.objects.filter(id=request.POST.get('teacher') or None).first()
            Subject.objects.create(
                name=request.POST.get('name').strip(),
                code=request.POST.get('code').strip().upper(),
                academic_class=cls,
                teacher=teacher,
                max_marks=int(request.POST.get('max_marks') or 100),
                syllabus=request.POST.get('syllabus', '').strip(),
            )
            messages.success(request, 'Subject & syllabus saved.')
        elif kind == 'update_syllabus':
            sub = get_object_or_404(Subject, id=request.POST.get('subject_id'))
            sub.syllabus = request.POST.get('syllabus', '').strip()
            sub.save(update_fields=['syllabus'])
            messages.success(request, f'Syllabus updated for {sub.name}.')
        elif kind == 'assign_class_teachers':
            cls = get_object_or_404(AcademicClass, id=request.POST.get('academic_class'))
            cls.teachers.set(request.POST.getlist('teachers'))
            log_audit_event(request, f'Updated teachers for {cls.name}', 'AcademicClass', cls.id)
            messages.success(request, f'Assigned teachers updated for {cls.name}.')
        return redirect('core:admin_academics')

    return render(request, 'admin_panel/academics.html', {
        'classes': AcademicClass.objects.prefetch_related('teachers__user').all(),
        'sections': Section.objects.select_related('academic_class').all(),
        'courses': Course.objects.select_related('academic_class').all(),
        'subjects': Subject.objects.select_related('academic_class', 'teacher__user').all(),
        'teachers': TeacherProfile.objects.select_related('user').all(),
    })


# ---------- D. EXAMINATION MANAGEMENT ----------

@admin_required
def admin_examinations(request):
    if request.method == 'POST':
        action = request.POST.get('action')
        if action == 'create':
            cls = get_object_or_404(AcademicClass, id=request.POST.get('academic_class'))
            Examination.objects.create(
                name=request.POST.get('name').strip(),
                academic_class=cls,
                start_date=request.POST.get('start_date'),
                end_date=request.POST.get('end_date'),
                description=request.POST.get('description', '').strip(),
            )
            messages.success(request, 'Examination created.')
        elif action == 'toggle_publish':
            exam = get_object_or_404(Examination, id=request.POST.get('exam_id'))
            exam.is_published = not exam.is_published
            exam.save(update_fields=['is_published'])
            log_audit_event(request, f'Set exam {exam.id} published={exam.is_published}', 'Examination', exam.id)
            messages.info(request, f"Results {'published' if exam.is_published else 'unpublished'}.")
        return redirect('core:admin_examinations')

    exams = Examination.objects.select_related('academic_class').all()
    selected_exam = None
    marks_list = []
    exam_id = request.GET.get('exam')
    if exam_id:
        selected_exam = get_object_or_404(Examination, id=exam_id)
        marks_list = Marks.objects.filter(examination=selected_exam).select_related('student__user', 'subject')

    return render(request, 'admin_panel/examinations.html', {
        'exams': exams,
        'classes': AcademicClass.objects.all(),
        'selected_exam': selected_exam,
        'marks_list': marks_list,
    })


@admin_required
def admin_marksheet_pdf(request, exam_id, student_id):
    exam = get_object_or_404(Examination, id=exam_id)
    student = get_object_or_404(StudentProfile, id=student_id)
    marks_qs = Marks.objects.filter(examination=exam, student=student).select_related('subject')
    school = SchoolSettings.get_solo()
    pdf_buf = generate_marksheet_pdf(school.school_name, student, exam, marks_qs)
    resp = HttpResponse(pdf_buf.getvalue(), content_type='application/pdf')
    resp['Content-Disposition'] = f'inline; filename="marksheet_{student.admission_number}_{exam.id}.pdf"'
    return resp


# ---------- E. ATTENDANCE MANAGEMENT ----------

@admin_required
def admin_attendance(request):
    class_id = request.GET.get('class_id')
    date_filter = request.GET.get('date') or date.today().isoformat()
    month_filter = request.GET.get('month')

    records = Attendance.objects.select_related('student__user', 'academic_class')
    if class_id:
        records = records.filter(academic_class_id=class_id)
    if month_filter:
        year, month = month_filter.split('-')
        records = records.filter(date__year=year, date__month=month)
    elif date_filter:
        records = records.filter(date=date_filter)

    summary = records.values('status').annotate(count=Count('id'))
    return render(request, 'admin_panel/attendance.html', {
        'records': records[:200],
        'classes': AcademicClass.objects.all(),
        'selected_class': class_id,
        'date_filter': date_filter,
        'month_filter': month_filter,
        'summary': summary,
    })


# ---------- F. FEE MANAGEMENT ----------

@admin_required
def admin_fees(request):
    if request.method == 'POST':
        action = request.POST.get('action')
        if action == 'create_structure':
            cls = get_object_or_404(AcademicClass, id=request.POST.get('academic_class'))
            FeeStructure.objects.create(
                academic_class=cls,
                title=request.POST.get('title').strip(),
                amount=request.POST.get('amount'),
                frequency=request.POST.get('frequency', 'Monthly'),
            )
            messages.success(request, 'Fee structure added.')
        elif action == 'create_fee':
            student = get_object_or_404(StudentProfile, id=request.POST.get('student'))
            Fee.objects.create(
                student=student,
                title=request.POST.get('title').strip(),
                billing_month=request.POST.get('billing_month').strip(),
                amount_due=request.POST.get('amount_due'),
                due_date=request.POST.get('due_date'),
            )
            messages.success(request, 'Student fee invoice created.')
        elif action == 'record_payment':
            fee = get_object_or_404(Fee, id=request.POST.get('fee_id'))
            amt = float(request.POST.get('amount') or 0)
            if amt > 0:
                payment = Payment.objects.create(
                    fee=fee,
                    amount=amt,
                    payment_method=request.POST.get('payment_method', 'Cash'),
                    recorded_by=request.user,
                )
                fee.amount_paid = float(fee.amount_paid) + amt
                fee.save()
                fee.update_status()
                log_audit_event(request, f'Recorded fee payment {payment.receipt_number}', 'Payment', payment.id)
                messages.success(request, f'Payment recorded! Receipt: {payment.receipt_number}')
        return redirect('core:admin_fees')

    return render(request, 'admin_panel/fees.html', {
        'structures': FeeStructure.objects.select_related('academic_class').all(),
        'fees': Fee.objects.select_related('student__user', 'student__academic_class').prefetch_related('payments').all(),
        'students': StudentProfile.objects.select_related('user').all(),
        'classes': AcademicClass.objects.all(),
    })


@admin_required
def admin_fee_receipt_pdf(request, payment_id):
    payment = get_object_or_404(Payment.objects.select_related('fee__student__user'), id=payment_id)
    school = SchoolSettings.get_solo()
    pdf_buf = generate_fee_receipt_pdf(school.school_name, payment)
    resp = HttpResponse(pdf_buf.getvalue(), content_type='application/pdf')
    resp['Content-Disposition'] = f'inline; filename="receipt_{payment.receipt_number}.pdf"'
    return resp


# ---------- G. TIMETABLE MANAGEMENT ----------

@admin_required
def admin_timetable(request):
    if request.method == 'POST':
        action = request.POST.get('action')
        if action == 'add':
            cls = get_object_or_404(AcademicClass, id=request.POST.get('academic_class'))
            sec = Section.objects.filter(id=request.POST.get('section') or None).first()
            sub = get_object_or_404(Subject, id=request.POST.get('subject'))
            teacher = TeacherProfile.objects.filter(id=request.POST.get('teacher') or None).first()
            Timetable.objects.create(
                academic_class=cls,
                section=sec,
                subject=sub,
                teacher=teacher,
                day_of_week=request.POST.get('day_of_week'),
                start_time=request.POST.get('start_time'),
                end_time=request.POST.get('end_time'),
                room_number=request.POST.get('room_number', '').strip(),
            )
            messages.success(request, 'Timetable slot added.')
        elif action == 'delete':
            Timetable.objects.filter(id=request.POST.get('slot_id')).delete()
            messages.info(request, 'Timetable slot removed.')
        return redirect('core:admin_timetable')

    return render(request, 'admin_panel/timetable.html', {
        'slots': Timetable.objects.select_related('academic_class', 'section', 'subject', 'teacher__user').all(),
        'classes': AcademicClass.objects.all(),
        'sections': Section.objects.all(),
        'subjects': Subject.objects.all(),
        'teachers': TeacherProfile.objects.select_related('user').all(),
    })


# ---------- H. WEBSITE SETTINGS & ANNOUNCEMENTS ----------

@admin_required
def admin_website_settings(request):
    school = SchoolSettings.get_solo()
    if request.method == 'POST':
        action = request.POST.get('action')
        if action == 'settings':
            for field in [
                'school_name', 'tagline', 'hero_title', 'hero_subtitle', 'about_title',
                'about_content', 'principal_name', 'principal_title', 'principal_message',
                'mission', 'vision', 'admission_info', 'address', 'phone', 'email',
                'facebook_url', 'twitter_url', 'instagram_url', 'linkedin_url',
            ]:
                setattr(school, field, request.POST.get(field, getattr(school, field)))
            school.enable_saturday_lesson_plan = request.POST.get('enable_saturday_lesson_plan') == 'on'
            if request.FILES.get('logo'):
                school.logo = request.FILES['logo']
            if request.FILES.get('principal_photo'):
                school.principal_photo = request.FILES['principal_photo']
            school.save()
            log_audit_event(request, 'Updated SchoolSettings', 'SchoolSettings', school.id)
            messages.success(request, 'Website settings updated!')
        elif action == 'announcement':
            Announcement.objects.create(
                title=request.POST.get('title').strip(),
                content=request.POST.get('content').strip(),
                audience=request.POST.get('audience', 'ALL'),
                is_pinned=request.POST.get('is_pinned') == 'on',
                created_by=request.user,
            )
            messages.success(request, 'Announcement published.')
        elif action == 'facility':
            Facility.objects.create(
                title=request.POST.get('title').strip(),
                description=request.POST.get('description').strip(),
                icon_class=request.POST.get('icon_class', 'fa-solid fa-building').strip(),
            )
            messages.success(request, 'Facility added.')
        return redirect('core:admin_website_settings')

    return render(request, 'admin_panel/website_settings.html', {
        'school': school,
        'announcements': Announcement.objects.all(),
        'facilities': Facility.objects.all(),
        'contact_messages': ContactMessage.objects.all()[:20],
    })


# ---------- I. USERS, ROLES & SECURITY MONITORING ----------

@admin_required
def admin_users(request):
    if request.method == 'POST':
        target = get_object_or_404(User, id=request.POST.get('user_id'))
        action = request.POST.get('action')
        if action == 'toggle_active' and target != request.user:
            target.is_active = not target.is_active
            target.save(update_fields=['is_active'])
        elif action == 'toggle_suspend' and target != request.user:
            target.is_suspended = not target.is_suspended
            target.save(update_fields=['is_suspended'])
        elif action == 'unlock':
            target.failed_login_attempts = 0
            target.locked_until = None
            target.save(update_fields=['failed_login_attempts', 'locked_until'])
        log_audit_event(request, f'User {action} on {target.username}', 'User', target.id)
        messages.success(request, 'User account updated.')
        return redirect('core:admin_users')

    users = User.objects.all().order_by('-date_joined')
    return render(request, 'admin_panel/users.html', {'users': users})


@admin_required
def admin_security(request):
    if request.method == 'POST':
        action = request.POST.get('action')
        if action == 'block_ip':
            ip = request.POST.get('ip_address', '').strip()
            reason = request.POST.get('reason', 'Blocked by Admin').strip()
            if ip:
                BlockedIP.objects.update_or_create(
                    ip_address=ip, defaults={'reason': reason, 'blocked_by': request.user, 'is_active': True}
                )
                log_audit_event(request, f'Blocked IP {ip}', 'BlockedIP', ip)
                messages.warning(request, f'IP {ip} has been blocked.')
        elif action == 'unblock_ip':
            BlockedIP.objects.filter(id=request.POST.get('blocked_id')).update(is_active=False)
            messages.info(request, 'IP unblocked.')
        elif action == 'revoke_session':
            sess = get_object_or_404(UserSession, id=request.POST.get('session_id'))
            sess.is_active = False
            sess.save(update_fields=['is_active'])
            from django.core.cache import cache
            cache.set(f'sess_active:{sess.session_key}', False, timeout=300)
            log_audit_event(request, f'Revoked session for {sess.user.username}', 'UserSession', sess.id)
            messages.warning(request, f'Session revoked for {sess.user.username}.')
        elif action == 'resolve_log':
            SecurityLog.objects.filter(id=request.POST.get('log_id')).update(is_resolved=True)
            messages.success(request, 'Security alert marked resolved.')
        return redirect('core:admin_security')

    return render(request, 'admin_panel/security.html', {
        'security_logs': SecurityLog.objects.select_related('user')[:100],
        'blocked_ips': BlockedIP.objects.filter(is_active=True),
        'active_sessions': UserSession.objects.select_related('user').filter(is_active=True)[:50],
        'audit_logs': AuditLog.objects.select_related('user')[:60],
    })
