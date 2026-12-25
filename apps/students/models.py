from django.conf import settings
from django.db import models


class ParentProfile(models.Model):
    """Parent/Guardian profile linked to students."""

    user = models.OneToOneField(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True, related_name='parent_profile'
    )
    full_name = models.CharField(max_length=150)
    phone = models.CharField(max_length=30)
    email = models.EmailField(blank=True)
    address = models.TextField(blank=True)

    def __str__(self):
        return f"{self.full_name} ({self.phone})"


class StudentProfile(models.Model):
    """Student profile with strict isolation to their own records."""

    class Gender(models.TextChoices):
        MALE = 'M', 'Male'
        FEMALE = 'F', 'Female'
        OTHER = 'O', 'Other'

    user = models.OneToOneField(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name='student_profile')
    admission_number = models.CharField(max_length=30, unique=True)
    father_name = models.CharField(max_length=150)
    date_of_birth = models.DateField()
    gender = models.CharField(max_length=1, choices=Gender.choices, default=Gender.MALE)
    guardian_phone = models.CharField(max_length=30)
    address = models.TextField()
    previous_school = models.CharField(max_length=200, blank=True)
    academic_class = models.ForeignKey(
        'academics.AcademicClass', on_delete=models.SET_NULL, null=True, blank=True, related_name='students'
    )
    section = models.ForeignKey(
        'academics.Section', on_delete=models.SET_NULL, null=True, blank=True, related_name='students'
    )
    parent = models.ForeignKey(ParentProfile, on_delete=models.SET_NULL, null=True, blank=True, related_name='children')
    photo = models.ImageField(upload_to='students/photos/', blank=True, null=True)
    admission_date = models.DateField(auto_now_add=True)

    class Meta:
        ordering = ['admission_number']

    def __str__(self):
        return f"{self.user.get_full_name() or self.user.username} ({self.admission_number})"


class AdmissionApplication(models.Model):
    """Online student admission application submitted from the public website."""

    class Status(models.TextChoices):
        PENDING = 'PENDING', 'Pending Review'
        APPROVED = 'APPROVED', 'Approved'
        REJECTED = 'REJECTED', 'Rejected'

    full_name = models.CharField(max_length=150)
    father_name = models.CharField(max_length=150)
    date_of_birth = models.DateField()
    gender = models.CharField(max_length=1, choices=StudentProfile.Gender.choices, default=StudentProfile.Gender.MALE)
    guardian_phone = models.CharField(max_length=30)
    email = models.EmailField()
    address = models.TextField()
    previous_school = models.CharField(max_length=200, blank=True)
    requested_class = models.ForeignKey(
        'academics.AcademicClass', on_delete=models.SET_NULL, null=True, related_name='admission_applications'
    )
    photo = models.ImageField(upload_to='admissions/photos/', blank=True, null=True)
    documents = models.FileField(upload_to='admissions/documents/', blank=True, null=True)
    status = models.CharField(max_length=20, choices=Status.choices, default=Status.PENDING)
    admin_remarks = models.TextField(blank=True)
    reviewed_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True, related_name='reviewed_admissions'
    )
    reviewed_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-created_at']

    def __str__(self):
        return f"{self.full_name} -> {self.requested_class} ({self.status})"


class Enrollment(models.Model):
    """Tracks student enrollment in a class/section/academic year."""

    student = models.ForeignKey(StudentProfile, on_delete=models.CASCADE, related_name='enrollments')
    academic_class = models.ForeignKey('academics.AcademicClass', on_delete=models.CASCADE, related_name='enrollments')
    section = models.ForeignKey('academics.Section', on_delete=models.SET_NULL, null=True, blank=True)
    academic_year = models.CharField(max_length=20, default='2026-2027')
    enrolled_at = models.DateField(auto_now_add=True)
    is_active = models.BooleanField(default=True)

    class Meta:
        unique_together = ('student', 'academic_class', 'academic_year')

    def __str__(self):
        return f"{self.student} - {self.academic_class} ({self.academic_year})"
