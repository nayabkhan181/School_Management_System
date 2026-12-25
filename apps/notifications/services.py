import logging
import os
from django.conf import settings
from django.contrib.auth import get_user_model
from .models import FCMDeviceToken, Notification

logger = logging.getLogger(__name__)
_firebase_initialized = False


def _ensure_firebase_init():
    """Initialize Firebase Admin SDK once if credentials are configured."""
    global _firebase_initialized
    if _firebase_initialized:
        return True
    if not getattr(settings, 'FCM_ENABLED', False):
        return False
    cred_path = getattr(settings, 'FIREBASE_CREDENTIALS_PATH', '')
    if not cred_path or not os.path.exists(cred_path):
        return False
    try:
        import firebase_admin
        from firebase_admin import credentials
        if not firebase_admin._apps:
            cred = credentials.Certificate(cred_path)
            firebase_admin.initialize_app(cred)
        _firebase_initialized = True
        return True
    except Exception as exc:
        logger.warning('Firebase initialization skipped: %s', exc)
        return False


def send_fcm_to_user(user, title, message, data=None):
    """Send FCM push notification to all active device tokens for a user."""
    if not _ensure_firebase_init():
        return False
    tokens = list(FCMDeviceToken.objects.filter(user=user, is_active=True).values_list('token', flat=True))
    if not tokens:
        return False
    try:
        from firebase_admin import messaging
        msg = messaging.MulticastMessage(
            notification=messaging.Notification(title=title, body=message[:200]),
            data={k: str(v) for k, v in (data or {}).items()},
            tokens=tokens,
        )
        messaging.send_each_for_multicast(msg)
        return True
    except Exception as exc:
        logger.warning('FCM send failed: %s', exc)
        return False


def notify_admins(title, message, category='SYSTEM', link_url=''):
    """Create in-dashboard notifications for all Admins and push via FCM if configured."""
    User = get_user_model()
    admins = User.objects.filter(role=User.Role.ADMIN, is_active=True, is_suspended=False)
    created = []
    for admin in admins:
        fcm_ok = send_fcm_to_user(admin, title, message, data={'category': category, 'link_url': link_url})
        notif = Notification.objects.create(
            recipient=admin,
            title=title,
            message=message,
            category=category,
            link_url=link_url,
            fcm_sent=fcm_ok,
        )
        created.append(notif)
    return created
