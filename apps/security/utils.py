from django.conf import settings
from django.utils import timezone
from .models import AuditLog, SecurityLog


def get_client_ip(request):
    """Extract real client IP, prioritizing Cloudflare CF-Connecting-IP when behind Cloudflare."""
    cf_ip = request.META.get('HTTP_CF_CONNECTING_IP')
    if cf_ip:
        return cf_ip.strip()
    x_forwarded_for = request.META.get('HTTP_X_FORWARDED_FOR')
    if x_forwarded_for and getattr(settings, 'USE_CLOUDFLARE_PROXY', False):
        return x_forwarded_for.split(',')[0].strip()
    return request.META.get('REMOTE_ADDR', '0.0.0.0')


def log_security_event(
    request,
    event_type,
    severity=SecurityLog.Severity.INFO,
    user=None,
    username_attempted='',
    details='',
):
    """Create a SecurityLog entry and alert admins on WARNING/CRITICAL events."""
    ip = get_client_ip(request) if request else None
    cf_ray = request.META.get('HTTP_CF_RAY', '') if request else ''
    cf_country = request.META.get('HTTP_CF_IPCOUNTRY', '') if request else ''
    user_agent = request.META.get('HTTP_USER_AGENT', '')[:500] if request else ''

    entry = SecurityLog.objects.create(
        user=user,
        username_attempted=username_attempted or (user.username if user else ''),
        event_type=event_type,
        severity=severity,
        ip_address=ip,
        cf_ray=cf_ray,
        cf_country=cf_country,
        user_agent=user_agent,
        details=details,
    )

    if severity in (SecurityLog.Severity.WARNING, SecurityLog.Severity.CRITICAL):
        from apps.notifications.services import notify_admins
        notify_admins(
            title=f"Security Alert: {entry.get_event_type_display()}",
            message=f"IP: {ip or 'Unknown'} | User: {entry.username_attempted or 'N/A'} | {details}",
            category='SECURITY',
            link_url='/admin-panel/security/',
        )
    return entry


def log_audit_event(request, action, target_model='', target_id='', details=''):
    """Record an administrative or sensitive action in AuditLog."""
    user = request.user if request and request.user.is_authenticated else None
    ip = get_client_ip(request) if request else None
    return AuditLog.objects.create(
        user=user,
        action=action,
        target_model=target_model,
        target_id=str(target_id),
        details=details,
        ip_address=ip,
    )
