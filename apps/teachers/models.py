from django.conf import settings
from django.db import models


class TeacherProfile(models.Model):
    """Profile for an approved teacher."""

    user = models.OneToOneField(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name='teacher_profile')
    employee_id = models.CharField(max_length=30, unique=True)
    qualification = models.CharField(max_length=200)
    specialization = models.CharField(max_length=150)
    experience_years = models.PositiveIntegerField(default=0)
    bio = models.TextField(blank=True)
    photo = models.ImageField(upload_to='teachers/photos/', blank=True, null=True)
    assigned_classes = models.ManyToManyField('academics.AcademicClass', blank=True, related_name='teachers')
    joining_date = models.DateField(auto_now_add=True)
    is_active_teacher = models.BooleanField(default=True)
    is_demo = models.BooleanField(default=False)

    @property
    def avatar_url(self):
        if self.photo:
            return self.photo.url
        idx = ((self.id or 1) - 1) % 4 + 1
        return f"/static/img/teachers/teacher_{idx}.jpg"

    def __str__(self):
        return f"{self.user.get_full_name() or self.user.username} ({self.employee_id})"


class Assignment(models.Model):
    """Assignment created by a teacher for a class & subject."""

    teacher = models.ForeignKey(TeacherProfile, on_delete=models.CASCADE, related_name='assignments')
    academic_class = models.ForeignKey('academics.AcademicClass', on_delete=models.CASCADE, related_name='assignments')
    subject = models.ForeignKey('academics.Subject', on_delete=models.CASCADE, related_name='assignments')
    title = models.CharField(max_length=200)
    description = models.TextField()
    due_date = models.DateField()
    max_marks = models.PositiveIntegerField(default=100)
    attachment = models.FileField(upload_to='assignments/', blank=True, null=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-created_at']

    def __str__(self):
        return f"{self.title} ({self.academic_class.name} - {self.subject.name})"


class Homework(models.Model):
    """Daily homework assigned by a teacher."""

    teacher = models.ForeignKey(TeacherProfile, on_delete=models.CASCADE, related_name='homeworks')
    academic_class = models.ForeignKey('academics.AcademicClass', on_delete=models.CASCADE, related_name='homeworks')
    subject = models.ForeignKey('academics.Subject', on_delete=models.CASCADE, related_name='homeworks')
    title = models.CharField(max_length=200)
    description = models.TextField()
    assigned_date = models.DateField(auto_now_add=True)
    due_date = models.DateField()

    class Meta:
        ordering = ['-assigned_date', '-id']

    def __str__(self):
        return f"{self.title} ({self.academic_class.name})"
