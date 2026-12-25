import uuid
from datetime import date
from django.contrib import messages
from django.contrib.auth import login
from django.http import HttpResponse
from django.shortcuts import get_object_or_404, redirect, render
from apps.academics.models import AcademicClass, StudyResource, Subject, Timetable
from apps.accounts.decorators import student_required
from apps.accounts.models import User
from apps.attendance.models import Attendance
from apps.core.models import Announcement, SchoolSettings
from apps.core.pdf_utils import generate_marksheet_pdf
from apps.examinations.models import Examination, Marks
from apps.fees.models import Fee
from apps.notifications.services import notify_admins
from apps.teachers.models import Assignment, Homework, TeacherProfile
from .models import AdmissionApplication, Enrollment, StudentProfile


def public_admission_view(request):
    classes = AcademicClass.objects.all()
    if request.method == 'POST':
        req_cls = AcademicClass.objects.filter(id=request.POST.get('requested_class') or None).first()
        app = AdmissionApplication.objects.create(
            full_name=request.POST.get('full_name', '').strip(),
            father_name=request.POST.get('father_name', '').strip(),
            date_of_birth=request.POST.get('date_of_birth'),
            gender=request.POST.get('gender', 'M'),
            guardian_phone=request.POST.get('guardian_phone', '').strip(),
            email=request.POST.get('email', '').strip(),
            address=request.POST.get('address', '').strip(),
            previous_school=request.POST.get('previous_school', '').strip(),
            requested_class=req_cls,
            photo=request.FILES.get('photo'),
            documents=request.FILES.get('documents'),
        )
        notify_admins(
            title='New Student Admission Application',
            message=f"{app.full_name} applied for {app.requested_class or 'admission'}.",
            category='ADMISSION',
            link_url='/admin-panel/admissions/',
        )
        messages.success(
            request,
            'Your admission application has been submitted! Once approved by the Admin, you will receive your account activation link.',
        )
        return redirect('core:home')
    return render(request, 'public/admission_form.html', {'classes': classes})


def _get_own_student(request):
    """Strictly returns only the authenticated student's own profile."""
    return get_object_or_404(
        StudentProfile.objects.select_related('user', 'academic_class', 'section'),
        user=request.user,
    )


@student_required
def student_dashboard(request):
    student = _get_own_student(request)
    today = date.today()
    month_att = Attendance.objects.filter(student=student, date__year=today.year, date__month=today.month)
    total_days = month_att.count()
    present_days = month_att.filter(status__in=['PRESENT', 'LATE']).count()
    att_pct = round((present_days / total_days) * 100, 1) if total_days > 0 else 100.0

    unpaid_fees = Fee.objects.filter(student=student).exclude(status='PAID').count()
    announcements = Announcement.objects.filter(audience__in=['ALL', 'STUDENTS'])[:5]
    homework_qs = Homework.objects.filter(academic_class=student.academic_class).select_related('subject') if student.academic_class else Homework.objects.none()
    recent_marks = Marks.objects.filter(student=student, examination__is_published=True).select_related('examination', 'subject')[:5]

    return render(request, 'student_panel/dashboard.html', {
        'student': student,
        'att_pct': att_pct,
        'unpaid_fees': unpaid_fees,
        'homework_count': homework_qs.count(),
        'recent_homeworks': homework_qs[:4],
        'recent_marks': recent_marks,
        'announcements': announcements,
    })


@student_required
def student_results(request):
    student = _get_own_student(request)
    published_exams = Examination.objects.filter(
        academic_class=student.academic_class, is_published=True
    ) if student.academic_class else Examination.objects.none()

    exam_summaries = []
    for exam in published_exams:
        marks = Marks.objects.filter(examination=exam, student=student).select_related('subject')
        total_max = sum(float(m.max_marks) for m in marks)
        total_obt = sum(float(m.obtained_marks) for m in marks)
        pct = round((total_obt / total_max) * 100, 2) if total_max > 0 else 0.0
        grade = 'A+' if pct >= 90 else 'A' if pct >= 80 else 'B' if pct >= 70 else 'C' if pct >= 60 else 'D' if pct >= 50 else 'F'
        exam_summaries.append({
            'exam': exam,
            'marks': marks,
            'total_max': total_max,
            'total_obt': total_obt,
            'percentage': pct,
            'grade': grade,
        })

    return render(request, 'student_panel/results.html', {
        'student': student,
        'exam_summaries': exam_summaries,
    })


@student_required
def student_marksheet_pdf(request, exam_id):
    student = _get_own_student(request)
    exam = get_object_or_404(Examination, id=exam_id, is_published=True)
    marks_qs = Marks.objects.filter(examination=exam, student=student).select_related('subject')
    school = SchoolSettings.get_solo()
    pdf_buf = generate_marksheet_pdf(school.school_name, student, exam, marks_qs)
    resp = HttpResponse(pdf_buf.getvalue(), content_type='application/pdf')
    resp['Content-Disposition'] = f'inline; filename="marksheet_{student.admission_number}_{exam.id}.pdf"'
    return resp


