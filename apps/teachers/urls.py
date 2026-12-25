from django.urls import path
from . import views

app_name = 'teachers'

urlpatterns = [
    path('', views.teacher_dashboard, name='dashboard'),
    path('students/', views.teacher_students, name='students'),
    path('attendance/', views.teacher_attendance, name='attendance'),
    path('marks/', views.teacher_marks, name='marks'),
    path('assignments/', views.teacher_assignments, name='assignments'),
    path('papers/', views.teacher_papers, name='papers'),
    path('papers/<int:paper_id>/', views.teacher_paper_detail, name='paper_detail'),
    path('papers/<int:paper_id>/pdf/', views.teacher_paper_pdf, name='paper_pdf'),
    path('lesson-plans/', views.teacher_lesson_plans, name='lesson_plans'),
    path('reports/', views.teacher_performance_reports, name='reports'),
]
