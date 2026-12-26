import json
from django.contrib import messages
from django.core.cache import cache
from django.db.models import Q
from django.http import JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_POST
from apps.academics.models import AcademicClass, Course, StudyResource, Subject
from apps.students.models import StudentProfile
from apps.teachers.models import TeacherProfile
from .chatbot import get_groq_reply
from .models import Announcement, ContactMessage, Facility, SchoolSettings


def home(request):
    school = SchoolSettings.get_solo()
    cached_ctx = cache.get('public_home_data_v1')
    if cached_ctx is None:
        facilities = list(Facility.objects.all())
        classes = list(AcademicClass.objects.all())
        courses = list(Course.objects.all())
        teachers = list(
            TeacherProfile.objects.select_related('user')
            .prefetch_related('assigned_classes', 'assigned_subjects__academic_class')
            .filter(is_active_teacher=True)
            .order_by('is_demo', '-id')
        )
        specializations = sorted({t.specialization for t in teachers if t.specialization})
        resources = list(StudyResource.objects.select_related('academic_class', 'subject').all()[:8])
        announcements = list(Announcement.objects.filter(audience__in=['ALL', 'PUBLIC'])[:5])
        stats = {
            'students_count': StudentProfile.objects.count(),
            'teachers_count': len(teachers),
            'classes_count': len(classes),
            'courses_count': len(courses),
        }
        cached_ctx = {
            'facilities': facilities,
            'classes': classes,
            'courses': courses,
            'teachers': teachers,
            'specializations': specializations,
            'resources': resources,
            'announcements': announcements,
            'stats': stats,
        }
        cache.set('public_home_data_v1', cached_ctx, timeout=120)

    return render(request, 'public/home.html', {'school': school, **cached_ctx})


def teachers_directory(request):
    teachers = (
        TeacherProfile.objects.select_related('user')
        .prefetch_related('assigned_classes', 'assigned_subjects__academic_class')
        .filter(is_active_teacher=True)
        .order_by('is_demo', '-id')
    )
    q = request.GET.get('q', '').strip()
    subject_filter = request.GET.get('subject', '').strip()
    class_filter = request.GET.get('class_id', '').strip()

    if q:
        teachers = teachers.filter(
            Q(user__first_name__icontains=q)
            | Q(user__last_name__icontains=q)
            | Q(specialization__icontains=q)
            | Q(qualification__icontains=q)
        )
    if subject_filter:
        teachers = teachers.filter(specialization__iexact=subject_filter)
    if class_filter:
        teachers = teachers.filter(
            Q(assigned_classes__id=class_filter) | Q(assigned_subjects__academic_class_id=class_filter)
        ).distinct()

    all_specs = sorted(
        set(TeacherProfile.objects.filter(is_active_teacher=True).values_list('specialization', flat=True))
    )
    return render(request, 'public/teachers_directory.html', {
        'teachers': teachers,
        'specializations': all_specs,
        'classes': AcademicClass.objects.all(),
        'q': q,
        'subject_filter': subject_filter,
        'class_filter': class_filter,
    })


def teacher_public_profile(request, teacher_id):
    teacher = get_object_or_404(
        TeacherProfile.objects.select_related('user').prefetch_related('assigned_classes', 'assigned_subjects'),
        id=teacher_id,
        is_active_teacher=True,
    )
    return render(request, 'public/teacher_profile.html', {'teacher': teacher})


def class_detail(request, class_id):
    academic_class = get_object_or_404(AcademicClass, id=class_id)
    assigned_teachers = (
        TeacherProfile.objects.select_related('user')
        .prefetch_related('assigned_classes', 'assigned_subjects')
        .filter(is_active_teacher=True)
        .filter(Q(assigned_classes=academic_class) | Q(assigned_subjects__academic_class=academic_class))
        .distinct()
        .order_by('is_demo', '-id')
    )
    subjects = Subject.objects.filter(academic_class=academic_class).select_related('teacher__user')
    courses = Course.objects.filter(academic_class=academic_class)
    resources = StudyResource.objects.filter(academic_class=academic_class).select_related('subject')
    return render(request, 'public/class_detail.html', {
        'academic_class': academic_class,
        'assigned_teachers': assigned_teachers,
        'subjects': subjects,
        'courses': courses,
        'resources': resources,
        'all_classes': AcademicClass.objects.all(),
    })


def fbise_resources_public(request):
    resources = StudyResource.objects.select_related('academic_class', 'subject').all()
    class_id = request.GET.get('class_id', '').strip()
    rtype = request.GET.get('type', '').strip()
    if class_id:
        resources = resources.filter(academic_class_id=class_id)
    if rtype:
        resources = resources.filter(resource_type=rtype)
    return render(request, 'public/fbise_resources.html', {
        'resources': resources,
        'classes': AcademicClass.objects.all(),
        'resource_types': StudyResource.ResourceType.choices,
        'class_id': class_id,
        'rtype': rtype,
    })


@require_POST
def contact_submit(request):
    name = request.POST.get('name', '').strip()
    email = request.POST.get('email', '').strip()
    subject = request.POST.get('subject', '').strip()
    message_text = request.POST.get('message', '').strip()
    if name and email and subject and message_text:
        ContactMessage.objects.create(
            name=name, email=email, subject=subject, message=message_text
        )
        messages.success(request, 'Thank you! Your message has been sent to the school administration.')
    else:
        messages.error(request, 'Please fill in all fields in the contact form.')
    return redirect('/#contact')


@require_POST
def chatbot_api(request):
    """Backend endpoint for the Oakridge AI Assistant powered by Groq."""
    try:
        payload = json.loads(request.body.decode('utf-8'))
    except (ValueError, UnicodeDecodeError):
        return JsonResponse({'error': 'Invalid JSON payload.'}, status=400)

    user_message = str(payload.get('message', '')).strip()
    if not user_message:
        return JsonResponse({'error': 'Please enter a message.'}, status=400)

    history = payload.get('history', [])
    reply, error = get_groq_reply(user_message, history=history)
    if error:
        return JsonResponse({'error': error}, status=503)

    return JsonResponse({'reply': reply})
