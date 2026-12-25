from django.conf import settings
from django.db import models


class Notification(models.Model):
    """In-dashboard notification center entries."""

    class Category(models.TextChoices):
        ADMISSION = 'ADMISSION', 'Admission'
        TEACHER_REQ = 'TEACHER_REQ', 'Teacher Request'
        SECURITY = 'SECURITY', 'Security Alert'
        SYSTEM = 'SYSTEM', 'System'

    recipient = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name='notifications')
    title = models.CharField(max_length=200)
    message = models.TextField()
    category = models.CharField(max_length=20, choices=Category.choices, default=Category.SYSTEM)
    link_url = models.CharField(max_length=255, blank=True)
    is_read = models.BooleanField(default=False)
    fcm_sent = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-created_at']

    def __str__(self):
        return f"[{self.category}] {self.title} -> {self.recipient.username}"


class FCMDeviceToken(models.Model):
    """Stores Firebase Cloud Messaging device registration tokens for users (especially Admins)."""

    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name='fcm_tokens')
    token = models.TextField(unique=True)
    device_name = models.CharField(max_length=120, blank=True, default='Admin Mobile / Browser')
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"{self.user.username} - {self.device_name}"
