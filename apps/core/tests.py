from datetime import date
from django.test import Client, TestCase
from django.urls import reverse
from apps.academics.models import AcademicClass, LessonPlan, Subject
from apps.accounts.models import TeacherRegistrationRequest, User
from apps.examinations.models import Examination, ExamPaper, ExamQuestion, Marks
from apps.security.models import SecurityLog
from apps.students.models import AdmissionApplication, StudentProfile
from apps.teachers.models import TeacherProfile


class SchoolManagementTests(TestCase):
    def setUp(self):
        self.client = Client()
        self.cls = AcademicClass.objects.create(name='Grade 10', numeric_level=10)
        self.admin = User.objects.create_user(
            username='testadmin', password='Password@123', role=User.Role.ADMIN, is_account_activated=True
        )
        self.teacher_user = User.objects.create_user(
            username='testteacher', password='Password@123', role=User.Role.TEACHER, is_account_activated=True
        )
        self.teacher = TeacherProfile.objects.create(
            user=self.teacher_user, employee_id='T-001', qualification='M.Sc', specialization='Math'
        )
        self.subject = Subject.objects.create(name='Math', code='M10', academic_class=self.cls, teacher=self.teacher)

        self.student1_user = User.objects.create_user(
            username='student1', password='Password@123', role=User.Role.STUDENT, is_account_activated=True
        )
        self.student1 = StudentProfile.objects.create(
            user=self.student1_user,
            admission_number='S-001',
            father_name='Father 1',
            date_of_birth=date(2010, 1, 1),
            guardian_phone='111111',
            address='Addr 1',
            academic_class=self.cls,
        )
        self.student2_user = User.objects.create_user(
            username='student2', password='Password@123', role=User.Role.STUDENT, is_account_activated=True
        )
        self.student2 = StudentProfile.objects.create(
            user=self.student2_user,
            admission_number='S-002',
            father_name='Father 2',
            date_of_birth=date(2010, 2, 2),
            guardian_phone='222222',
            address='Addr 2',
            academic_class=self.cls,
        )

    def test_public_home_loads(self):
        resp = self.client.get(reverse('core:home'))
        self.assertEqual(resp.status_code, 200)
        self.assertContains(resp, 'Student Admission')

    def test_role_based_access_control(self):
        # Student cannot access admin or teacher dashboards
        self.client.login(username='student1', password='Password@123')
        self.assertEqual(self.client.get(reverse('core:admin_dashboard')).status_code, 403)
        self.assertEqual(self.client.get(reverse('teachers:dashboard')).status_code, 403)
        self.assertEqual(self.client.get(reverse('students:dashboard')).status_code, 200)

    def test_student_data_isolation_in_api_and_results(self):
        exam = Examination.objects.create(
            name='Finals', academic_class=self.cls, start_date=date.today(), end_date=date.today(), is_published=True
        )
        Marks.objects.create(examination=exam, student=self.student1, subject=self.subject, obtained_marks=90, max_marks=100)
        Marks.objects.create(examination=exam, student=self.student2, subject=self.subject, obtained_marks=45, max_marks=100)

        self.client.login(username='student1', password='Password@123')
        api_resp = self.client.get('/api/v1/marks/')
        self.assertEqual(api_resp.status_code, 200)
        results = api_resp.json()['results']
        self.assertEqual(len(results), 1)
        self.assertEqual(float(results[0]['obtained_marks']), 90.0)

    def test_admission_workflow_and_approval(self):
        resp = self.client.post(reverse('students:public_admission'), {
            'full_name': 'New Applicant',
            'father_name': 'Parent Name',
            'date_of_birth': '2011-05-05',
            'gender': 'M',
            'guardian_phone': '555-9999',
            'email': 'newapp@example.com',
            'address': '123 Lane',
            'requested_class': self.cls.id,
        })
        self.assertEqual(resp.status_code, 302)
        app = AdmissionApplication.objects.get(email='newapp@example.com')
        self.assertEqual(app.status, 'PENDING')

        self.client.login(username='testadmin', password='Password@123')
        self.client.post(reverse('core:admin_admissions'), {'app_id': app.id, 'decision': 'approve'})
        app.refresh_from_db()
        self.assertEqual(app.status, 'APPROVED')
        self.assertTrue(StudentProfile.objects.filter(user__email='newapp@example.com').exists())

    def test_public_teacher_registration_removed_and_admin_hires_teacher(self):
        # Public teacher registration route must not exist
        self.assertEqual(self.client.get('/accounts/teacher-register/').status_code, 404)
        home_resp = self.client.get(reverse('core:home'))
        self.assertNotContains(home_resp, 'Teacher Registration Request')

        # Admin hires a new teacher
        self.client.login(username='testadmin', password='Password@123')
        resp = self.client.post(reverse('core:admin_teachers'), {
            'action': 'add',
            'full_name': 'Zafar Iqbal',
            'email': 'zafar.iqbal@oakridgeacademy.edu.pk',
            'phone': '+92-300-1234567',
            'qualification': 'M.Phil Physics',
            'specialization': 'Physics',
            'experience_years': 6,
            'assigned_classes': [self.cls.id],
            'bio': 'Newly hired FBISE Physics specialist.',
        })
        self.assertEqual(resp.status_code, 302)
        new_teacher = TeacherProfile.objects.get(user__email='zafar.iqbal@oakridgeacademy.edu.pk')
        self.assertTrue(new_teacher.user.must_change_password)
        self.assertFalse(new_teacher.is_demo)

        # Newly hired teacher appears on public Teachers section
        self.assertContains(self.client.get(reverse('core:home')), 'Zafar Iqbal')
        self.assertContains(self.client.get(reverse('core:teachers_directory')), 'Zafar Iqbal')

        # Teacher forced to change temporary password on first login
        self.client.force_login(new_teacher.user)
        dash_resp = self.client.get(reverse('teachers:dashboard'))
        self.assertRedirects(dash_resp, reverse('accounts:force_password_change'))
        self.client.post(reverse('accounts:force_password_change'), {
            'new_password': 'NewSecurePassword@99',
            'confirm_password': 'NewSecurePassword@99',
        })
        new_teacher.user.refresh_from_db()
        self.assertFalse(new_teacher.user.must_change_password)
        self.assertEqual(self.client.get(reverse('teachers:dashboard')).status_code, 200)

    def test_brute_force_lockout_and_security_log(self):
        for _ in range(5):
            self.client.post(reverse('accounts:login'), {'username': 'student1', 'password': 'WrongPassword'})
        self.student1_user.refresh_from_db()
        self.assertTrue(self.student1_user.is_locked())
        self.assertTrue(SecurityLog.objects.filter(event_type='ACCOUNT_LOCKED', user=self.student1_user).exists())

    def test_exam_paper_pdf_and_lesson_plan(self):
        self.client.login(username='testteacher', password='Password@123')
        paper = ExamPaper.objects.create(
            teacher=self.teacher, academic_class=self.cls, subject=self.subject, exam_title='Unit Test', total_marks=20
        )
        ExamQuestion.objects.create(paper=paper, question_type='SHORT', question_text='Define algebra.', marks=5)
        pdf_resp = self.client.get(reverse('teachers:paper_pdf', args=[paper.id]))
        self.assertEqual(pdf_resp.status_code, 200)
        self.assertEqual(pdf_resp['Content-Type'], 'application/pdf')

        lp_resp = self.client.post(reverse('teachers:lesson_plans'), {
            'week_start_date': date.today().isoformat(),
            'day_of_week': 'MONDAY',
            'subject': self.subject.id,
            'topic': 'Linear Equations',
            'learning_objectives': 'Solve 1-variable equations',
            'teaching_activities': 'Lecture & worksheet',
        })
        self.assertEqual(lp_resp.status_code, 302)
        self.assertTrue(LessonPlan.objects.filter(teacher=self.teacher, topic='Linear Equations').exists())

    def test_admin_requests_and_login_management_views(self):
        self.client.login(username='testadmin', password='Password@123')
        self.assertEqual(self.client.get(reverse('core:admin_requests')).status_code, 200)
        self.assertEqual(self.client.get(reverse('core:admin_requests') + '?tab=teachers').status_code, 200)
        self.assertEqual(self.client.get(reverse('core:admin_teacher_logins')).status_code, 200)
        self.assertEqual(self.client.get(reverse('core:admin_student_logins')).status_code, 200)
        self.assertEqual(self.client.get(reverse('core:admin_teacher_detail', args=[self.teacher.id])).status_code, 200)
        self.assertEqual(self.client.get(reverse('core:admin_student_detail', args=[self.student1.id])).status_code, 200)

        # Verify student cannot access login management or requests
        self.client.login(username='student1', password='Password@123')
        self.assertEqual(self.client.get(reverse('core:admin_teacher_logins')).status_code, 403)
        self.assertEqual(self.client.get(reverse('core:admin_requests')).status_code, 403)

    def test_fbise_seed_teachers_directory_and_student_portal(self):
        from django.core.management import call_command
        call_command('seed_fbise_data')
        self.assertEqual(AcademicClass.objects.count(), 12)
        self.assertGreaterEqual(TeacherProfile.objects.filter(is_demo=True).count(), 20)

        # Public teachers directory & FBISE resources
        dir_resp = self.client.get(reverse('core:teachers_directory'))
        self.assertEqual(dir_resp.status_code, 200)
        self.assertContains(dir_resp, 'Demo Teacher')
        self.assertEqual(self.client.get(reverse('core:fbise_resources')).status_code, 200)

        # Student FBISE portal & registration
        self.client.login(username='student1', password='Password@123')
        self.assertEqual(self.client.get(reverse('students:fbise_portal')).status_code, 200)

        # Admin resources page
        self.client.login(username='testadmin', password='Password@123')
        self.assertEqual(self.client.get(reverse('core:admin_resources')).status_code, 200)

    def test_unified_email_login_redirects_all_roles(self):
        self.admin.email = 'admin@oakridge.test'
        self.admin.save()
        self.teacher_user.email = 'teacher@oakridge.test'
        self.teacher_user.save()
        self.student1_user.email = 'student@oakridge.test'
        self.student1_user.save()

        # 1. Admin login via unified form -> Admin Dashboard
        resp = self.client.post(reverse('accounts:login'), {'email': 'admin@oakridge.test', 'password': 'Password@123'}, follow=True)
        self.assertRedirects(resp, reverse('core:admin_dashboard'))
        self.client.logout()

        # 2. Teacher login via unified form -> Teacher Dashboard
        resp = self.client.post(reverse('accounts:login'), {'email': 'teacher@oakridge.test', 'password': 'Password@123'}, follow=True)
        self.assertRedirects(resp, reverse('teachers:dashboard'))
        self.assertEqual(self.client.get(reverse('core:admin_dashboard')).status_code, 403)
        self.assertEqual(self.client.get(reverse('students:dashboard')).status_code, 403)
        self.client.logout()

        # 3. Student login via unified form -> Student Dashboard
        resp = self.client.post(reverse('accounts:login'), {'email': 'student@oakridge.test', 'password': 'Password@123'}, follow=True)
        self.assertRedirects(resp, reverse('students:dashboard'))
        self.assertEqual(self.client.get(reverse('core:admin_dashboard')).status_code, 403)
        self.assertEqual(self.client.get(reverse('teachers:dashboard')).status_code, 403)

    def test_login_page_has_no_prefilled_or_eventflow_credentials_and_configure_admin(self):
        from django.core.management import call_command
        login_page = self.client.get(reverse('accounts:login'))
        self.assertEqual(login_page.status_code, 200)
        self.assertNotContains(login_page, 'eventflow')
        self.assertContains(login_page, 'autocomplete="off"')
        self.assertContains(login_page, 'value=""')

        # Run configure_admin using env vars and verify existing teacher/student remain active
        call_command('configure_admin')
        self.admin.refresh_from_db()
        self.assertFalse(self.admin.is_active)  # unauthorized admin deactivated
        self.teacher_user.refresh_from_db()
        self.assertTrue(self.teacher_user.is_active)
        self.student1_user.refresh_from_db()
        self.assertTrue(self.student1_user.is_active)

    def test_grades_1_to_12_teacher_assignments_and_class_detail_pages(self):
        from django.core.management import call_command
        call_command('seed_fbise_data')
        self.assertEqual(TeacherProfile.objects.filter(is_demo=True).count(), 20)

        # Verify all 12 grades (Grade 1 .. Grade 12) have assigned teachers
        for lvl in range(1, 13):
            cls = AcademicClass.objects.get(name=f'Grade {lvl}')
            self.assertGreater(cls.teachers.count(), 0, f'{cls.name} has no assigned teachers')

        # Individually test Grade 1, Grade 2, and Grade 3 class detail pages & directory filter
        for grade_name in ('Grade 1', 'Grade 2', 'Grade 3'):
            cls = AcademicClass.objects.get(name=grade_name)
            detail_resp = self.client.get(reverse('core:class_detail', args=[cls.id]))
            self.assertEqual(detail_resp.status_code, 200)
            self.assertNotContains(detail_resp, f'No teachers are currently assigned to {grade_name}')
            for teacher in cls.teachers.all():
                self.assertContains(detail_resp, teacher.user.get_full_name())
                self.assertContains(detail_resp, teacher.specialization)

            dir_resp = self.client.get(reverse('core:teachers_directory') + f'?class_id={cls.id}')
            self.assertEqual(dir_resp.status_code, 200)
            self.assertContains(dir_resp, cls.teachers.first().user.get_full_name())

        # Admin can update/change assigned teachers for Grade 1
        grade1 = AcademicClass.objects.get(name='Grade 1')
        self.client.login(username='testadmin', password='Password@123')
        self.client.post(reverse('core:admin_academics'), {
            'kind': 'assign_class_teachers',
            'academic_class': grade1.id,
            'teachers': [self.teacher.id],
        })
        self.assertEqual(list(grade1.teachers.values_list('id', flat=True)), [self.teacher.id])

    def test_chatbot_endpoint_and_live_school_context(self):
        import json
        from unittest.mock import MagicMock, patch
        from apps.core.chatbot import build_school_system_prompt

        prompt = build_school_system_prompt()
        self.assertIn('Oakridge International Academy', prompt)
        self.assertIn('Grade 10', prompt)

        # Empty message returns 400
        bad_resp = self.client.post(
            reverse('core:chatbot_api'),
            data=json.dumps({'message': ''}),
            content_type='application/json',
        )
        self.assertEqual(bad_resp.status_code, 400)

        # Valid message calls Groq SDK on backend and returns reply
        mock_completion = MagicMock()
        mock_completion.choices = [MagicMock(message=MagicMock(content='Admissions are open for Grades 1-12 at Oakridge!'))]
        with patch('groq.Groq') as mock_groq_cls:
            mock_groq_cls.return_value.chat.completions.create.return_value = mock_completion
            with self.settings(GROQ_API_KEY='test-key-value'):
                resp = self.client.post(
                    reverse('core:chatbot_api'),
                    data=json.dumps({'message': 'How do I apply for admission?', 'history': []}),
                    content_type='application/json',
                )
        self.assertEqual(resp.status_code, 200)
        self.assertIn('Admissions are open', resp.json()['reply'])
