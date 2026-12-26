from django.conf import settings
from django.core.cache import cache
from django.db import models


class SchoolSettings(models.Model):
    """Singleton-style settings for public website content and school configuration."""

    school_name = models.CharField(max_length=200, default='Oakridge International Academy')
    tagline = models.CharField(max_length=255, default='Empowering Minds, Shaping Futures')
    logo = models.ImageField(upload_to='school/', blank=True, null=True)

    # Hero Section
    hero_title = models.CharField(max_length=200, default='Excellence in Education & Character')
    hero_subtitle = models.TextField(
        default='A modern, student-centered learning institution preparing tomorrow’s leaders through innovation, integrity, and academic rigor.'
    )
    hero_image = models.ImageField(upload_to='school/', blank=True, null=True)

    # About, Principal, Mission & Vision
    about_title = models.CharField(max_length=200, default='About Our School')
    about_content = models.TextField(
        default='Founded with a commitment to holistic education, our academy blends STEM excellence, humanities, arts, and athletics in a safe, inclusive campus.'
    )
    principal_name = models.CharField(max_length=150, default='Dr. Eleanor Vance')
    principal_title = models.CharField(max_length=150, default='Principal, Ph.D. in Educational Leadership')
    principal_message = models.TextField(
        default='Welcome to our school community. Every student carries unique potential, and our dedicated faculty works closely with families to nurture curiosity, resilience, and lifelong learning.'
    )
    principal_photo = models.ImageField(upload_to='school/', blank=True, null=True)

    mission = models.TextField(
        default='To provide an inspiring, equitable, and technology-enabled education that equips students with critical thinking and ethical values.'
    )
    vision = models.TextField(
        default='To be a leading educational institution recognized for academic excellence, innovation, and compassionate global citizens.'
    )

    # Admissions & Contact
    admission_info = models.TextField(
        default='Admissions are open for the upcoming academic year across Grades 1 through 12. Submit your online application along with previous academic records.'
    )
    address = models.CharField(max_length=255, default='450 Academic Boulevard, Knowledge Park, Metro City')
    phone = models.CharField(max_length=50, default='+1 (555) 234-5678')
    email = models.EmailField(default='admissions@oakridgeacademy.edu')

    # Social Links
    facebook_url = models.URLField(blank=True, default='https://facebook.com')
    twitter_url = models.URLField(blank=True, default='https://twitter.com')
    instagram_url = models.URLField(blank=True, default='https://instagram.com')
    linkedin_url = models.URLField(blank=True, default='https://linkedin.com')

    # Academic Configuration
    enable_saturday_lesson_plan = models.BooleanField(default=False)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = 'School Settings'
        verbose_name_plural = 'School Settings'

    @classmethod
    def get_solo(cls):
        cached = cache.get('school_settings_solo')
        if cached is not None:
            return cached
        obj, _ = cls.objects.get_or_create(pk=1)
        cache.set('school_settings_solo', obj, timeout=300)
        return obj

    def save(self, *args, **kwargs):
        super().save(*args, **kwargs)
        cache.set('school_settings_solo', self, timeout=300)

    def __str__(self):
        return self.school_name


class Facility(models.Model):
    """School facilities displayed on the public website."""

    title = models.CharField(max_length=120)
    description = models.TextField()
    icon_class = models.CharField(max_length=80, default='fa-solid fa-flask')
    order = models.PositiveIntegerField(default=0)

    class Meta:
        ordering = ['order', 'id']
        verbose_name_plural = 'Facilities'

    def __str__(self):
        return self.title


class Announcement(models.Model):
    """News and announcements for public site, teachers, or students."""

    class Audience(models.TextChoices):
        ALL = 'ALL', 'Everyone'
        PUBLIC = 'PUBLIC', 'Public Website'
        TEACHERS = 'TEACHERS', 'Teachers Only'
        STUDENTS = 'STUDENTS', 'Students Only'

    title = models.CharField(max_length=200)
    content = models.TextField()
    audience = models.CharField(max_length=20, choices=Audience.choices, default=Audience.ALL)
    is_pinned = models.BooleanField(default=False)
    created_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-is_pinned', '-created_at']

    def __str__(self):
        return self.title


class ContactMessage(models.Model):
    """Messages submitted via the public Contact Us form."""

    name = models.CharField(max_length=120)
    email = models.EmailField()
    subject = models.CharField(max_length=200)
    message = models.TextField()
    is_read = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-created_at']

    def __str__(self):
        return f"{self.subject} - {self.name}"
