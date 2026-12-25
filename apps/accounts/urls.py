from django.urls import path
from . import views

app_name = 'accounts'

urlpatterns = [
    path('login/', views.login_view, name='login'),
    path('logout/', views.logout_view, name='logout'),
    path('verify-2fa/', views.verify_2fa_view, name='verify_2fa'),
    path('setup-2fa/', views.setup_2fa_view, name='setup_2fa'),
    path('redirect/', views.redirect_dashboard, name='redirect_dashboard'),
    path('activate/<uuid:token>/', views.activate_account_view, name='activate_account'),
    path('force-password-change/', views.force_password_change_view, name='force_password_change'),
    path('profile/', views.profile_view, name='profile'),
]
