from django.urls import path
from . import admin_views

urlpatterns = [
    path('', admin_views.admin_dashboard, name='admin_dashboard'),
    path('students/', admin_views.admin_students, name='admin_students'),
    path('students/<int:student_id>/', admin_views.admin_student_detail, name='admin_student_detail'),
    path('admissions/', admin_views.admin_admissions, name='admin_admissions'),
    path('requests/', admin_views.admin_requests, name='admin_requests'),
    path('teachers/', admin_views.admin_teachers, name='admin_teachers'),
    path('teachers/<int:teacher_id>/', admin_views.admin_teacher_detail, name='admin_teacher_detail'),
    path('teachers/requests/', admin_views.admin_teacher_requests, name='admin_teacher_requests'),
    path('logins/teachers/', admin_views.admin_teacher_logins, name='admin_teacher_logins'),
    path('logins/students/', admin_views.admin_student_logins, name='admin_student_logins'),
    path('academics/', admin_views.admin_academics, name='admin_academics'),
    path('resources/', admin_views.admin_resources, name='admin_resources'),
    path('examinations/', admin_views.admin_examinations, name='admin_examinations'),
    path('examinations/<int:exam_id>/marksheet/<int:student_id>/pdf/', admin_views.admin_marksheet_pdf, name='admin_marksheet_pdf'),
    path('attendance/', admin_views.admin_attendance, name='admin_attendance'),
    path('fees/', admin_views.admin_fees, name='admin_fees'),
    path('fees/receipt/<int:payment_id>/pdf/', admin_views.admin_fee_receipt_pdf, name='admin_fee_receipt_pdf'),
    path('timetable/', admin_views.admin_timetable, name='admin_timetable'),
    path('website/', admin_views.admin_website_settings, name='admin_website_settings'),
    path('users/', admin_views.admin_users, name='admin_users'),
    path('security/', admin_views.admin_security, name='admin_security'),
]
