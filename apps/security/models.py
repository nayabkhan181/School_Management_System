from django.conf import settings
from django.db import models


class SecurityLog(models.Model):
    """Tracks authentication events, brute-force attempts, IP blocks, and security alerts."""

    class EventType(models.TextChoices):
        LOGIN_SUCCESS = 'LOGIN_SUCCESS', 'Login Success'
        LOGIN_FAILED = 'LOGIN_FAILED', 'Login Failed'
        ACCOUNT_LOCKED = 'ACCOUNT_LOCKED', 'Account Locked'
        RATE_LIMIT = 'RATE_LIMIT', 'Rate Limit Exceeded'
        IP_BLOCKED = 'IP_BLOCKED', 'Blocked IP Access'
        SUSPICIOUS = 'SUSPICIOUS', 'Suspicious Activity'
        SESSION_REVOKED = 'SESSION_REVOKED', 'Session Revoked'
        TWO_FACTOR_FAILED = 'TWO_FACTOR_FAILED', '2FA Failed'

    class Severity(models.TextChoices):
        INFO = 'INFO', 'Info'
        WARNING = 'WARNING', 'Warning'
        CRITICAL = 'CRITICAL', 'Critical'

    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True)
    username_attempted = models.CharField(max_length=150, blank=True)
    event_type = models.CharField(max_length=30, choices=EventType.choices)
    severity = models.CharField(max_length=15, choices=Severity.choices, default=Severity.INFO)
    ip_address = models.GenericIPAddressField(null=True, blank=True)
    cf_ray = models.CharField(max_length=80, blank=True, help_text='Cloudflare CF-Ray header if behind Cloudflare')
    cf_country = models.CharField(max_length=10, blank=True)
    user_agent = models.TextField(blank=True)
    details = models.TextField(blank=True)
    is_resolved = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-created_at']

    def __str__(self):
        return f"[{self.severity}] {self.event_type} - {self.ip_address}"


class AuditLog(models.Model):
    """Records administrative and sensitive user actions."""

    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True)
    action = models.CharField(max_length=150)
    target_model = models.CharField(max_length=100, blank=True)
    target_id = models.CharField(max_length=60, blank=True)
    details = models.TextField(blank=True)
    ip_address = models.GenericIPAddressField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-created_at']

    def __str__(self):
        return f"{self.user} - {self.action}"


class BlockedIP(models.Model):
    """IP addresses blocked by Admin or automated security rules."""

    ip_address = models.GenericIPAddressField(unique=True)
    reason = models.CharField(max_length=255)
    blocked_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True)
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-created_at']

    def __str__(self):
        return f"{self.ip_address} ({'Active' if self.is_active else 'Inactive'})"


class UserSession(models.Model):
    """Tracks active user sessions so Admin can inspect and revoke suspicious sessions."""

    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name='tracked_sessions')
    session_key = models.CharField(max_length=64, unique=True)
    ip_address = models.GenericIPAddressField(null=True, blank=True)
    user_agent = models.TextField(blank=True)
    is_active = models.BooleanField(default=True)
    last_activity = models.DateTimeField(auto_now=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-last_activity']

    def __str__(self):
        return f"{self.user.username} @ {self.ip_address}"
