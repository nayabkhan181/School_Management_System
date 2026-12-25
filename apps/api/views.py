from rest_framework import permissions, viewsets
from apps.academics.models import AcademicClass, Course, Subject
from apps.attendance.models import Attendance
from apps.core.models import Announcement
from apps.examinations.models import Marks
from apps.fees.models import Fee
from apps.students.models import StudentProfile
from .serializers import (
    AcademicClassSerializer,
    AnnouncementSerializer,
    AttendanceSerializer,
    CourseSerializer,
    FeeSerializer,
    MarksSerializer,
    StudentProfileSerializer,
    SubjectSerializer,
)


class IsAdminOrReadOnly(permissions.BasePermission):
    def has_permission(self, request, view):
        if not request.user or not request.user.is_authenticated:
            return False
        if request.method in permissions.SAFE_METHODS:
            return True
        return getattr(request.user, 'is_admin_role', False)


class AcademicClassViewSet(viewsets.ModelViewSet):
    queryset = AcademicClass.objects.all()
    serializer_class = AcademicClassSerializer
    permission_classes = [IsAdminOrReadOnly]


class CourseViewSet(viewsets.ModelViewSet):
    queryset = Course.objects.all()
    serializer_class = CourseSerializer
    permission_classes = [IsAdminOrReadOnly]


class SubjectViewSet(viewsets.ModelViewSet):
    queryset = Subject.objects.all()
    serializer_class = SubjectSerializer
    permission_classes = [IsAdminOrReadOnly]


class AnnouncementViewSet(viewsets.ReadOnlyModelViewSet):
    queryset = Announcement.objects.all()
    serializer_class = AnnouncementSerializer


class StudentProfileViewSet(viewsets.ReadOnlyModelViewSet):
    serializer_class = StudentProfileSerializer

    def get_queryset(self):
        user = self.request.user
        if user.is_admin_role or user.is_teacher_role:
            return StudentProfile.objects.select_related('user').all()
        if user.is_student_role:
            return StudentProfile.objects.filter(user=user)
        return StudentProfile.objects.none()


class MarksViewSet(viewsets.ReadOnlyModelViewSet):
    serializer_class = MarksSerializer

    def get_queryset(self):
        user = self.request.user
        if user.is_admin_role or user.is_teacher_role:
            return Marks.objects.select_related('examination', 'subject').all()
        if user.is_student_role:
            return Marks.objects.filter(student__user=user, examination__is_published=True).select_related('examination', 'subject')
        return Marks.objects.none()


class AttendanceViewSet(viewsets.ReadOnlyModelViewSet):
    serializer_class = AttendanceSerializer

    def get_queryset(self):
        user = self.request.user
        if user.is_admin_role or user.is_teacher_role:
            return Attendance.objects.all()
        if user.is_student_role:
            return Attendance.objects.filter(student__user=user)
        return Attendance.objects.none()


class FeeViewSet(viewsets.ReadOnlyModelViewSet):
    serializer_class = FeeSerializer

    def get_queryset(self):
        user = self.request.user
        if user.is_admin_role:
            return Fee.objects.all()
        if user.is_student_role:
            return Fee.objects.filter(student__user=user)
        return Fee.objects.none()
