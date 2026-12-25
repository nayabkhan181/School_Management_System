from django.conf import settings
from django.db import models


class Examination(models.Model):
    """Represents a school examination term (e.g., Mid-Term 2026)."""

    name = models.CharField(max_length=150)
    academic_class = models.ForeignKey('academics.AcademicClass', on_delete=models.CASCADE, related_name='examinations')
    start_date = models.DateField()
    end_date = models.DateField()
    is_published = models.BooleanField(default=False)
    description = models.TextField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-start_date']

    def __str__(self):
        return f"{self.name} ({self.academic_class.name})"


class ExamPaper(models.Model):
    """Teacher-generated examination question paper."""

    teacher = models.ForeignKey('teachers.TeacherProfile', on_delete=models.CASCADE, related_name='exam_papers')
    academic_class = models.ForeignKey('academics.AcademicClass', on_delete=models.CASCADE, related_name='exam_papers')
    subject = models.ForeignKey('academics.Subject', on_delete=models.CASCADE, related_name='exam_papers')
    school_name = models.CharField(max_length=200, default='Oakridge International Academy')
    exam_title = models.CharField(max_length=200)
    total_marks = models.PositiveIntegerField(default=100)
    duration = models.CharField(max_length=80, default='2 Hours')
    instructions = models.TextField(blank=True, default='Attempt all questions. Write clearly and neatly.')
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['-created_at']

    def __str__(self):
        return f"{self.exam_title} - {self.subject.name} ({self.academic_class.name})"


class ExamQuestion(models.Model):
    """Question belonging to an ExamPaper (MCQ, Short, or Long)."""

    class QuestionType(models.TextChoices):
        MCQ = 'MCQ', 'Multiple Choice (MCQ)'
        SHORT = 'SHORT', 'Short Question'
        LONG = 'LONG', 'Long Question'

    paper = models.ForeignKey(ExamPaper, on_delete=models.CASCADE, related_name='questions')
    question_type = models.CharField(max_length=10, choices=QuestionType.choices, default=QuestionType.SHORT)
    question_text = models.TextField()
    option_a = models.CharField(max_length=255, blank=True)
    option_b = models.CharField(max_length=255, blank=True)
    option_c = models.CharField(max_length=255, blank=True)
    option_d = models.CharField(max_length=255, blank=True)
    correct_option = models.CharField(max_length=10, blank=True)
    marks = models.PositiveIntegerField(default=2)
    order = models.PositiveIntegerField(default=1)

    class Meta:
        ordering = ['order', 'id']

    def __str__(self):
        return f"Q{self.order} ({self.question_type}): {self.question_text[:40]}"


class Marks(models.Model):
    """Subject-wise marks for a student in an examination."""

    examination = models.ForeignKey(Examination, on_delete=models.CASCADE, related_name='marks')
    student = models.ForeignKey('students.StudentProfile', on_delete=models.CASCADE, related_name='marks')
    subject = models.ForeignKey('academics.Subject', on_delete=models.CASCADE, related_name='marks')
    obtained_marks = models.DecimalField(max_digits=6, decimal_places=2)
    max_marks = models.DecimalField(max_digits=6, decimal_places=2, default=100)
    remarks = models.CharField(max_length=200, blank=True)
    entered_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        unique_together = ('examination', 'student', 'subject')
        verbose_name_plural = 'Marks'

    @property
    def percentage(self):
        if self.max_marks and self.max_marks > 0:
            return round((float(self.obtained_marks) / float(self.max_marks)) * 100, 2)
        return 0.0

    @property
    def grade(self):
        pct = self.percentage
        if pct >= 90:
            return 'A+'
        if pct >= 80:
            return 'A'
        if pct >= 70:
            return 'B'
        if pct >= 60:
            return 'C'
        if pct >= 50:
            return 'D'
        return 'F'

    def __str__(self):
        return f"{self.student} | {self.subject.name}: {self.obtained_marks}/{self.max_marks}"
