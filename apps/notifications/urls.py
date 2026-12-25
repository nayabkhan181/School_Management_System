from django.urls import path
from . import views

app_name = 'notifications'

urlpatterns = [
    path('', views.notification_center, name='center'),
    path('fcm/register/', views.register_fcm_token_api, name='register_fcm'),
]
