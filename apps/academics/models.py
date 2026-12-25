from django.db import models


class AcademicClass(models.Model):
    """Represents a school grade/class (Grade 1-12, Matric SSC, Intermediate HSSC)."""

    class Level(models.TextChoices):
        PRIMARY = 'PRIMARY', 'Primary (Grades 1–5)'
        MIDDLE = 'MIDDLE', 'Middle (Grades 6–8)'
        MATRIC = 'MATRIC', 'Matric / SSC (Grades 9–10)'
        INTERMEDIATE = 'INTERMEDIATE', 'Intermediate / HSSC (Grades 11–12)'

    name = models.CharField(max_length=100, unique=True)
    numeric_level = models.PositiveIntegerField(default=1)
    academic_level = models.CharField(max_length=20, choices=Level.choices, default=Level.PRIMARY)
    fbise_stream = models.CharField(max_length=100, blank=True, help_text='e.g., SSC Part I, HSSC Part II')
    description = models.TextField(blank=True)

    class Meta:
        ordering = ['numeric_level', 'name']
        verbose_name = 'Class'
        verbose_name_plural = 'Classes'

    def __str__(self):
        return self.name


class Section(models.Model):
    """Represents a section within a class (e.g., Section A, Section B)."""

    academic_class = models.ForeignKey(AcademicClass, on_delete=models.CASCADE, related_name='sections')
    name = models.CharField(max_length=50)
    capacity = models.PositiveIntegerField(default=40)

    class Meta:
        unique_together = ('academic_class', 'name')
        ordering = ['academic_class__numeric_level', 'name']

    def __str__(self):
        return f"{self.academic_class.name} - {self.name}"


class Course(models.Model):
    """Represents an academic course/program."""

    name = models.CharField(max_length=150)
    code = models.CharField(max_length=30, unique=True)
    academic_class = models.ForeignKey(AcademicClass, on_delete=models.SET_NULL, null=True, blank=True, related_name='courses')
    description = models.TextField(blank=True)
    duration = models.CharField(max_length=80, default='1 Academic Year')

    class Meta:
        ordering = ['code']

    def __str__(self):
        return f"{self.code} - {self.name}"


class Subject(models.Model):
    """Subject assigned to a class and optionally a teacher."""

    name = models.CharField(max_length=120)
    code = models.CharField(max_length=30, unique=True)
    academic_class = models.ForeignKey(AcademicClass, on_delete=models.CASCADE, related_name='subjects')
    teacher = models.ForeignKey(
        'teachers.TeacherProfile', on_delete=models.SET_NULL, null=True, blank=True, related_name='assigned_subjects'
    )
    max_marks = models.PositiveIntegerField(default=100)
    syllabus = models.TextField(blank=True, help_text='FBISE syllabus chapters and topics')

    class Meta:
        ordering = ['academic_class__numeric_level', 'name']

    def __str__(self):
        return f"{self.name} ({self.academic_class.name})"


class Timetable(models.Model):
    """Weekly class timetable slot."""

    DAYS = [
        ('MONDAY', 'Monday'),
        ('TUESDAY', 'Tuesday'),
        ('WEDNESDAY', 'Wednesday'),
        ('THURSDAY', 'Thursday'),
        ('FRIDAY', 'Friday'),
        ('SATURDAY', 'Saturday'),
    ]

    academic_class = models.ForeignKey(AcademicClass, on_delete=models.CASCADE, related_name='timetables')
    section = models.ForeignKey(Section, on_delete=models.CASCADE, related_name='timetables', null=True, blank=True)
    subject = models.ForeignKey(Subject, on_delete=models.CASCADE, related_name='timetables')
    teacher = models.ForeignKey('teachers.TeacherProfile', on_delete=models.SET_NULL, null=True, blank=True, related_name='timetables')
    day_of_week = models.CharField(max_length=15, choices=DAYS)
    start_time = models.TimeField()
    end_time = models.TimeField()
    room_number = models.CharField(max_length=30, blank=True)

    class Meta:
        ordering = ['day_of_week', 'start_time']

    def __str__(self):
        return f"{self.academic_class.name} | {self.day_of_week} {self.start_time:%H:%M} - {self.subject.name}"


class LessonPlan(models.Model):
    """Weekly daily lesson plan created by teachers."""

    DAYS = [
        ('MONDAY', 'Monday'),
        ('TUESDAY', 'Tuesday'),
        ('WEDNESDAY', 'Wednesday'),
        ('THURSDAY', 'Thursday'),
        ('FRIDAY', 'Friday'),
        ('SATURDAY', 'Saturday'),
    ]

    teacher = models.ForeignKey('teachers.TeacherProfile', on_delete=models.CASCADE, related_name='lesson_plans')
    academic_class = models.ForeignKey(AcademicClass, on_delete=models.CASCADE, related_name='lesson_plans')
    subject = models.ForeignKey(Subject, on_delete=models.CASCADE, related_name='lesson_plans')
    week_start_date = models.DateField()
    day_of_week = models.CharField(max_length=15, choices=DAYS)
    topic = models.CharField(max_length=255)
    learning_objectives = models.TextField()
    teaching_activities = models.TextField()
    required_materials = models.TextField(blank=True)
    homework = models.TextField(blank=True)
    notes = models.TextField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['-week_start_date', 'day_of_week']
        unique_together = ('teacher', 'subject', 'week_start_date', 'day_of_week')

    def __str__(self):
        return f"{self.day_of_week} ({self.week_start_date}) - {self.subject.name}: {self.topic}"


class StudyResource(models.Model):
    """FBISE educational resources: notes, past papers, model papers, exam prep."""

    class ResourceType(models.TextChoices):
        NOTES = 'NOTES', 'Study Notes & Material'
        PAST_PAPER = 'PAST_PAPER', 'Past Paper'
        MODEL_PAPER = 'MODEL_PAPER', 'Model Paper'
        EXAM_PREP = 'EXAM_PREP', 'Exam Preparation Guide'
        SYLLABUS = 'SYLLABUS', 'FBISE Syllabus'

    title = models.CharField(max_length=200)
    resource_type = models.CharField(max_length=20, choices=ResourceType.choices, default=ResourceType.NOTES)
    academic_class = models.ForeignKey(AcademicClass, on_delete=models.CASCADE, related_name='resources')
    subject = models.ForeignKey(Subject, on_delete=models.SET_NULL, null=True, blank=True, related_name='resources')
    year = models.CharField(max_length=20, blank=True, help_text='e.g., 2025 or 2026')
    description = models.TextField(blank=True)
    file = models.FileField(upload_to='fbise_resources/', blank=True, null=True)
    external_url = models.URLField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['academic_class__numeric_level', '-created_at']

    def __str__(self):
        return f"[{self.get_resource_type_display()}] {self.title} ({self.academic_class.name})"
