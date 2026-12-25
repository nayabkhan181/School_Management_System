from .models import Notification


def notifications_context(request):
    if request.user.is_authenticated:
        unread_qs = Notification.objects.filter(recipient=request.user, is_read=False)
        return {
            'unread_notifications_count': unread_qs.count(),
            'recent_notifications': Notification.objects.filter(recipient=request.user)[:6],
        }
    return {'unread_notifications_count': 0, 'recent_notifications': []}
