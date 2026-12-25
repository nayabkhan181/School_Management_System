from django.urls import include, path
from . import views

app_name = 'core'

urlpatterns = [
    path('', views.home, name='home'),
    path('teachers/', views.teachers_directory, name='teachers_directory'),
    path('teachers/<int:teacher_id>/', views.teacher_public_profile, name='teacher_public_profile'),
    path('classes/<int:class_id>/', views.class_detail, name='class_detail'),
    path('fbise-resources/', views.fbise_resources_public, name='fbise_resources'),
    path('chatbot/ask/', views.chatbot_api, name='chatbot_api'),
    path('contact/', views.contact_submit, name='contact_submit'),
    path('admin-panel/', include('apps.core.admin_urls')),
]
