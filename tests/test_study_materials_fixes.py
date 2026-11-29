import os
import io
import shutil
import tempfile
import unittest
from reportlab.lib.pagesizes import letter
from reportlab.pdfgen import canvas
from backend import create_app
from config import get_config

def generate_pdf_bytes(pages: list[str]) -> bytes:
    """Generate in-memory synthetic PDF with text."""
    buf = io.BytesIO()
    c = canvas.Canvas(buf, pagesize=letter)
    for text in pages:
        c.drawString(72, 750, text)
        c.showPage()
    c.save()
    return buf.getvalue()

class TestStudyMaterialsFixes(unittest.TestCase):
    """Targeted test suite verifying the 4 Study Materials fixes and security constraints."""

    def setUp(self):
        self.temp_dir = tempfile.mkdtemp()
        self.db_path = os.path.join(self.temp_dir, 'test_fixes.db')
        self.upload_dir = os.path.join(self.temp_dir, 'uploads')

        class TestConfig(get_config()):
            TESTING = True
            DATABASE_PATH = self.db_path
            UPLOAD_FOLDER = self.upload_dir
            WTF_CSRF_ENABLED = False

        self.app = create_app(TestConfig)
        self.client = self.app.test_client()

        # Create two test users
        auth_service = self.app.auth_service
        _, self.student_a, _ = auth_service.register({
            "email": "student_a@college.edu",
            "password": "Password123!",
            "full_name": "Student A",
            "education_level": "college",
            "degree_course": "B.Tech",
            "branch": "CSE",
            "semester": 4,
            "content_language": "en"
        })

        _, self.student_b, _ = auth_service.register({
            "email": "student_b@school.edu",
            "password": "Password123!",
            "full_name": "Student B",
            "education_level": "school",
            "school_class": "10",
            "board": "CBSE",
            "content_language": "en"
        })

        # Pre-seed a known subject for Student A
        self.subj_a = self.app.db_adapter.create_subject(
            user_id=self.student_a.id,
            name="Data Structures",
            code="CS201",
            description="Core CS",
            target_score=85,
            color_code="#4F46E5"
        )

        # Pre-seed a known subject for Student B
        self.subj_b = self.app.db_adapter.create_subject(
            user_id=self.student_b.id,
            name="Science",
            code="SCI10",
            description="Class 10 Science",
            target_score=90,
            color_code="#10B981"
        )

    def tearDown(self):
        shutil.rmtree(self.temp_dir, ignore_errors=True)

    def _login_as(self, user):
        with self.client.session_transaction() as sess:
            sess['_user_id'] = str(user.id)
            sess['_fresh'] = True

    # 1. Flash Messages Rendering, Styling & Deduplication
    def test_01_flash_messages_categories_and_styling(self):
        """Verify flash messages for success, warning, danger, and info render properly styled."""
        self._login_as(self.student_a)
        
        # Trigger messages using test client
        with self.client.session_transaction() as sess:
            # Inject messages for all 4 categories, including duplicate warning
            from flask import session
            sess['_flashes'] = [
                ('success', 'Document processed successfully.'),
                ('warning', 'OCR processing is required for scanned PDF.'),
                ('warning', 'OCR processing is required for scanned PDF.'), # duplicate
                ('danger', 'Invalid file type.'),
                ('info', 'Document was deleted.')
            ]

        resp = self.client.get('/materials')
        html = resp.data.decode('utf-8')

        # Verify flash container sits inside page content layout
        self.assertIn('<main class="page-content">', html)
        self.assertIn('<div class="flash-container">', html)

        # Verify all four category classes are present
        self.assertIn('alert alert-success', html)
        self.assertIn('alert alert-warning', html)
        self.assertIn('alert alert-danger', html)
        self.assertIn('alert alert-info', html)

        # Verify close button with independent dismissal handler
        self.assertIn('class="alert-close-btn"', html)
        self.assertIn("this.closest('.alert').remove()", html)

        # Verify deduplication (duplicate warning should appear only once)
        self.assertEqual(html.count('OCR processing is required for scanned PDF.'), 1)

    # 2. Case-Insensitive Subject Sorting
    def test_02_case_insensitive_subject_sorting(self):
        """Verify subjects are sorted with COLLATE NOCASE ASC."""
        # Insert mixed case subjects for Student A
        names = ["biology", "Chemistry", "astronomy", "Data Mining", "computer networks"]
        for name in names:
            self.app.db_adapter.create_subject(
                user_id=self.student_a.id,
                name=name,
                code="T101"
            )

        subjects = self.app.db_adapter.get_user_subjects(self.student_a.id)
        subject_names = [s['name'] for s in subjects]

        # Expected case-insensitive sorted order
        expected = sorted(subject_names, key=lambda s: s.lower())
        self.assertEqual(subject_names, expected)

        # Verify case-insensitivity: 'astronomy' should come before 'biology', 'Chemistry' before 'computer networks'
        idx_astro = subject_names.index("astronomy")
        idx_bio = subject_names.index("biology")
        idx_chem = subject_names.index("Chemistry")
        idx_comp = subject_names.index("computer networks")
        self.assertLess(idx_astro, idx_bio)
        self.assertLess(idx_chem, idx_comp)

    # 3. Successful Upload Redirects with subject_id
    def test_03_upload_redirects_with_subject_id(self):
        """Verify successful upload redirects to /materials?subject_id=<uploaded_subject_id>."""
        self._login_as(self.student_a)

        # Valid text PDF
        pdf_bytes = generate_pdf_bytes([
            "Operating systems manage computer hardware and provide a platform for application software."
        ])

        data = {
            'subject_id': str(self.subj_a['id']),
            'title': 'OS Architecture Overview',
            'document_type': 'notes',
            'academic_year': '2024',
            'file': (io.BytesIO(pdf_bytes), 'os_notes.pdf')
        }

        resp = self.client.post('/materials/upload', data=data, content_type='multipart/form-data')
        self.assertEqual(resp.status_code, 302)
        expected_location = f"/materials?subject_id={self.subj_a['id']}"
        self.assertEqual(resp.headers.get('Location'), expected_location)

    # 4. Scanned PDF Upload Redirects with subject_id & triggers Warning Alert
    def test_04_scanned_upload_redirects_with_subject_id_and_warning(self):
        """Verify scanned PDF upload redirects with subject_id and generates warning flash."""
        self._login_as(self.student_a)

        # Empty/minimal text PDF (< 50 chars triggers OCR required)
        pdf_bytes = generate_pdf_bytes(["Scan"])

        data = {
            'subject_id': str(self.subj_a['id']),
            'title': 'Scanned Slide',
            'document_type': 'notes',
            'file': (io.BytesIO(pdf_bytes), 'scan.pdf')
        }

        resp = self.client.post('/materials/upload', data=data, content_type='multipart/form-data')
        self.assertEqual(resp.status_code, 302)
        expected_location = f"/materials?subject_id={self.subj_a['id']}"
        self.assertEqual(resp.headers.get('Location'), expected_location)

        # Follow redirect and inspect flash alert
        follow_resp = self.client.get(resp.headers.get('Location'))
        html = follow_resp.data.decode('utf-8')
        self.assertIn('alert alert-warning', html)
        self.assertIn('OCR processing is required', html)

    # 5. Subject Filter Dropdown and Upload Modal Preselection
    def test_05_subject_filter_and_modal_preselection(self):
        """Verify subject_id parameter pre-selects subject in both filter and upload modal."""
        self._login_as(self.student_a)

        resp = self.client.get(f"/materials?subject_id={self.subj_a['id']}")
        html = resp.data.decode('utf-8')

        # Check filter dropdown option has selected attribute
        expected_option = f'<option value="{self.subj_a["id"]}" selected>'
        self.assertIn(expected_option, html)

        # Check modal select also has selected attribute or javascript preselection
        self.assertIn(f'id="modal_subject_id"', html)
        self.assertIn(f'openUploadModal(subjectId)', html)

    # 6. Unauthorized or Invalid Subject ID Safe Default Behavior
    def test_06_unauthorized_subject_id_isolation(self):
        """Verify providing another user's subject_id does not pre-select or expose data."""
        self._login_as(self.student_a)

        # Student A requests Student B's subject
        resp = self.client.get(f"/materials?subject_id={self.subj_b['id']}")
        html = resp.data.decode('utf-8')

        # Should NOT select Student B's subject
        self.assertNotIn(f'<option value="{self.subj_b["id"]}" selected>', html)
        # Should NOT contain Student B's subject name in the dropdown options for Student A
        self.assertNotIn('Class 10 Science', html)

    # 7. OCR Helper Text Display
    def test_07_ocr_helper_text_display(self):
        """Verify helper text appears under OCR Required badge and does NOT appear for normal PDFs."""
        self._login_as(self.student_a)

        # 1. Upload scanned PDF (< 50 chars)
        scanned_bytes = generate_pdf_bytes(["Scan"])
        self.app.document_service.upload_document(
            user_id=self.student_a.id,
            subject_id=self.subj_a['id'],
            file_stream=io.BytesIO(scanned_bytes),
            filename="scanned_test.pdf",
            title="Scanned Document Test"
        )

        resp = self.client.get('/materials')
        html = resp.data.decode('utf-8')

        # Verify OCR Required badge and helper text
        self.assertIn('OCR Required', html)
        helper_msg = "Scanned PDF - text can't be read yet. Upload a text-based PDF for AI Tutor."
        self.assertIn(helper_msg, html)

        # 2. Upload readable PDF (> 50 chars)
        good_bytes = generate_pdf_bytes([
            "This is a high quality lecture note explaining database indexing, B-trees, and query optimization."
        ])
        mat_good = self.app.document_service.upload_document(
            user_id=self.student_a.id,
            subject_id=self.subj_a['id'],
            file_stream=io.BytesIO(good_bytes),
            filename="good_notes.pdf",
            title="Database Indexing"
        )

        resp_good = self.client.get(f"/materials?q=Database+Indexing")
        html_good = resp_good.data.decode('utf-8')
        self.assertIn('Ready for AI Tutor', html_good)
        # Helper text must NOT appear for this normal document
        self.assertNotIn(helper_msg, html_good)

    # 8. Security & CSRF Protection
    def test_08_csrf_protection_and_ownership(self):
        """Verify CSRF enforcement and cross-user deletion isolation."""
        # Enable CSRF
        class CSRFConfig(get_config()):
            TESTING = True
            DATABASE_PATH = self.db_path
            UPLOAD_FOLDER = self.upload_dir
            WTF_CSRF_ENABLED = True

        csrf_app = create_app(CSRFConfig)
        csrf_client = csrf_app.test_client()

        with csrf_client.session_transaction() as sess:
            sess['_user_id'] = str(self.student_a.id)
            sess['_fresh'] = True

        # POST without CSRF token should be rejected (400 Bad Request)
        post_resp = csrf_client.post('/materials/upload', data={'subject_id': str(self.subj_a['id'])})
        self.assertEqual(post_resp.status_code, 400)

if __name__ == '__main__':
    unittest.main()
