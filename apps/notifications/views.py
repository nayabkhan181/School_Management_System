from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.http import JsonResponse
from django.shortcuts import redirect, render
from django.views.decorators.http import require_POST
from .models import FCMDeviceToken, Notification


@login_required
def notification_center(request):
    if request.method == 'POST':
        action = request.POST.get('action')
        if action == 'mark_all_read':
            Notification.objects.filter(recipient=request.user, is_read=False).update(is_read=True)
            messages.success(request, 'All notifications marked as read.')
        elif action == 'register_fcm':
            token = request.POST.get('fcm_token', '').strip()
            device_name = request.POST.get('device_name', 'Admin Device').strip()
            if token:
                FCMDeviceToken.objects.update_or_create(
                    token=token, defaults={'user': request.user, 'device_name': device_name, 'is_active': True}
                )
                messages.success(request, 'FCM device token registered for mobile push alerts.')
        return redirect('notifications:center')

    notifs = Notification.objects.filter(recipient=request.user)
    tokens = FCMDeviceToken.objects.filter(user=request.user, is_active=True)
    return render(request, 'notifications/center.html', {'notifications': notifs, 'tokens': tokens})


@login_required
@require_POST
def register_fcm_token_api(request):
    token = request.POST.get('token', '').strip()
    if not token:
        return JsonResponse({'error': 'Token is required'}, status=400)
    FCMDeviceToken.objects.update_or_create(
        token=token, defaults={'user': request.user, 'device_name': request.POST.get('device_name', 'Web/Mobile'), 'is_active': True}
    )
    return JsonResponse({'status': 'registered'})
