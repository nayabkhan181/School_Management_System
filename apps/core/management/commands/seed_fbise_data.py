from django.core.management.base import BaseCommand
from apps.academics.models import AcademicClass, Course, Section, StudyResource, Subject
from apps.accounts.models import User
from apps.core.models import SchoolSettings
from apps.teachers.models import TeacherProfile


DEMO_TEACHERS = [
    ('demo_teacher_01', 'Tariq', 'Mahmood', 'Mathematics', 'M.Phil Mathematics (QAU)', 12, [1, 2, 3, 9, 10], 'Specialist in FBISE SSC Algebra, Geometry, and foundational Mathematics.'),
    ('demo_teacher_02', 'Kamran', 'Qureshi', 'Physics', 'M.Sc. Physics (NUST)', 10, [9, 10], 'Dedicated Physics educator focusing on conceptual mechanics, optics, and practicals.'),
    ('demo_teacher_03', 'Ayesha', 'Siddiqui', 'Chemistry', 'M.Phil Chemistry', 9, [9, 10], 'Passionate about Organic & Inorganic Chemistry with hands-on lab demonstrations.'),
    ('demo_teacher_04', 'Sana', 'Farooq', 'Biology', 'M.Sc. Biological Sciences', 8, [9, 10], 'Guides Matric students through cellular biology, genetics, and FBISE diagram mastery.'),
    ('demo_teacher_05', 'Hina', 'Raza', 'English', 'M.A. English Literature', 11, [1, 2, 3, 9, 10, 11], 'Focuses on primary literacy, academic writing, grammar, and FBISE composition skills.'),
    ('demo_teacher_06', 'Zainab', 'Naqvi', 'Urdu', 'M.A. Urdu', 14, [1, 2, 3, 8, 9, 10], 'Experienced Urdu literature and grammar mentor across Primary and Matric grades.'),
    ('demo_teacher_07', 'Bilal', 'Ahmed', 'Computer Science', 'BSCS / MS Software Engineering', 7, [3, 9, 10, 11], 'Teaches C/C++, algorithms, databases, and digital literacy for FBISE students.'),
    ('demo_teacher_08', 'Farhan', 'Malik', 'Pakistan Studies', 'M.A. History & Pakistan Studies', 9, [9, 10, 12], 'Brings constitutional history, geography, and current affairs to life.'),
    ('demo_teacher_09', 'Usman', 'Ghani', 'Islamic Studies', 'M.A. Islamiyat', 13, [1, 2, 3, 6, 7, 8, 9, 11], 'Teaches Quranic studies, Hadith, and Islamic ethics with clarity and depth.'),
    ('demo_teacher_10', 'Nadia', 'Kareem', 'General Science', 'M.Sc. Applied Sciences', 6, [1, 2, 3, 4, 5, 6, 7, 8], 'Builds strong foundational scientific inquiry across Primary and Middle grades.'),
    ('demo_teacher_11', 'Waqar', 'Younis', 'Mathematics', 'Ph.D. Mathematics', 15, [11, 12], 'HSSC Calculus, Trigonometry, Vectors, and Analytical Geometry specialist.'),
    ('demo_teacher_12', 'Salman', 'Haider', 'Physics', 'M.Phil Applied Physics', 11, [11, 12], 'Prepares Intermediate students for HSSC Electromagnetism and Modern Physics.'),
    ('demo_teacher_13', 'Mehwish', 'Chaudhry', 'Chemistry', 'Ph.D. Organic Chemistry', 12, [11, 12], 'Focuses on HSSC Chemical Equilibrium, Electrochemistry, and Hydrocarbons.'),
    ('demo_teacher_14', 'Amna', 'Javed', 'English', 'M.Phil English Linguistics', 8, [11, 12], 'Mentors HSSC Part I & II students in essays, precis writing, and literature.'),
    ('demo_teacher_15', 'Hamza', 'Zafar', 'Computer Science', 'MS Computer Science', 9, [11, 12], 'Guides ICS students in C++, Object-Oriented Programming, and SQL databases.'),
    ('demo_teacher_16', 'Dr. Rabia', 'Anwar', 'Biology', 'M.Phil Zoology', 10, [11, 12], 'Pre-Medical HSSC Biology expert covering Physiology, Biotechnology, and Evolution.'),
    ('demo_teacher_17', 'Imran', 'Hashmi', 'Urdu', 'M.Phil Urdu', 10, [11, 12], 'Specializes in HSSC Ghazals, Nazms, Tashreeh, and critical literary analysis.'),
    ('demo_teacher_18', 'Faisal', 'Nadeem', 'Economics', 'M.Sc. Economics', 9, [11, 12], 'Teaches Microeconomics, Macroeconomics, and Pakistan Economic Survey.'),
    ('demo_teacher_19', 'Shazia', 'Mirza', 'Statistics', 'M.Sc. Statistics', 8, [11, 12], 'Covers Probability, Sampling Distributions, and Statistical Inference for HSSC.'),
    ('demo_teacher_20', 'Adnan', 'Sheikh', 'Accounting', 'M.Com / ACMA', 11, [11, 12], 'Financial Accounting, Costing, and Principles of Commerce instructor for I.Com.'),
]


