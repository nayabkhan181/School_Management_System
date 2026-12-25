from datetime import date, time, timedelta
from django.core.management.base import BaseCommand
from apps.academics.models import AcademicClass, Course, LessonPlan, Section, Subject, Timetable
from apps.accounts.models import User
from apps.attendance.models import Attendance
from apps.core.models import Announcement, Facility, SchoolSettings
from apps.examinations.models import Examination, ExamPaper, ExamQuestion, Marks
from apps.fees.models import Fee, FeeStructure
from apps.students.models import Enrollment, StudentProfile
from apps.teachers.models import Assignment, Homework, TeacherProfile


class Command(BaseCommand):
    help = 'Seeds initial demonstration data for the School Management System.'

    def handle(self, *args, **options):
        SchoolSettings.get_solo()

        # Facilities
        facilities_data = [
            ('Modern Science Labs', 'Fully equipped Physics, Chemistry, and Biology laboratories.', 'fa-solid fa-flask'),
            ('Digital Library', 'Over 15,000 books, journals, and high-speed research terminals.', 'fa-solid fa-book-open'),
            ('Smart Classrooms', 'Interactive projectors and collaborative learning spaces.', 'fa-solid fa-chalkboard'),
            ('Sports Complex', 'Indoor basketball court, athletics track, and football field.', 'fa-solid fa-futbol'),
            ('Computer & AI Lab', 'Modern workstations for coding, robotics, and data science.', 'fa-solid fa-laptop-code'),
            ('Safe Campus & Transport', '24/7 security monitoring and GPS-tracked school buses.', 'fa-solid fa-bus'),
        ]
        for idx, (title, desc, icon) in enumerate(facilities_data):
            Facility.objects.get_or_create(title=title, defaults={'description': desc, 'icon_class': icon, 'order': idx})

        # Admin User
        admin_user, created = User.objects.get_or_create(
            username='admin',
            defaults={
                'email': 'admin@oakridgeacademy.edu',
                'first_name': 'System',
                'last_name': 'Administrator',
                'role': User.Role.ADMIN,
                'is_staff': True,
                'is_superuser': True,
                'is_account_activated': True,
            },
        )
        if created:
            admin_user.set_password('Admin@1234')
            admin_user.save()

        # Classes & Sections
        cls_10, _ = AcademicClass.objects.get_or_create(name='Grade 10', defaults={'numeric_level': 10, 'description': 'Secondary Senior'})
        cls_9, _ = AcademicClass.objects.get_or_create(name='Grade 9', defaults={'numeric_level': 9, 'description': 'Secondary Junior'})
        sec_10a, _ = Section.objects.get_or_create(academic_class=cls_10, name='Section A', defaults={'capacity': 35})
        Section.objects.get_or_create(academic_class=cls_9, name='Section A', defaults={'capacity': 35})

        Course.objects.get_or_create(code='SCI-10', defaults={'name': 'STEM & Sciences', 'academic_class': cls_10, 'description': 'Physics, Chemistry, Mathematics & Computer Science.'})
        Course.objects.get_or_create(code='HUM-09', defaults={'name': 'Humanities & Arts', 'academic_class': cls_9, 'description': 'Literature, History, Civics & Fine Arts.'})

        # Teacher
        t_user, t_created = User.objects.get_or_create(
            username='teacher1',
            defaults={
                'email': 'sarah.jenkins@oakridgeacademy.edu',
                'first_name': 'Sarah',
                'last_name': 'Jenkins',
                'role': User.Role.TEACHER,
                'is_account_activated': True,
            },
        )
        if t_created:
            t_user.set_password('Teacher@1234')
            t_user.save()
        teacher, _ = TeacherProfile.objects.get_or_create(
            user=t_user,
            defaults={
                'employee_id': 'TCH-2026-001',
                'qualification': 'M.Sc. Mathematics',
                'specialization': 'Mathematics & Physics',
                'experience_years': 8,
            },
        )
        teacher.assigned_classes.add(cls_10, cls_9)

        # Subjects
        math_sub, _ = Subject.objects.get_or_create(
            code='MATH10',
            defaults={'name': 'Mathematics', 'academic_class': cls_10, 'teacher': teacher, 'max_marks': 100},
        )
        phy_sub, _ = Subject.objects.get_or_create(
            code='PHY10',
            defaults={'name': 'Physics', 'academic_class': cls_10, 'teacher': teacher, 'max_marks': 100},
        )

        # Students
        s1_user, s1_created = User.objects.get_or_create(
            username='student1',
            defaults={
                'email': 'ali.khan@oakridgeacademy.edu',
                'first_name': 'Ali',
                'last_name': 'Khan',
                'role': User.Role.STUDENT,
                'is_account_activated': True,
            },
        )
        if s1_created:
            s1_user.set_password('Student@1234')
            s1_user.save()
        student1, _ = StudentProfile.objects.get_or_create(
            user=s1_user,
            defaults={
                'admission_number': 'ADM-2026-0001',
                'father_name': 'Tariq Khan',
                'date_of_birth': date(2010, 5, 14),
                'gender': 'M',
                'guardian_phone': '+1-555-0101',
                'address': '12 Maple Street, Metro City',
                'academic_class': cls_10,
                'section': sec_10a,
            },
        )
        Enrollment.objects.get_or_create(student=student1, academic_class=cls_10, section=sec_10a)

        s2_user, s2_created = User.objects.get_or_create(
            username='student2',
            defaults={
                'email': 'emma.stone@oakridgeacademy.edu',
                'first_name': 'Emma',
                'last_name': 'Stone',
                'role': User.Role.STUDENT,
                'is_account_activated': True,
            },
        )
        if s2_created:
            s2_user.set_password('Student@1234')
            s2_user.save()
        student2, _ = StudentProfile.objects.get_or_create(
            user=s2_user,
            defaults={
                'admission_number': 'ADM-2026-0002',
                'father_name': 'David Stone',
                'date_of_birth': date(2010, 8, 22),
                'gender': 'F',
                'guardian_phone': '+1-555-0102',
                'address': '44 Oak Avenue, Metro City',
                'academic_class': cls_10,
                'section': sec_10a,
            },
        )

        # Timetable, Attendance, Exam & Marks
        Timetable.objects.get_or_create(
            academic_class=cls_10, subject=math_sub, day_of_week='MONDAY',
            defaults={'section': sec_10a, 'teacher': teacher, 'start_time': time(8, 30), 'end_time': time(9, 30), 'room_number': 'Room 101'},
        )
        Attendance.objects.get_or_create(student=student1, date=date.today(), defaults={'academic_class': cls_10, 'status': 'PRESENT', 'marked_by': t_user})

        exam, _ = Examination.objects.get_or_create(
            name='Mid-Term Examination 2026', academic_class=cls_10,
            defaults={'start_date': date.today() - timedelta(days=7), 'end_date': date.today(), 'is_published': True},
        )
        Marks.objects.get_or_create(examination=exam, student=student1, subject=math_sub, defaults={'obtained_marks': 92, 'max_marks': 100, 'entered_by': t_user})
        Marks.objects.get_or_create(examination=exam, student=student1, subject=phy_sub, defaults={'obtained_marks': 86, 'max_marks': 100, 'entered_by': t_user})
        Marks.objects.get_or_create(examination=exam, student=student2, subject=math_sub, defaults={'obtained_marks': 78, 'max_marks': 100, 'entered_by': t_user})

        # Assignments, Homework, ExamPaper, LessonPlan
        Assignment.objects.get_or_create(
            teacher=teacher, academic_class=cls_10, subject=math_sub, title='Quadratic Equations Problem Set',
            defaults={'description': 'Solve exercises 4.1 through 4.3.', 'due_date': date.today() + timedelta(days=5)},
        )
        Homework.objects.get_or_create(
            teacher=teacher, academic_class=cls_10, subject=phy_sub, title='Newton Laws Summary',
            defaults={'description': 'Write 3 real-world examples for each law.', 'due_date': date.today() + timedelta(days=2)},
        )
        paper, p_created = ExamPaper.objects.get_or_create(
            teacher=teacher, academic_class=cls_10, subject=math_sub, exam_title='Mid-Term Mathematics Paper',
            defaults={'total_marks': 50, 'duration': '1.5 Hours'},
        )
        if p_created:
            ExamQuestion.objects.create(
                paper=paper, question_type='MCQ', question_text='What is the discriminant of ax^2 + bx + c = 0?',
                option_a='b^2 - 4ac', option_b='b^2 + 4ac', option_c='4ac - b^2', option_d='2a', correct_option='A', marks=2, order=1,
            )
            ExamQuestion.objects.create(
                paper=paper, question_type='SHORT', question_text='Solve x^2 - 5x + 6 = 0 by factoring.', marks=5, order=2,
            )

        monday = date.today() - timedelta(days=date.today().weekday())
        LessonPlan.objects.get_or_create(
            teacher=teacher, subject=math_sub, week_start_date=monday, day_of_week='MONDAY',
            defaults={
                'academic_class': cls_10,
                'topic': 'Introduction to Quadratic Equations',
                'learning_objectives': 'Understand standard form and factoring.',
                'teaching_activities': 'Board demonstration and group problem solving.',
                'homework': 'Complete 10 practice problems.',
            },
        )

        # Fees & Announcements
        FeeStructure.objects.get_or_create(academic_class=cls_10, title='Monthly Tuition', defaults={'amount': 250.00})
        Fee.objects.get_or_create(
            student=student1, title='Monthly Tuition', billing_month='December 2026',
            defaults={'amount_due': 250.00, 'amount_paid': 0, 'due_date': date.today() + timedelta(days=10)},
        )
        Announcement.objects.get_or_create(
            title='Admissions Open for 2026-2027',
            defaults={'content': 'Online student admission applications are now open for Grades 1-12.', 'audience': 'ALL', 'is_pinned': True, 'created_by': admin_user},
        )

        self.stdout.write(self.style.SUCCESS('Demo data seeded successfully!'))
        self.stdout.write('Demo Credentials -> Admin: admin/Admin@1234 | Teacher: teacher1/Teacher@1234 | Student: student1/Student@1234')
