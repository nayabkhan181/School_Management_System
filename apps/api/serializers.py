from rest_framework import serializers
from apps.academics.models import AcademicClass, Course, Subject
from apps.attendance.models import Attendance
from apps.core.models import Announcement
from apps.examinations.models import Marks
from apps.fees.models import Fee
from apps.students.models import StudentProfile


class AcademicClassSerializer(serializers.ModelSerializer):
    class Meta:
        model = AcademicClass
        fields = ['id', 'name', 'numeric_level', 'description']


class CourseSerializer(serializers.ModelSerializer):
    class Meta:
        model = Course
        fields = ['id', 'name', 'code', 'academic_class', 'duration', 'description']


class SubjectSerializer(serializers.ModelSerializer):
    class Meta:
        model = Subject
        fields = ['id', 'name', 'code', 'academic_class', 'max_marks']


class AnnouncementSerializer(serializers.ModelSerializer):
    class Meta:
        model = Announcement
        fields = ['id', 'title', 'content', 'audience', 'created_at']


class StudentProfileSerializer(serializers.ModelSerializer):
    full_name = serializers.CharField(source='user.get_full_name', read_only=True)

    class Meta:
        model = StudentProfile
        fields = ['id', 'admission_number', 'full_name', 'academic_class', 'section', 'guardian_phone']


class MarksSerializer(serializers.ModelSerializer):
    subject_name = serializers.CharField(source='subject.name', read_only=True)
    exam_name = serializers.CharField(source='examination.name', read_only=True)

    class Meta:
        model = Marks
        fields = ['id', 'exam_name', 'subject_name', 'obtained_marks', 'max_marks', 'percentage', 'grade']


class AttendanceSerializer(serializers.ModelSerializer):
    class Meta:
        model = Attendance
        fields = ['id', 'date', 'status', 'remarks']


class FeeSerializer(serializers.ModelSerializer):
    class Meta:
        model = Fee
        fields = ['id', 'title', 'billing_month', 'amount_due', 'amount_paid', 'due_date', 'status']
