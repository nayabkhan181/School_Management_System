from datetime import date, timedelta
from django.contrib import messages
from django.db.models import Avg
from django.http import HttpResponse
from django.shortcuts import get_object_or_404, redirect, render
from apps.academics.models import AcademicClass, LessonPlan, Subject, Timetable
from apps.accounts.decorators import teacher_required
from apps.attendance.models import Attendance
from apps.core.models import Announcement, SchoolSettings
from apps.core.pdf_utils import generate_exam_paper_pdf
from apps.examinations.models import Examination, ExamPaper, ExamQuestion, Marks
from apps.students.models import StudentProfile
from .models import Assignment, Homework, TeacherProfile


def _get_teacher(request):
    return get_object_or_404(TeacherProfile, user=request.user)


@teacher_required
def teacher_dashboard(request):
    teacher = _get_teacher(request)
    subjects = Subject.objects.filter(teacher=teacher).select_related('academic_class')
    assigned_classes = teacher.assigned_classes.all()
    class_ids = set(assigned_classes.values_list('id', flat=True)) | set(subjects.values_list('academic_class_id', flat=True))
    students_count = StudentProfile.objects.filter(academic_class_id__in=class_ids).count()
    announcements = Announcement.objects.filter(audience__in=['ALL', 'TEACHERS'])[:5]

    papers_qs = ExamPaper.objects.filter(teacher=teacher)
    lesson_plans_qs = LessonPlan.objects.filter(teacher=teacher).select_related('subject', 'academic_class')
    timetable_slots = Timetable.objects.filter(teacher=teacher).select_related('academic_class', 'subject')[:6]
    recent_assignments = Assignment.objects.filter(teacher=teacher).select_related('subject', 'academic_class')[:4]

    return render(request, 'teacher_panel/dashboard.html', {
        'teacher': teacher,
        'subjects': subjects,
        'assigned_classes': assigned_classes,
        'students_count': students_count,
        'papers_count': papers_qs.count(),
        'lesson_plans_count': lesson_plans_qs.count(),
        'recent_lesson_plans': lesson_plans_qs[:4],
        'timetable_slots': timetable_slots,
        'recent_assignments': recent_assignments,
        'announcements': announcements,
    })


@teacher_required
def teacher_students(request):
    teacher = _get_teacher(request)
    subjects = Subject.objects.filter(teacher=teacher)
    class_ids = set(teacher.assigned_classes.values_list('id', flat=True)) | set(subjects.values_list('academic_class_id', flat=True))
    students = StudentProfile.objects.filter(academic_class_id__in=class_ids).select_related('user', 'academic_class', 'section')
    return render(request, 'teacher_panel/students.html', {'students': students, 'teacher': teacher})


@teacher_required
def teacher_attendance(request):
    teacher = _get_teacher(request)
    subjects = Subject.objects.filter(teacher=teacher)
    class_ids = set(teacher.assigned_classes.values_list('id', flat=True)) | set(subjects.values_list('academic_class_id', flat=True))
    classes = AcademicClass.objects.filter(id__in=class_ids)

    selected_class_id = request.GET.get('class_id') or request.POST.get('class_id')
    att_date = request.GET.get('date') or request.POST.get('date') or date.today().isoformat()
    students = []
    existing_map = {}

    if selected_class_id:
        students = StudentProfile.objects.filter(academic_class_id=selected_class_id).select_related('user')
        if request.method == 'POST':
            cls = get_object_or_404(AcademicClass, id=selected_class_id)
            for s in students:
                status = request.POST.get(f'status_{s.id}', 'PRESENT')
                remarks = request.POST.get(f'remarks_{s.id}', '').strip()
                Attendance.objects.update_or_create(
                    student=s,
                    date=att_date,
                    defaults={
                        'academic_class': cls,
                        'status': status,
                        'remarks': remarks,
                        'marked_by': request.user,
                    },
                )
            messages.success(request, f'Attendance saved for {cls.name} on {att_date}.')
            return redirect(f"{request.path}?class_id={selected_class_id}&date={att_date}")

        existing = Attendance.objects.filter(academic_class_id=selected_class_id, date=att_date)
        existing_map = {a.student_id: a for a in existing}

    return render(request, 'teacher_panel/attendance.html', {
        'classes': classes,
        'selected_class_id': selected_class_id,
        'att_date': att_date,
        'students': students,
        'existing_map': existing_map,
    })


