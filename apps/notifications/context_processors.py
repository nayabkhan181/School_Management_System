from .models import Notification


def notifications_context(request):
    if request.user.is_authenticated and not request.path.startswith('/accounts/login'):
        recent = list(Notification.objects.filter(recipient=request.user)[:6])
        unread_count = (
            Notification.objects.filter(recipient=request.user, is_read=False).count()
            if any(not n.is_read for n in recent)
            else 0
        )
        return {
            'unread_notifications_count': unread_count,
            'recent_notifications': recent,
        }
    return {'unread_notifications_count': 0, 'recent_notifications': []}
