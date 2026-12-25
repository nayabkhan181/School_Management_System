import logging
import os
from dotenv import load_dotenv
from django.conf import settings
from apps.academics.models import AcademicClass, Course, StudyResource
from apps.teachers.models import TeacherProfile
from .models import Announcement, Facility, SchoolSettings

logger = logging.getLogger(__name__)


def build_school_system_prompt():
    """Build a system prompt grounded in live Oakridge International Academy database records."""
    school = SchoolSettings.get_solo()
    classes = list(AcademicClass.objects.values_list('name', 'fbise_stream'))
    courses = list(Course.objects.values_list('code', 'name', 'duration'))
    facilities = list(Facility.objects.values_list('title', flat=True))
    teachers = TeacherProfile.objects.select_related('user').filter(is_active_teacher=True)
    teacher_specs = sorted(set(teachers.values_list('specialization', flat=True)))
    resources_count = StudyResource.objects.count()
    announcements = list(
        Announcement.objects.filter(audience__in=['ALL', 'PUBLIC']).values_list('title', 'content')[:3]
    )

    class_summary = ', '.join(f"{n} ({s})" if s else n for n, s in classes) or 'Grades 1 to 12'
    course_summary = ', '.join(f"{name} [{code}]" for code, name, _ in courses) or 'FBISE SSC & HSSC programs'
    facility_summary = ', '.join(facilities) or 'Science Labs, Library, Smart Classrooms, Sports Complex'
    ann_summary = '; '.join(f"{t}: {c}" for t, c in announcements) or 'Admissions open'

    return (
        f"You are the Oakridge AI Assistant, the official virtual assistant for {school.school_name} "
        f"({school.tagline}). Answer questions politely, accurately, and concisely using the live school data below.\n\n"
        f"School Details:\n"
        f"- Principal: {school.principal_name} ({school.principal_title})\n"
        f"- Address: {school.address}\n"
        f"- Phone: {school.phone} | Email: {school.email}\n"
        f"- Mission: {school.mission}\n"
        f"- Vision: {school.vision}\n"
        f"- Admissions: {school.admission_info} Students can apply online via /student/admission/ or register for the FBISE Student Portal at /student/register/.\n"
        f"- Login Portal: Unified login at /accounts/login/ using registered email and password (Admin, Teacher, Student).\n"
        f"- Education Board: Federal Board of Intermediate and Secondary Education (FBISE), Pakistan.\n"
        f"- Classes ({len(classes)}): {class_summary}\n"
        f"- Courses ({len(courses)}): {course_summary}\n"
        f"- Active Faculty ({teachers.count()} teachers): Specializations include {', '.join(teacher_specs)}.\n"
        f"- Facilities: {facility_summary}\n"
        f"- FBISE Study Resources Available: {resources_count} (notes, past papers, model papers, syllabi at /fbise-resources/).\n"
        f"- Recent Announcements: {ann_summary}\n\n"
        "Guidelines: Keep answers helpful and under 150 words unless detailed steps are requested. "
        "If asked about private student grades/fees, direct the user to log in to their Student Portal at /accounts/login/. "
        "Never invent sensitive credentials or internal API keys."
    )


def get_groq_reply(user_message, history=None):
    """Send a chat completion request to Groq from the Django backend."""
    load_dotenv(settings.BASE_DIR / '.env', override=True)
    api_key = (getattr(settings, 'GROQ_API_KEY', '') or os.getenv('GROQ_API_KEY', '')).strip()
    if not api_key:
        return None, 'AI Assistant is not configured on the server.'

    try:
        from groq import Groq
    except ImportError:
        return None, 'Groq SDK is not installed on the server.'

    messages_payload = [{'role': 'system', 'content': build_school_system_prompt()}]

    if isinstance(history, list):
        for item in history[-10:]:
            role = item.get('role')
            content = str(item.get('content', '')).strip()
            if role in ('user', 'assistant') and content:
                messages_payload.append({'role': role, 'content': content[:1000]})

    messages_payload.append({'role': 'user', 'content': user_message[:1000]})

    model_name = (os.getenv('GROQ_MODEL') or getattr(settings, 'GROQ_MODEL', 'openai/gpt-oss-20b')).strip()
    try:
        client = Groq(api_key=api_key)
        completion = client.chat.completions.create(
            model=model_name,
            messages=messages_payload,
            temperature=0.4,
            max_tokens=900,
        )
        reply = (completion.choices[0].message.content or '').strip()
        if not reply:
            return None, 'The AI Assistant returned an empty response. Please try again.'
        return reply, None
    except Exception as exc:
        logger.warning('Groq API request failed (%s): %s', model_name, exc)
        return None, 'The AI Assistant is temporarily unavailable. Please try again in a moment.'
