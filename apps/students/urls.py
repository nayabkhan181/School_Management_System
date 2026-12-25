from django.urls import path
from . import views

app_name = 'students'

urlpatterns = [
    path('admission/', views.public_admission_view, name='public_admission'),
    path('register/', views.student_register_view, name='register'),
    path('', views.student_dashboard, name='dashboard'),
    path('fbise/', views.student_fbise_portal, name='fbise_portal'),
    path('results/', views.student_results, name='results'),
    path('results/<int:exam_id>/pdf/', views.student_marksheet_pdf, name='marksheet_pdf'),
    path('attendance/', views.student_attendance, name='attendance'),
    path('academics/', views.student_academics, name='academics'),
    path('fees/', views.student_fees, name='fees'),
]