class Command(BaseCommand):
    help = 'Seeds FBISE Grade 1-12 classes, subjects, study resources, and 20 Demo Teachers.'

    def handle(self, *args, **options):
        school = SchoolSettings.get_solo()
        if 'FBISE' not in school.tagline:
            school.tagline = 'Affiliated with FBISE Islamabad • Grades 1 to 12 (SSC & HSSC)'
            school.about_content = (
                'Oakridge International Academy follows the Federal Board of Intermediate and Secondary Education (FBISE), '
                'Pakistan curriculum from Primary (Grades 1–5) and Middle (Grades 6–8) to Matric (SSC Part I & II) and '
                'Intermediate (HSSC Part I & II).'
            )
            school.save()

        # 1. Seed Grades 1 to 12
        class_map = {}
        for lvl in range(1, 13):
            if lvl <= 5:
                level = AcademicClass.Level.PRIMARY
                stream = f'Primary Grade {lvl}'
                desc = f'FBISE Primary Level - Grade {lvl}'
            elif lvl <= 8:
                level = AcademicClass.Level.MIDDLE
                stream = f'Middle Grade {lvl}'
                desc = f'FBISE Middle Level - Grade {lvl}'
            elif lvl == 9:
                level = AcademicClass.Level.MATRIC
                stream = 'SSC Part I (Matric)'
                desc = 'Federal Board Matriculation SSC Part I'
            elif lvl == 10:
                level = AcademicClass.Level.MATRIC
                stream = 'SSC Part II (Matric)'
                desc = 'Federal Board Matriculation SSC Part II'
            elif lvl == 11:
                level = AcademicClass.Level.INTERMEDIATE
                stream = 'HSSC Part I (Intermediate)'
                desc = 'Federal Board Intermediate HSSC Part I'
            else:
                level = AcademicClass.Level.INTERMEDIATE
                stream = 'HSSC Part II (Intermediate)'
                desc = 'Federal Board Intermediate HSSC Part II'

            cls_obj, _ = AcademicClass.objects.update_or_create(
                name=f'Grade {lvl}',
                defaults={
                    'numeric_level': lvl,
                    'academic_level': level,
                    'fbise_stream': stream,
                    'description': desc,
                },
            )
            Section.objects.get_or_create(academic_class=cls_obj, name='Section A', defaults={'capacity': 40})
            class_map[lvl] = cls_obj

        # 2. Seed FBISE Courses
        fbise_courses = [
            ('FBISE-SSC-SCI', 'Matric Science Group (SSC I & II)', class_map[10], 'Physics, Chemistry, Biology / Computer Science, Mathematics, English, Urdu, Islamiyat, Pakistan Studies.'),
            ('FBISE-HSSC-MED', 'F.Sc. Pre-Medical (HSSC I & II)', class_map[12], 'Biology, Physics, Chemistry, English, Urdu, Islamic Education, Pakistan Studies.'),
            ('FBISE-HSSC-ENG', 'F.Sc. Pre-Engineering (HSSC I & II)', class_map[12], 'Mathematics, Physics, Chemistry, English, Urdu, Islamic Education, Pakistan Studies.'),
            ('FBISE-HSSC-ICS', 'ICS Computer Science (HSSC I & II)', class_map[11], 'Computer Science, Mathematics, Physics / Statistics / Economics.'),
            ('FBISE-HSSC-COM', 'I.Com Commerce (HSSC I & II)', class_map[11], 'Accounting, Economics, Statistics, Business Mathematics, Principles of Commerce.'),
        ]
        for code, name, cls_obj, desc in fbise_courses:
            Course.objects.update_or_create(
                code=code,
                defaults={'name': name, 'academic_class': cls_obj, 'description': desc, 'duration': '2 Years (FBISE)'},
            )

        # 3. Seed 20 Demo Teachers
        teacher_by_spec = {}
        for idx, (uname, first, last, spec, qual, exp, lvls, bio) in enumerate(DEMO_TEACHERS, start=1):
            user, created = User.objects.get_or_create(
                username=uname,
                defaults={
                    'email': f'{uname}@oakridgeacademy.edu.pk',
                    'first_name': first,
                    'last_name': last,
                    'role': User.Role.TEACHER,
                    'is_account_activated': True,
                },
            )
            if created:
                user.set_password('DemoTeacher@123')
                user.save()

            teacher, _ = TeacherProfile.objects.update_or_create(
                user=user,
                defaults={
                    'employee_id': f'DEMO-TCH-{idx:02d}',
                    'qualification': qual,
                    'specialization': spec,
                    'experience_years': exp,
                    'bio': bio,
                    'is_active_teacher': True,
                    'is_demo': True,
                },
            )
            teacher.assigned_classes.set([class_map[l] for l in lvls])
            teacher_by_spec.setdefault(spec, []).append(teacher)

        # 4. Seed FBISE Subjects & Syllabus for Primary (1-3), Middle, SSC (9-10) & HSSC (11-12)
        fbise_subjects = [
            ('MATH-01', 'Mathematics', 1, 'Counting, Addition, Subtraction, Shapes, and Measurement.', 'Mathematics'),
            ('ENG-01', 'English', 1, 'Phonics, Vocabulary, Reading Comprehension, and Sentence Building.', 'English'),
            ('GS-01', 'General Science', 1, 'Living Things, Plants, Animals, Weather, and Earth.', 'General Science'),
            ('MATH-02', 'Mathematics', 2, 'Place Value, Multiplication Tables, Division, Fractions, and Time.', 'Mathematics'),
            ('URDU-02', 'Urdu', 2, 'Reading, Writing, Vocabulary, and Short Stories.', 'Urdu'),
            ('ISL-02', 'Islamic Studies', 2, 'Basic Duas, Pillars of Islam, and Moral Stories.', 'Islamic Studies'),
            ('MATH-03', 'Mathematics', 3, '4-Digit Numbers, Multiplication, Division, Fractions, and Geometry.', 'Mathematics'),
            ('ENG-03', 'English', 3, 'Grammar, Paragraph Writing, Reading Fluency, and Comprehension.', 'English'),
            ('GS-03', 'General Science', 3, 'Habitats, Matter, Energy, Force, and Solar System.', 'General Science'),
            ('MATH-09', 'Mathematics', 9, 'Matrices, Real & Complex Numbers, Logarithms, Algebraic Expressions, Linear Equations.', 'Mathematics'),
            ('PHY-09', 'Physics', 9, 'Physical Quantities, Kinematics, Dynamics, Turning Effect of Forces, Gravitation, Work & Energy.', 'Physics'),
            ('CHEM-09', 'Chemistry', 9, 'Fundamentals of Chemistry, Structure of Atoms, Periodic Table, Chemical Bonding, Solutions.', 'Chemistry'),
            ('BIO-09', 'Biology', 9, 'Introduction to Biology, Biodiversity, Cell Biology, Cell Cycle, Enzymes, Bioenergetics.', 'Biology'),
            ('CS-09', 'Computer Science', 9, 'Fundamentals of Computer, Operating Systems, Office Automation, Data Communication, Networks.', 'Computer Science'),
            ('ENG-09', 'English', 9, 'Comprehension, Grammar, Essay & Letter Writing, FBISE Text Lessons & Summaries.', 'English'),
            ('URDU-09', 'Urdu', 9, 'Asbaq, Nazm, Ghazal Tashreeh, Darkhwast, Khatoot, and Grammar.', 'Urdu'),
            ('PST-09', 'Pakistan Studies', 9, 'Ideological Basis of Pakistan, Making of Pakistan, Land & Environment, History 1947-1971.', 'Pakistan Studies'),
            ('ISL-09', 'Islamic Studies', 9, 'Surah Al-Anfal, Selected Ahadith, Pillars of Islam, Ethics & Seerat-un-Nabi.', 'Islamic Studies'),
            ('GS-08', 'General Science', 8, 'Human Organ Systems, Cell Division, Biotechnology, Pollutants, Chemical Reactions, Electricity.', 'General Science'),
            ('MATH-11', 'Mathematics', 11, 'Number Systems, Sets & Functions, Matrices, Quadratic Equations, Partial Fractions, Sequences, Trigonometry.', 'Mathematics'),
            ('PHY-11', 'Physics', 11, 'Measurements, Vectors & Equilibrium, Motion & Force, Work & Energy, Circular Motion, Waves & Optics.', 'Physics'),
            ('CHEM-11', 'Chemistry', 11, 'Stoichiometry, Atomic Structure, Theories of Covalent Bonding, Gases, Liquids, Solids, Chemical Equilibrium.', 'Chemistry'),
            ('BIO-11', 'Biology', 11, 'Biological Molecules, Enzymes, The Cell, Variety of Life, Kingdom Prokaryotae, Nutrition & Transport.', 'Biology'),
            ('CS-11', 'Computer Science', 11, 'Overview of Computer Systems, Computer Memory, CPU, Inside System Unit, C++ Programming Basics.', 'Computer Science'),
            ('ECO-11', 'Economics', 11, 'Nature & Scope of Economics, Consumer Behavior, Demand & Supply, Market Equilibrium, National Income.', 'Economics'),
            ('STAT-11', 'Statistics', 11, 'Presentation of Data, Measures of Central Tendency, Dispersion, Probability, Index Numbers.', 'Statistics'),
            ('ACC-11', 'Accounting', 11, 'Accounting Equation, Journal, Ledger, Trial Balance, Cash Book, Bank Reconciliation, Final Accounts.', 'Accounting'),
        ]
        subject_map = {}
        for code, name, lvl, syllabus, spec in fbise_subjects:
            t_list = teacher_by_spec.get(spec, [])
            assigned_teacher = t_list[-1] if lvl >= 11 and len(t_list) > 1 else (t_list[0] if t_list else None)
            sub_obj, _ = Subject.objects.update_or_create(
                code=code,
                defaults={
                    'name': name,
                    'academic_class': class_map[lvl],
                    'teacher': assigned_teacher,
                    'max_marks': 100,
                    'syllabus': syllabus,
                },
            )
            subject_map[code] = sub_obj

        # 5. Seed FBISE Study Resources (Notes, Past Papers, Model Papers, Exam Prep)
        resources_data = [
            ('FBISE SSC-I Mathematics Solved Past Papers (2019-2025)', 'PAST_PAPER', 9, 'MATH-09', '2025', 'Complete solved past papers according to FBISE SLO-based assessment pattern.'),
            ('Physics Class 9 Complete Chapter Notes (SLO Based)', 'NOTES', 9, 'PHY-09', '2026', 'Concise conceptual notes, numericals, and MCQs for FBISE SSC Part I.'),
            ('FBISE SSC-I Chemistry Model Question Paper', 'MODEL_PAPER', 9, 'CHEM-09', '2026', 'Official FBISE SLO model paper with Section A, B, and C marking scheme.'),
            ('HSSC Part I Mathematics Formula Sheet & Exam Prep', 'EXAM_PREP', 11, 'MATH-11', '2026', 'Quick revision formula handbook for Calculus, Trigonometry, and Matrices.'),
            ('FBISE HSSC-I Physics Past Papers Collection', 'PAST_PAPER', 11, 'PHY-11', '2025', 'Annual and Supplementary FBISE board papers with numerical solutions.'),
            ('ICS Part I Computer Science C++ Lab Manual & Notes', 'NOTES', 11, 'CS-11', '2026', 'Structured C++ programs and viva questions for FBISE practical exams.'),
            ('FBISE HSSC-I Biology Syllabus & Paper Pattern', 'SYLLABUS', 11, 'BIO-11', '2026', 'Updated chapter-wise weightage and SLO learning outcomes.'),
        ]
        for title, rtype, lvl, scode, year, desc in resources_data:
            StudyResource.objects.get_or_create(
                title=title,
                academic_class=class_map[lvl],
                defaults={
                    'resource_type': rtype,
                    'subject': subject_map.get(scode),
                    'year': year,
                    'description': desc,
                },
            )

        self.stdout.write(self.style.SUCCESS('FBISE Grades 1-12, Subjects, Resources, and 20 Demo Teachers seeded successfully!'))
