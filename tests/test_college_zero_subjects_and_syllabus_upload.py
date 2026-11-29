import os
import io
import shutil
import tempfile
import unittest
from PIL import Image
from reportlab.lib.pagesizes import letter
from reportlab.pdfgen import canvas
from backend import create_app
from config import get_config

def generate_pdf_with_text(pages: list[str]) -> bytes:
    """Generate in-memory synthetic PDF with multi-page text."""
    buf = io.BytesIO()
    c = canvas.Canvas(buf, pagesize=letter)
    for text in pages:
        y = 750
        for line in text.split('\n'):
            c.drawString(72, y, line)
            y -= 16
            if y < 72:
                break
        c.showPage()
    c.save()
    return buf.getvalue()

class TestCollegeZeroSubjectsAndSyllabusUpload(unittest.TestCase):
    def setUp(self):
        self.temp_dir = tempfile.mkdtemp()
        self.db_path = os.path.join(self.temp_dir, 'test_app.db')
        self.upload_dir = os.path.join(self.temp_dir, 'uploads')
        self.vector_dir = os.path.join(self.temp_dir, 'vectors')
        os.makedirs(self.upload_dir, exist_ok=True)
        os.makedirs(self.vector_dir, exist_ok=True)

        class TestConfig(get_config()):
            TESTING = True
            SECRET_KEY = 'test_secret_key_12345'
            WTF_CSRF_ENABLED = False
            DATABASE_PATH = self.db_path
            UPLOAD_FOLDER = self.upload_dir
            VECTOR_STORE_PATH = self.vector_dir
            YOUTUBE_API_KEY = ''

        self.app = create_app(TestConfig)
        self.client = self.app.test_client()

    def tearDown(self):
        shutil.rmtree(self.temp_dir, ignore_errors=True)

    def _login(self, email, password="Password123!"):
        return self.client.post('/auth/login', data={'email': email, 'password': password}, follow_redirects=True)

    def test_college_student_starts_with_zero_subjects(self):
        auth = self.app.auth_service
        ok, user, msg = auth.register({
            "email": "freshman@college.edu",
            "password": "Password123!",
            "full_name": "College Freshman",
            "education_level": "college",
            "degree_course": "B.Tech",
            "branch": "Computer Science",
            "semester": 1,
            "content_language": "en"
        })
        self.assertTrue(ok)
        self.assertIsNotNone(user)

        self._login("freshman@college.edu", "Password123!")

        res_subjects = self.client.get('/subjects')
        self.assertEqual(res_subjects.status_code, 200)
        self.assertIn(b"No Subjects Added Yet", res_subjects.data)
        self.assertIn(b"Your college curriculum starts completely fresh with 0 subjects", res_subjects.data)

        subjects = self.app.subject_service.get_user_subjects(user.id)
        self.assertEqual(len(subjects), 0)

    def test_school_student_starts_with_major_subjects(self):
        auth = self.app.auth_service
        ok, user, msg = auth.register({
            "email": "schoolboy@school.edu",
            "password": "Password123!",
            "full_name": "School Student",
            "education_level": "school",
            "school_class": "10",
            "board": "CBSE",
            "stream": "General",
            "content_language": "en"
        })
        self.assertTrue(ok)
        self.assertIsNotNone(user)

        self._login("schoolboy@school.edu", "Password123!")

        res_subjects = self.client.get('/subjects')
        self.assertEqual(res_subjects.status_code, 200)
        self.assertIn(b"Mathematics", res_subjects.data)
        self.assertIn(b"Science", res_subjects.data)
        self.assertIn(b"View Syllabus", res_subjects.data)

        subjects = self.app.subject_service.get_user_subjects(user.id)
        self.assertGreater(len(subjects), 0)

    def test_add_and_delete_subject(self):
        auth = self.app.auth_service
        ok, user, _ = auth.register({
            "email": "user@test.edu",
            "password": "Password123!",
            "full_name": "User Test",
            "education_level": "college",
            "degree_course": "B.Tech",
            "branch": "CSE"
        })
        self.assertTrue(ok)

        self._login("user@test.edu", "Password123!")

        res_add = self.client.post('/subjects/add', data={
            'name': 'Operating Systems',
            'code': 'CS302',
            'target_score': 90,
            'description': 'Process, Memory, File Systems'
        }, follow_redirects=True)
        self.assertEqual(res_add.status_code, 200)
        self.assertIn(b"Operating Systems", res_add.data)

        subjects = self.app.subject_service.get_user_subjects(user.id)
        os_subj = next(s for s in subjects if s['name'] == 'Operating Systems')

        res_del = self.client.post(f'/subjects/{os_subj["id"]}/delete', follow_redirects=True)
        self.assertEqual(res_del.status_code, 200)
        self.assertNotIn(b"Operating Systems", res_del.data)

    def test_image_syllabus_upload_and_extraction(self):
        auth = self.app.auth_service
        ok, user, _ = auth.register({
            "email": "imagetest@school.edu",
            "password": "Password123!",
            "full_name": "Student Image Test",
            "education_level": "school",
            "school_class": "10",
            "board": "CBSE"
        })
        self.assertTrue(ok)

        self._login("imagetest@school.edu", "Password123!")

        subjects = self.app.subject_service.get_user_subjects(user.id)
        math_subj = next(s for s in subjects if 'Math' in s['name'])

        img_byte_arr = io.BytesIO()
        img = Image.new('RGB', (400, 400), color='white')
        img.save(img_byte_arr, format='PNG')
        img_byte_arr.seek(0)

        res_upload = self.client.post('/syllabus/upload', data={
            'subject_id': str(math_subj['id']),
            'title': 'Scanned Math Syllabus Photo',
            'file': (img_byte_arr, 'scanned_math_syllabus.png')
        }, content_type='multipart/form-data', follow_redirects=True)

        self.assertEqual(res_upload.status_code, 200)
        self.assertIn(b"processed successfully", res_upload.data)

        res_syl = self.client.get(f'/syllabus?subject_id={math_subj["id"]}')
        self.assertEqual(res_syl.status_code, 200)
        self.assertIn(b"Notes", res_syl.data)
        self.assertIn(b"Quiz", res_syl.data)
        self.assertIn(b"Unit Notes", res_syl.data)

    def test_general_semester_booklet_upload_multi_subject_population(self):
        """Test uploading a full semester syllabus booklet auto-detects all subjects and populates them."""
        auth = self.app.auth_service
        ok, user, _ = auth.register({
            "email": "semesterstudent@college.edu",
            "password": "Password123!",
            "full_name": "Semester Student",
            "education_level": "college",
            "degree_course": "B.Tech",
            "branch": "Computer Science",
            "semester": 5
        })
        self.assertTrue(ok)

        self._login("semesterstudent@college.edu", "Password123!")

        # College student starts with 0 subjects
        initial_subjs = self.app.subject_service.get_user_subjects(user.id)
        self.assertEqual(len(initial_subjs), 0)

        # Create multi-subject semester syllabus PDF
        page_1 = """Course Code: CS501
Course Title: Database Management Systems
Credits: 4

Course Objectives:
To understand database systems.

UNIT - I
Introduction to Database Systems: Database System Applications, Purpose of Database Systems, View of Data, Database Architecture.

UNIT - II
Relational Model: Relational Algebra, Selection, Projection, Joins.

Text Books:
1. Abraham Silberschatz, Database System Concepts, McGraw-Hill.
"""

        page_2 = """Course Code: CS502
Course Title: Operating Systems
Credits: 4

UNIT - I
Process Management: Dual-Mode Operation, System Calls, Process States, PCB.

UNIT - II
CPU Scheduling: FCFS Scheduling, Shortest Job First, Round Robin Scheduling.

Reference Books:
1. Silberschatz, Galvin, Operating System Concepts.
"""

        pdf_bytes = generate_pdf_with_text([page_1, page_2])

        # Post to /syllabus/upload-general with auto_enroll=true
        res = self.client.post('/syllabus/upload-general', data={
            'title': 'B.Tech Semester 5 Syllabus Booklet',
            'auto_enroll': 'true',
            'file': (io.BytesIO(pdf_bytes), 'semester_5_curriculum.pdf')
        }, content_type='multipart/form-data', follow_redirects=True)

        self.assertEqual(res.status_code, 200)
        self.assertIn(b"Database Management Systems", res.data)
        self.assertIn(b"Operating Systems", res.data)

        # Check database now has both subjects with their respective units and topics
        user_subjects = self.app.subject_service.get_user_subjects(user.id)
        self.assertEqual(len(user_subjects), 2)

        dbms_subj = next(s for s in user_subjects if "Database" in s['name'])
        os_subj = next(s for s in user_subjects if "Operating" in s['name'])

        dbms_units = self.app.syllabus_service.get_subject_syllabus(dbms_subj['id'], user.id)
        os_units = self.app.syllabus_service.get_subject_syllabus(os_subj['id'], user.id)

        self.assertGreaterEqual(len(dbms_units), 2)
        self.assertGreaterEqual(len(os_units), 2)

        # Ensure topics are cleanly extracted
        dbms_topics = [t['title'].lower() for u in dbms_units for t in u['topics']]
        self.assertTrue(any("view of data" in t for t in dbms_topics))
        self.assertTrue(any("database architecture" in t for t in dbms_topics))

        # Ensure NO textbook noise was included
        self.assertFalse(any("silberschatz" in t for t in dbms_topics))
        self.assertFalse(any("mcgraw" in t for t in dbms_topics))

        os_topics = [t['title'].lower() for u in os_units for t in u['topics']]
        self.assertTrue(any("dual-mode operation" in t or "dual mode" in t for t in os_topics))
        self.assertTrue(any("cpu scheduling" in t or "fcfs" in t for t in os_topics))
        self.assertFalse(any("galvin" in t for t in os_topics))

    def test_semester_booklet_selective_enrollment_workflow(self):
        """Test uploading semester syllabus booklet and selectively adding subjects like Big Data Engineering."""
        auth = self.app.auth_service
        ok, user, _ = auth.register({
            "email": "selective@college.edu",
            "password": "Password123!",
            "full_name": "Selective Student",
            "education_level": "college",
            "degree_course": "B.Tech",
            "branch": "Computer Science",
            "semester": 5
        })
        self.assertTrue(ok)
        self._login("selective@college.edu", "Password123!")

        # 1. College student starts with 0 subjects
        self.assertEqual(len(self.app.subject_service.get_user_subjects(user.id)), 0)

        # 2. Upload vector sem 5 booklet (simulating sem_5_syllabus.pdf)
        pdf_bytes = generate_pdf_with_text([""])  # 0 text characters
        res_upload = self.client.post('/syllabus/upload-general', data={
            'title': 'B.Tech Semester 5 Syllabus',
            'file': (io.BytesIO(pdf_bytes), 'sem_5_syllabus.pdf')
        }, content_type='multipart/form-data', follow_redirects=True)

        self.assertEqual(res_upload.status_code, 200)
        # Should display syllabus booklet with detected subjects
        self.assertIn(b"Big Data Engineering", res_upload.data)
        self.assertIn(b"Cloud Application Development", res_upload.data)
        self.assertIn(b"Computer Network", res_upload.data)
        self.assertIn(b"Computer Architecture", res_upload.data)
        self.assertIn(b"Analysis and Design of Algorithm", res_upload.data)
        self.assertIn(b"Software Testing", res_upload.data)
        self.assertIn(b"Add to My Subjects", res_upload.data)

        # Before clicking 'Add to My Subjects', active subjects count is still 0
        self.assertEqual(len(self.app.subject_service.get_user_subjects(user.id)), 0)

        # 3. User clicks 'Add to My Subjects' specifically for Big Data Engineering
        res_enroll = self.client.post('/syllabus/enroll-subject', data={
            'subject_name': 'Big Data Engineering',
            'code': 'IBD516'
        }, follow_redirects=True)

        self.assertEqual(res_enroll.status_code, 200)
        self.assertIn(b"Big Data Engineering", res_enroll.data)
        self.assertIn(b"In My Subjects", res_enroll.data)

        # Now student has 1 subject in database
        subjs = self.app.subject_service.get_user_subjects(user.id)
        self.assertEqual(len(subjs), 1)
        big_data_subj = subjs[0]
        self.assertEqual(big_data_subj['name'], 'Big Data Engineering')

        # Verify Big Data Engineering has 5 units and real topics from PDF
        units = self.app.syllabus_service.get_subject_syllabus(big_data_subj['id'], user.id)
        self.assertEqual(len(units), 5)
        all_topics = [t['title'].lower() for u in units for t in u['topics']]
        self.assertTrue(any("hadoop architecture" in t or "big data" in t for t in all_topics))
        self.assertTrue(any("hdfs" in t or "distributed storage" in t for t in all_topics))
        self.assertTrue(any("mapreduce" in t or "spark" in t for t in all_topics))
        self.assertTrue(any("nosql" in t or "mongodb" in t or "cassandra" in t for t in all_topics))
        self.assertTrue(any("machine learning" in t or "visualization" in t for t in all_topics))

        # 4. User clicks 'Enroll All Remaining Subjects'
        res_enroll_all = self.client.post('/syllabus/enroll-all', follow_redirects=True)
        self.assertEqual(res_enroll_all.status_code, 200)

        all_user_subjs = self.app.subject_service.get_user_subjects(user.id)
        self.assertEqual(len(all_user_subjs), 6)
        names = [s['name'] for s in all_user_subjs]
        self.assertIn("Big Data Engineering", names)
        self.assertIn("Cloud Application Development", names)
        self.assertIn("Computer Network", names)
        self.assertIn("Computer Architecture", names)
        self.assertIn("Analysis and Design of Algorithm", names)
        self.assertIn("Software Testing", names)

    def test_multi_booklet_history_switcher_and_copy_syllabus_buttons(self):
        """Test uploading multiple syllabus booklets, history switching, and copy syllabus buttons."""
        auth = self.app.auth_service
        ok, user, _ = auth.register({
            "email": "multibooklet@college.edu",
            "password": "Password123!",
            "full_name": "Multi Booklet Student",
            "education_level": "college",
            "degree_course": "B.Tech",
            "semester": 4
        })
        self.assertTrue(ok)
        self._login("multibooklet@college.edu", "Password123!")

        # 1. Upload Booklet 1: Semester 4
        page_sem4 = """Course Code: CS401
Course Title: Computer Organization
UNIT - I: Basic Computer Architecture
Instruction Codes, Computer Registers, Computer Instructions.
UNIT - II: CPU Organization
General Register Organization, Stack Organization, Instruction Formats.
"""
        pdf_sem4 = generate_pdf_with_text([page_sem4])
        res1 = self.client.post('/syllabus/upload-general', data={
            'title': 'B.Tech Semester 4 Curriculum',
            'file': (io.BytesIO(pdf_sem4), 'sem_4_curriculum.pdf')
        }, content_type='multipart/form-data', follow_redirects=True)
        self.assertEqual(res1.status_code, 200)
        self.assertIn(b"Computer Organization", res1.data)
        self.assertIn(b"Copy Syllabus", res1.data)
        self.assertIn(b"Copy Unit", res1.data)

        # 2. Upload Booklet 2: Semester 5
        page_sem5 = """Course Code: CS501
Course Title: Distributed Database Systems
UNIT - I: Distributed DBMS Concepts
Distributed Database Architecture, Transparency, Replication.
UNIT - II: Distributed Query Processing
Query Transformation, Optimization, Two-Phase Commit.
"""
        pdf_sem5 = generate_pdf_with_text([page_sem5])
        res2 = self.client.post('/syllabus/upload-general', data={
            'title': 'B.Tech Semester 5 Curriculum',
            'file': (io.BytesIO(pdf_sem5), 'sem_5_curriculum.pdf')
        }, content_type='multipart/form-data', follow_redirects=True)
        self.assertEqual(res2.status_code, 200)
        self.assertIn(b"Distributed Database Systems", res2.data)
        self.assertIn(b"Previous Syllabi (2)", res2.data)
        self.assertIn(b"Switch Booklet:", res2.data)

        # Verify booklets history in service
        booklets = self.app.syllabus_service.get_user_curriculum_booklets(user.id)
        self.assertEqual(len(booklets), 2)
        sem5_booklet = booklets[0]
        sem4_booklet = booklets[1]
        self.assertEqual(sem5_booklet['title'], 'B.Tech Semester 5 Curriculum')
        self.assertEqual(sem4_booklet['title'], 'B.Tech Semester 4 Curriculum')

        # 3. Switch view to previous Booklet 1 (Semester 4)
        res_switch = self.client.get(f'/syllabus?booklet_id={sem4_booklet["id"]}&booklet=1')
        self.assertEqual(res_switch.status_code, 200)
        self.assertIn(b"Computer Organization", res_switch.data)
        self.assertIn(b"Copy Syllabus", res_switch.data)
        self.assertIn(b"Copy Unit", res_switch.data)

        # 4. Delete Booklet 1 from history
        res_del = self.client.post(f'/syllabus/booklets/{sem4_booklet["id"]}/delete', follow_redirects=True)
        self.assertEqual(res_del.status_code, 200)
        self.assertIn(b"removed from your history", res_del.data)

        # Remaining booklets should be 1
        booklets_after = self.app.syllabus_service.get_user_curriculum_booklets(user.id)
        self.assertEqual(len(booklets_after), 1)
        self.assertEqual(booklets_after[0]['id'], sem5_booklet['id'])
