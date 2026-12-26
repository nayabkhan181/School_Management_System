import re
import time
from django.conf import settings
from django.contrib.auth import logout
from django.core.cache import cache
from django.http import HttpResponseForbidden, HttpResponse
from django.shortcuts import redirect
from .models import BlockedIP, SecurityLog, UserSession
from .utils import get_client_ip, log_security_event


SUSPICIOUS_PATTERNS = [
    re.compile(r'(<script|javascript:|onerror=|onload=)', re.IGNORECASE),
    re.compile(r'(\bunion\b.*\bselect\b|\bdrop\b.*\btable\b|;\s*--)', re.IGNORECASE),
    re.compile(r'(\.\./\.\./|/etc/passwd)', re.IGNORECASE),
]


class CloudflareAndSecurityMiddleware:
    """Enforces IP blocking, rate limiting, and suspicious payload detection."""

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        if not request.path.startswith(('/static/', '/media/')):
            ip = get_client_ip(request)

            # 1. Check BlockedIP (cached for 60s)
            block_key = f'blocked_ip:{ip}'
            is_blocked = cache.get(block_key)
            if is_blocked is None:
                is_blocked = BlockedIP.objects.filter(ip_address=ip, is_active=True).exists()
                cache.set(block_key, is_blocked, timeout=60)
            if is_blocked:
                return HttpResponseForbidden(
                    '<h1>403 Forbidden</h1><p>Your IP address has been blocked by the system administrator.</p>'
                )

            # 2. Per-IP sliding window rate limiting
            limit = getattr(settings, 'RATE_LIMIT_REQUESTS_PER_MINUTE', 120)
            cache_key = f'rl:{ip}:{int(time.time() // 60)}'
            count = cache.get(cache_key, 0) + 1
            cache.set(cache_key, count, timeout=65)
            if count > limit:
                if count == limit + 1:
                    log_security_event(
                        request,
                        SecurityLog.EventType.RATE_LIMIT,
                        severity=SecurityLog.Severity.WARNING,
                        details=f'Exceeded {limit} requests/min on {request.path}',
                    )
                return HttpResponse(
                    '<h1>429 Too Many Requests</h1><p>Rate limit exceeded. Please slow down.</p>',
                    status=429,
                )

            # 3. Inspect query string for common XSS/SQLi/Path Traversal probes
            qs = request.META.get('QUERY_STRING', '')
            for pattern in SUSPICIOUS_PATTERNS:
                if pattern.search(qs):
                    log_security_event(
                        request,
                        SecurityLog.EventType.SUSPICIOUS,
                        severity=SecurityLog.Severity.CRITICAL,
                        details=f'Suspicious query string blocked on {request.path}',
                    )
                    return HttpResponseForbidden('<h1>403 Forbidden</h1><p>Suspicious request blocked.</p>')

        response = self.get_response(request)
        # Add extra security headers
        response['Referrer-Policy'] = 'strict-origin-when-cross-origin'
        response['Permissions-Policy'] = 'geolocation=(), microphone=(), camera=()'
        return response


class SessionActivityMiddleware:
    """Tracks active user sessions so Admin can inspect and revoke suspicious sessions."""

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        if request.path.startswith(('/static/', '/media/')):
            return self.get_response(request)

        if request.user.is_authenticated:
            if getattr(request.user, 'is_suspended', False) or not request.user.is_active:
                logout(request)
                return redirect('accounts:login')

            session_key = request.session.session_key
            if session_key:
                active_key = f'sess_active:{session_key}'
                is_active = cache.get(active_key)
                if is_active is False:
                    logout(request)
                    return redirect('accounts:login')

                seen_key = f'sess_seen:{session_key}'
                if is_active is None or not cache.get(seen_key):
                    tracked = UserSession.objects.filter(session_key=session_key).first()
                    if tracked and not tracked.is_active:
                        cache.set(active_key, False, timeout=300)
                        logout(request)
                        return redirect('accounts:login')
                    if not tracked:
                        UserSession.objects.create(
                            user=request.user,
                            session_key=session_key,
                            ip_address=get_client_ip(request),
                            user_agent=request.META.get('HTTP_USER_AGENT', '')[:400],
                        )
                    else:
                        tracked.save(update_fields=['last_activity'])
                    cache.set(active_key, True, timeout=300)
                    cache.set(seen_key, True, timeout=300)

        return self.get_response(request)
