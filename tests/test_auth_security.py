import unittest
import os
import tempfile
import shutil
import re
from backend import create_app
from config.default import BaseConfig
from backend.utils.security import hash_password, verify_password

class TestAuthConfig(BaseConfig):
    TESTING = True
    DEBUG = False
    WTF_CSRF_ENABLED = True
    SECRET_KEY = 'test-secret-key-for-auth-security-suite'

class TestAuthSecurity(unittest.TestCase):
    """Test suite covering authentication, PBKDF2 password security, CSRF protection, and dual school/college profiles."""

    def setUp(self):
        self.temp_dir = tempfile.mkdtemp()
        TestAuthConfig.DATABASE_PATH = os.path.join(self.temp_dir, 'test_auth.db')
        TestAuthConfig.UPLOAD_FOLDER = os.path.join(self.temp_dir, 'uploads')
        
        self.app = create_app(TestAuthConfig)
        self.client = self.app.test_client()
        self.app_context = self.app.app_context()
        self.app_context.push()

    def tearDown(self):
        self.app_context.pop()
        shutil.rmtree(self.temp_dir, ignore_errors=True)

    def _extract_csrf_token(self, html_content: str) -> str:
        """Helper to extract CSRF token from rendered form."""
        match = re.search(r'name="csrf_token"\s+value="([a-f0-9]+)"', html_content)
        if match:
            return match.group(1)
        return ""

    def test_pbkdf2_password_hashing(self):
        """Verify PBKDF2 hashing security and salt randomization."""
        password = "SecureExamPassword123!"
        hashed = hash_password(password)
        
        self.assertTrue(hashed.startswith("pbkdf2:sha256:260000$"))
        self.assertTrue(verify_password(password, hashed))
        self.assertFalse(verify_password("WrongPassword!", hashed))

        hashed_again = hash_password(password)
        self.assertNotEqual(hashed, hashed_again)

    def test_registration_college_student(self):
        """Verify registration for College / University student."""
        service = self.app.auth_service
        form_data = {
            "email": "college_student@exam.edu",
            "password": "ValidPassword123",
            "full_name": "Rohan Verma",
            "education_level": "college",
            "degree_course": "B.Tech",
            "branch": "Computer Science",
            "semester": 4,
            "college": "Delhi Technological University",
            "learning_level": "advanced",
            "notes_style": "concept_oriented",
            "content_language": "hinglish"
        }
        success, user, msg = service.register(form_data)
        self.assertTrue(success)
        self.assertIsNotNone(user)
        self.assertEqual(user.email, "college_student@exam.edu")
        self.assertEqual(user.education_level, "college")
        self.assertEqual(user.degree_course, "B.Tech")
        self.assertEqual(user.branch, "Computer Science")
        self.assertEqual(user.semester, 4)
        self.assertEqual(user.content_language, "hinglish")
        self.assertIn("B.Tech (Computer Science)", user.academic_summary)

    def test_registration_school_student_class_9_no_stream(self):
        """Verify registration for School student Class 9 (stream must be omitted)."""
        service = self.app.auth_service
        form_data = {
            "email": "school9@exam.edu",
            "password": "ValidPassword123",
            "full_name": "Ananya Gupta",
            "education_level": "school",
            "school_class": "9",
            "board": "CBSE",
            "stream": "Science", # Should be ignored for Class 9
            "college": "Delhi Public School",
            "content_language": "hi"
        }
        success, user, msg = service.register(form_data)
        self.assertTrue(success)
        self.assertIsNotNone(user)
        self.assertEqual(user.education_level, "school")
        self.assertEqual(user.school_class, "9")
        self.assertEqual(user.board, "CBSE")
        self.assertEqual(user.stream, "") # Stream cleared for Class 9
        self.assertEqual(user.content_language, "hi")
        self.assertIn("Class 9", user.academic_summary)
        self.assertNotIn("Science", user.academic_summary)

    def test_registration_school_student_class_12_with_stream(self):
        """Verify registration for School student Class 12 with Science stream."""
        service = self.app.auth_service
        form_data = {
            "email": "school12@exam.edu",
            "password": "ValidPassword123",
            "full_name": "Ishaan Sharma",
            "education_level": "school",
            "school_class": "12",
            "board": "CBSE",
            "stream": "Science",
            "college": "Kendriya Vidyalaya",
            "content_language": "en"
        }
        success, user, msg = service.register(form_data)
        self.assertTrue(success)
        self.assertIsNotNone(user)
        self.assertEqual(user.education_level, "school")
        self.assertEqual(user.school_class, "12")
        self.assertEqual(user.stream, "Science")
        self.assertIn("Class 12 (Science)", user.academic_summary)

    def test_website_ui_remains_english_when_notes_language_is_hindi_or_hinglish(self):
        """Verify website interface labels remain strictly in English when content language is Hindi or Hinglish."""
        reg_res = self.client.get('/auth/register')
        token = self._extract_csrf_token(reg_res.data.decode('utf-8'))
        
        self.client.post('/auth/register', data={
            "csrf_token": token,
            "email": "hinglish_user@exam.edu",
            "password": "Password123!",
            "full_name": "Priya Nair",
            "education_level": "college",
            "degree_course": "BCA",
            "branch": "IT",
            "semester": 2,
            "content_language": "hinglish"
        }, follow_redirects=True)

        dash_res = self.client.get('/dashboard')
        self.assertEqual(dash_res.status_code, 200)
        html = dash_res.data.decode('utf-8')

        # Core UI labels MUST remain in English
        self.assertIn("Dashboard", html)
        self.assertIn("My Subjects", html)
        self.assertIn("Study Materials", html)
        self.assertIn("AI Tutor", html)
        self.assertIn("Sign Out", html)
        self.assertIn("Enrolled Subjects", html)
        self.assertIn("Website UI Language", html)
        self.assertIn("English (Fixed)", html)
        # Content language is correctly recorded as Hinglish
        self.assertIn("Hinglish", html)

    def test_notes_language_can_be_customized_per_request(self):
        """Verify local RAG adapter generates notes in requested content language without altering website interface."""
        ai_adapter = self.app.ai_adapter
        notes_hi = ai_adapter.generate_notes("Photosynthesis", [], notes_style="exam_oriented", language="hi")
        self.assertIn("Hindi (हिंदी)", notes_hi)
        self.assertIn("Website Interface:** English (Fixed)", notes_hi)

        notes_hinglish = ai_adapter.generate_notes("Newton Laws", [], notes_style="short", language="hinglish")
        self.assertIn("Hinglish", notes_hinglish)

    def test_csrf_protection_enforcement(self):
        """Verify that state-changing POST requests without valid CSRF token are aborted with 400."""
        response = self.client.post('/auth/login', data={
            "email": "test@exam.edu",
            "password": "SomePassword"
        })
        self.assertEqual(response.status_code, 400)
        self.assertIn(b"CSRF", response.data)

        # GET page to receive valid token
        get_res = self.client.get('/auth/login')
        csrf_token = self._extract_csrf_token(get_res.data.decode('utf-8'))
        self.assertTrue(len(csrf_token) > 0)

        post_res = self.client.post('/auth/login', data={
            "csrf_token": csrf_token,
            "email": "nonexistent@exam.edu",
            "password": "SomePassword"
        }, follow_redirects=True)
        self.assertEqual(post_res.status_code, 200)
        self.assertIn(b"Invalid email or password", post_res.data)

    def test_registration_page_renders_selectable_cards(self):
        """Verify registration page renders selectable cards instead of dropdown."""
        res = self.client.get('/auth/register')
        self.assertEqual(res.status_code, 200)
        html = res.data.decode('utf-8')

        # Dropdown must be gone
        self.assertNotIn('<select id="education_level"', html)
        self.assertNotIn('name="education_level" class="form-select"', html)

        # Selectable cards must be present with required subtitles & icons
        self.assertIn("College Student", html)
        self.assertIn("Undergraduate, Postgraduate or Diploma", html)
        self.assertIn("School Student", html)
        self.assertIn("Class 9, 10, 11 or 12", html)
        self.assertIn('id="cardCollege"', html)
        self.assertIn('id="cardSchool"', html)
        self.assertIn('id="education_level"', html)

        # School subjects field must exist
        self.assertIn('id="school_subjects"', html)
        self.assertIn('name="subjects"', html)

    def test_registration_school_student_with_subjects_persistence(self):
        """Verify school registration with subjects persists properly."""
        reg_res = self.client.get('/auth/register')
        token = self._extract_csrf_token(reg_res.data.decode('utf-8'))

        post_res = self.client.post('/auth/register', data={
            "csrf_token": token,
            "email": "aarav.school@exam.edu",
            "password": "Password123!",
            "full_name": "Aarav Sharma",
            "education_level": "school",
            "school_class": "10",
            "board": "CBSE",
            "college": "Delhi Public School RK Puram",
            "subjects": "Mathematics, Science, English, Social Science",
            "content_language": "hinglish"
        }, follow_redirects=True)

        self.assertEqual(post_res.status_code, 200)
        db_user = self.app.db_adapter.get_user_by_email("aarav.school@exam.edu")
        self.assertIsNotNone(db_user)
        self.assertEqual(db_user['education_level'], "school")
        self.assertEqual(db_user['school_class'], "10")
        self.assertEqual(db_user['board'], "CBSE")
        self.assertEqual(db_user['stream'], "")  # Stream cleared for Class 10
        self.assertEqual(db_user['college'], "Delhi Public School RK Puram")
        self.assertEqual(db_user['branch'], "Mathematics, Science, English, Social Science")
        self.assertEqual(db_user['degree_course'], "")  # College field omitted
        self.assertEqual(db_user['content_language'], "hinglish")

    def test_registration_switching_and_stale_value_isolation(self):
        """Verify that stale inputs from switched education tier are ignored and isolated."""
        reg_res = self.client.get('/auth/register')
        token = self._extract_csrf_token(reg_res.data.decode('utf-8'))

        # User filled school fields then switched to College
        self.client.post('/auth/register', data={
            "csrf_token": token,
            "email": "switched_to_college@exam.edu",
            "password": "Password123!",
            "full_name": "Rohan Mehra",
            "education_level": "college",
            "degree_course": "B.Tech",
            "semester": 4,
            "branch": "Computer Science",
            "college": "IIT Bombay",
            # Stale school fields that may have been in DOM before disabling
            "school_class": "12",
            "stream": "Science",
            "board": "CBSE",
            "content_language": "en"
        }, follow_redirects=True)

        user_college = self.app.db_adapter.get_user_by_email("switched_to_college@exam.edu")
        self.assertIsNotNone(user_college)
        self.assertEqual(user_college['education_level'], "college")
        self.assertEqual(user_college['degree_course'], "B.Tech")
        self.assertEqual(user_college['branch'], "Computer Science")
        self.assertEqual(user_college['school_class'], "")
        self.assertEqual(user_college['stream'], "")
        self.assertEqual(user_college['board'], "")

        # Log out the first user before registering another user (POST with CSRF)
        dash_res = self.client.get('/dashboard')
        logout_token = self._extract_csrf_token(dash_res.data.decode('utf-8'))
        self.client.post('/auth/logout', data={"csrf_token": logout_token}, follow_redirects=True)

        # Now test school student Class 9 with stale stream value
        reg_res2 = self.client.get('/auth/register')
        token2 = self._extract_csrf_token(reg_res2.data.decode('utf-8'))

        self.client.post('/auth/register', data={
            "csrf_token": token2,
            "email": "class9_stale@exam.edu",
            "password": "Password123!",
            "full_name": "Kavya Patel",
            "education_level": "school",
            "school_class": "9",
            "board": "ICSE",
            "stream": "Commerce", # Stale stream should be stripped for Class 9
            "college": "Cathedral School",
            "subjects": "English, Hindi, Mathematics, Science",
            "degree_course": "BCA", # Stale college field
            "content_language": "en"
        }, follow_redirects=True)

        user_school = self.app.db_adapter.get_user_by_email("class9_stale@exam.edu")
        self.assertIsNotNone(user_school)
        self.assertEqual(user_school['education_level'], "school")
        self.assertEqual(user_school['school_class'], "9")
        self.assertEqual(user_school['stream'], "") # Must be empty for Class 9
        self.assertEqual(user_school['degree_course'], "") # Must be empty for School
        self.assertEqual(user_school['branch'], "English, Hindi, Mathematics, Science")

    def test_logout_post_only(self):
        """Verify GET /auth/logout is rejected with 405 Method Not Allowed."""
        get_res = self.client.get('/auth/logout')
        self.assertEqual(get_res.status_code, 405)

    def test_login_rate_limiting_and_lockout(self):
        """Verify 5 failed login attempts trigger 429 lockout."""
        # Clean any existing attempts for test isolation
        from backend.routes.auth_routes import _login_failed_attempts
        _login_failed_attempts.clear()

        # Generate 4 initial failed attempts (all should return 200 invalid credentials)
        login_page = self.client.get('/auth/login')
        token = self._extract_csrf_token(login_page.data.decode('utf-8'))

        for attempt in range(4):
            res = self.client.post('/auth/login', data={
                'csrf_token': token,
                'email': 'ratelimit_test@example.com',
                'password': f'wrong_pass_{attempt}'
            })
            self.assertEqual(res.status_code, 200)

        # 5th failed attempt triggers the 429 lockout immediately
        fifth_res = self.client.post('/auth/login', data={
            'csrf_token': token,
            'email': 'ratelimit_test@example.com',
            'password': 'wrong_pass_5'
        })
        self.assertEqual(fifth_res.status_code, 429)

        # 6th attempt while locked out remains blocked with 429 Too Many Requests
        lockout_res = self.client.post('/auth/login', data={
            'csrf_token': token,
            'email': 'ratelimit_test@example.com',
            'password': 'any_password'
        })
        self.assertEqual(lockout_res.status_code, 429)
        self.assertIn(b"Too many failed login attempts", lockout_res.data)

        # Cleanup
        _login_failed_attempts.clear()

    def test_production_secret_key_validation(self):
        """Verify that ProductionConfig enforces strong SECRET_KEY when instantiated."""
        from config import validate_production_secret_key
        
        # Insecure default keys should raise ValueError
        with self.assertRaises(ValueError):
            validate_production_secret_key("insecure-dev-key-change-in-production")
        with self.assertRaises(ValueError):
            validate_production_secret_key("default_secret_key")
        with self.assertRaises(ValueError):
            validate_production_secret_key("short")

        # Strong 32+ char key should pass validation
        self.assertTrue(validate_production_secret_key("a_very_strong_random_production_secret_key_1234567890"))

if __name__ == '__main__':
    unittest.main()
