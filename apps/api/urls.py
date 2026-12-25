from django.urls import include, path
from rest_framework.routers import DefaultRouter
from . import views

router = DefaultRouter()
router.register('classes', views.AcademicClassViewSet, basename='api-classes')
router.register('courses', views.CourseViewSet, basename='api-courses')
router.register('subjects', views.SubjectViewSet, basename='api-subjects')
router.register('announcements', views.AnnouncementViewSet, basename='api-announcements')
router.register('students', views.StudentProfileViewSet, basename='api-students')
router.register('marks', views.MarksViewSet, basename='api-marks')
router.register('attendance', views.AttendanceViewSet, basename='api-attendance')
router.register('fees', views.FeeViewSet, basename='api-fees')

urlpatterns = [
    path('', include(router.urls)),
]