@teacher_required
def teacher_marks(request):
    teacher = _get_teacher(request)
    subjects = Subject.objects.filter(teacher=teacher).select_related('academic_class')
    exams = Examination.objects.all()

    exam_id = request.GET.get('exam_id') or request.POST.get('exam_id')
    subject_id = request.GET.get('subject_id') or request.POST.get('subject_id')
    students = []
    marks_map = {}

    if exam_id and subject_id:
        subject = get_object_or_404(Subject, id=subject_id, teacher=teacher)
        exam = get_object_or_404(Examination, id=exam_id)
        students = StudentProfile.objects.filter(academic_class=subject.academic_class).select_related('user')

        if request.method == 'POST':
            for s in students:
                val = request.POST.get(f'marks_{s.id}')
                if val is not None and val != '':
                    Marks.objects.update_or_create(
                        examination=exam,
                        student=s,
                        subject=subject,
                        defaults={
                            'obtained_marks': float(val),
                            'max_marks': subject.max_marks,
                            'remarks': request.POST.get(f'remarks_{s.id}', '').strip(),
                            'entered_by': request.user,
                        },
                    )
            messages.success(request, f'Marks saved for {subject.name} ({exam.name}).')
            return redirect(f"{request.path}?exam_id={exam_id}&subject_id={subject_id}")

        existing = Marks.objects.filter(examination=exam, subject=subject)
        marks_map = {m.student_id: m for m in existing}

    return render(request, 'teacher_panel/marks.html', {
        'subjects': subjects,
        'exams': exams,
        'exam_id': exam_id,
        'subject_id': subject_id,
        'students': students,
        'marks_map': marks_map,
    })


@teacher_required
def teacher_assignments(request):
    teacher = _get_teacher(request)
    subjects = Subject.objects.filter(teacher=teacher).select_related('academic_class')

    if request.method == 'POST':
        kind = request.POST.get('kind')
        sub = get_object_or_404(Subject, id=request.POST.get('subject'), teacher=teacher)
        if kind == 'assignment':
            Assignment.objects.create(
                teacher=teacher,
                academic_class=sub.academic_class,
                subject=sub,
                title=request.POST.get('title').strip(),
                description=request.POST.get('description').strip(),
                due_date=request.POST.get('due_date'),
                max_marks=int(request.POST.get('max_marks') or 100),
                attachment=request.FILES.get('attachment'),
            )
            messages.success(request, 'Assignment created.')
        elif kind == 'homework':
            Homework.objects.create(
                teacher=teacher,
                academic_class=sub.academic_class,
                subject=sub,
                title=request.POST.get('title').strip(),
                description=request.POST.get('description').strip(),
                due_date=request.POST.get('due_date'),
            )
            messages.success(request, 'Homework posted.')
        return redirect('teachers:assignments')

    return render(request, 'teacher_panel/assignments.html', {
        'subjects': subjects,
        'assignments': Assignment.objects.filter(teacher=teacher).select_related('subject', 'academic_class'),
        'homeworks': Homework.objects.filter(teacher=teacher).select_related('subject', 'academic_class'),
    })


# ---------- EXAMINATION PAPER GENERATOR ----------

@teacher_required
def teacher_papers(request):
    teacher = _get_teacher(request)
    subjects = Subject.objects.filter(teacher=teacher).select_related('academic_class')
    school = SchoolSettings.get_solo()

    if request.method == 'POST':
        sub = get_object_or_404(Subject, id=request.POST.get('subject'), teacher=teacher)
        paper = ExamPaper.objects.create(
            teacher=teacher,
            academic_class=sub.academic_class,
            subject=sub,
            school_name=request.POST.get('school_name', school.school_name).strip(),
            exam_title=request.POST.get('exam_title').strip(),
            total_marks=int(request.POST.get('total_marks') or 100),
            duration=request.POST.get('duration', '2 Hours').strip(),
            instructions=request.POST.get('instructions', '').strip(),
        )
        messages.success(request, 'Exam paper created! Now add questions below.')
        return redirect('teachers:paper_detail', paper_id=paper.id)

    papers = ExamPaper.objects.filter(teacher=teacher).select_related('academic_class', 'subject')
    return render(request, 'teacher_panel/papers.html', {
        'papers': papers, 'subjects': subjects, 'school': school
    })