@student_required
def student_attendance(request):
    student = _get_own_student(request)
    records = Attendance.objects.filter(student=student)[:60]
    today = date.today()
    month_att = Attendance.objects.filter(student=student, date__year=today.year, date__month=today.month)
    total = month_att.count()
    present = month_att.filter(status__in=['PRESENT', 'LATE']).count()
    monthly_pct = round((present / total) * 100, 1) if total > 0 else 100.0
    return render(request, 'student_panel/attendance.html', {
        'student': student, 'records': records, 'monthly_pct': monthly_pct
    })


@student_required
def student_academics(request):
    student = _get_own_student(request)
    timetable = Timetable.objects.filter(academic_class=student.academic_class).select_related('subject', 'teacher__user') if student.academic_class else []
    assignments = Assignment.objects.filter(academic_class=student.academic_class).select_related('subject', 'teacher__user') if student.academic_class else []
    homeworks = Homework.objects.filter(academic_class=student.academic_class).select_related('subject', 'teacher__user') if student.academic_class else []
    return render(request, 'student_panel/academics.html', {
        'student': student, 'timetable': timetable, 'assignments': assignments, 'homeworks': homeworks
    })


@student_required
def student_fees(request):
    student = _get_own_student(request)
    fees = Fee.objects.filter(student=student).prefetch_related('payments')
    return render(request, 'student_panel/fees.html', {'student': student, 'fees': fees})


def student_register_view(request):
    """FBISE Student Portal Registration (only creates STUDENT role accounts)."""
    classes = AcademicClass.objects.all()
    if request.method == 'POST':
        username = request.POST.get('username', '').strip()
        email = request.POST.get('email', '').strip().lower()
        password = request.POST.get('password', '')
        confirm = request.POST.get('confirm_password', '')
        if User.objects.filter(username=username).exists():
            messages.error(request, 'Username is already taken.')
        elif User.objects.filter(email=email).exists():
            messages.error(request, 'An account with this email already exists.')
        elif len(password) < 8 or password != confirm:
            messages.error(request, 'Password must be at least 8 characters and match confirmation.')
        else:
            cls = get_object_or_404(AcademicClass, id=request.POST.get('academic_class'))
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
            adm_no = f"FBISE-{date.today().year}-{uuid.uuid4().hex[:5].upper()}"
            student = StudentProfile.objects.create(
                user=user,
                admission_number=adm_no,
                father_name=request.POST.get('father_name', '').strip(),
                date_of_birth=request.POST.get('date_of_birth') or '2010-01-01',
                gender=request.POST.get('gender', 'M'),
                guardian_phone=request.POST.get('guardian_phone', '').strip(),
                address=request.POST.get('address', '').strip(),
                academic_class=cls,
            )
            Enrollment.objects.create(student=student, academic_class=cls)
            login(request, user)
            messages.success(request, f'Welcome to the FBISE Student Portal! Your ID is {adm_no}.')
            return redirect('students:fbise_portal')
    return render(request, 'public/student_register.html', {'classes': classes})


@student_required
def student_fbise_portal(request):
    student = _get_own_student(request)
    if request.method == 'POST':
        cls_id = request.POST.get('academic_class')
        if cls_id:
            cls = get_object_or_404(AcademicClass, id=cls_id)
            student.academic_class = cls
            student.save(update_fields=['academic_class'])
            Enrollment.objects.get_or_create(student=student, academic_class=cls)
            messages.success(request, f'Class updated to {cls.name} ({cls.fbise_stream or cls.get_academic_level_display()}).')
        return redirect('students:fbise_portal')

    cls = student.academic_class
    subjects = Subject.objects.filter(academic_class=cls).select_related('teacher__user') if cls else Subject.objects.none()
    resources = StudyResource.objects.filter(academic_class=cls).select_related('subject') if cls else StudyResource.objects.none()
    rtype = request.GET.get('type', '').strip()
    if rtype:
        resources = resources.filter(resource_type=rtype)
    exams = Examination.objects.filter(academic_class=cls) if cls else Examination.objects.none()
    teachers = TeacherProfile.objects.filter(assigned_classes=cls, is_active_teacher=True).select_related('user').distinct() if cls else TeacherProfile.objects.none()

    return render(request, 'student_panel/fbise_portal.html', {
        'student': student,
        'classes': AcademicClass.objects.all(),
        'subjects': subjects,
        'resources': resources,
        'resource_types': StudyResource.ResourceType.choices,
        'rtype': rtype,
        'exams': exams,
        'teachers': teachers,
    })