@teacher_required
def teacher_paper_detail(request, paper_id):
    teacher = _get_teacher(request)
    paper = get_object_or_404(ExamPaper, id=paper_id, teacher=teacher)

    if request.method == 'POST':
        action = request.POST.get('action')
        if action == 'add_question':
            q_count = paper.questions.count() + 1
            ExamQuestion.objects.create(
                paper=paper,
                question_type=request.POST.get('question_type', 'SHORT'),
                question_text=request.POST.get('question_text').strip(),
                option_a=request.POST.get('option_a', '').strip(),
                option_b=request.POST.get('option_b', '').strip(),
                option_c=request.POST.get('option_c', '').strip(),
                option_d=request.POST.get('option_d', '').strip(),
                correct_option=request.POST.get('correct_option', '').strip(),
                marks=int(request.POST.get('marks') or 2),
                order=q_count,
            )
            messages.success(request, 'Question added to paper.')
        elif action == 'delete_question':
            ExamQuestion.objects.filter(id=request.POST.get('q_id'), paper=paper).delete()
            messages.info(request, 'Question removed.')
        elif action == 'update_meta':
            paper.school_name = request.POST.get('school_name', paper.school_name).strip()
            paper.exam_title = request.POST.get('exam_title', paper.exam_title).strip()
            paper.total_marks = int(request.POST.get('total_marks') or paper.total_marks)
            paper.duration = request.POST.get('duration', paper.duration).strip()
            paper.instructions = request.POST.get('instructions', paper.instructions).strip()
            paper.save()
            messages.success(request, 'Paper details updated.')
        return redirect('teachers:paper_detail', paper_id=paper.id)

    return render(request, 'teacher_panel/paper_detail.html', {
        'paper': paper,
        'questions': paper.questions.all(),
    })


@teacher_required
def teacher_paper_pdf(request, paper_id):
    teacher = _get_teacher(request)
    paper = get_object_or_404(ExamPaper, id=paper_id, teacher=teacher)
    pdf_buf = generate_exam_paper_pdf(paper)
    resp = HttpResponse(pdf_buf.getvalue(), content_type='application/pdf')
    resp['Content-Disposition'] = f'inline; filename="exam_paper_{paper.id}.pdf"'
    return resp


# ---------- WEEKLY LESSON PLANNING ----------

@teacher_required
def teacher_lesson_plans(request):
    teacher = _get_teacher(request)
    school = SchoolSettings.get_solo()
    subjects = Subject.objects.filter(teacher=teacher).select_related('academic_class')

    days = ['MONDAY', 'TUESDAY', 'WEDNESDAY', 'THURSDAY', 'FRIDAY']
    if school.enable_saturday_lesson_plan:
        days.append('SATURDAY')

    today = date.today()
    monday = today - timedelta(days=today.weekday())
    week_start = request.GET.get('week') or monday.isoformat()

    if request.method == 'POST':
        sub = get_object_or_404(Subject, id=request.POST.get('subject'), teacher=teacher)
        day = request.POST.get('day_of_week')
        w_date = request.POST.get('week_start_date') or week_start
        LessonPlan.objects.update_or_create(
            teacher=teacher,
            subject=sub,
            week_start_date=w_date,
            day_of_week=day,
            defaults={
                'academic_class': sub.academic_class,
                'topic': request.POST.get('topic').strip(),
                'learning_objectives': request.POST.get('learning_objectives').strip(),
                'teaching_activities': request.POST.get('teaching_activities').strip(),
                'required_materials': request.POST.get('required_materials', '').strip(),
                'homework': request.POST.get('homework', '').strip(),
                'notes': request.POST.get('notes', '').strip(),
            },
        )
        messages.success(request, f'Lesson plan saved for {day} ({sub.name}).')
        return redirect(f"{request.path}?week={w_date}")

    plans = LessonPlan.objects.filter(teacher=teacher, week_start_date=week_start).select_related('subject', 'academic_class')
    return render(request, 'teacher_panel/lesson_plans.html', {
        'days': days,
        'subjects': subjects,
        'week_start': week_start,
        'plans': plans,
        'saturday_enabled': school.enable_saturday_lesson_plan,
    })


@teacher_required
def teacher_performance_reports(request):
    teacher = _get_teacher(request)
    subjects = Subject.objects.filter(teacher=teacher)
    report_rows = (
        Marks.objects.filter(subject__in=subjects)
        .values('student__admission_number', 'student__user__first_name', 'student__user__last_name', 'subject__name')
        .annotate(avg_marks=Avg('obtained_marks'))
        .order_by('-avg_marks')
    )
    return render(request, 'teacher_panel/reports.html', {'report_rows': report_rows})
