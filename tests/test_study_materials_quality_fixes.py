import os
import io
import shutil
import tempfile
import unittest
from reportlab.lib.pagesizes import letter
from reportlab.pdfgen import canvas
from backend import create_app
from config import get_config
from backend.services.document_service import DuplicateDocumentError

def generate_pdf_bytes(pages: list[str]) -> bytes:
    """Generate in-memory synthetic PDF with text."""
    buf = io.BytesIO()
    c = canvas.Canvas(buf, pagesize=letter)
    for text in pages:
        c.drawString(72, 750, text)
        c.showPage()
    c.save()
    return buf.getvalue()

class TestStudyMaterialsQualityFixes(unittest.TestCase):
    """Test suite covering Subject Filter Auto-submit, Duplicate SHA-256 Detection, Academic Labels, and Page Headings."""

    def setUp(self):
        self.temp_dir = tempfile.mkdtemp()
        self.db_path = os.path.join(self.temp_dir, 'test_quality_fixes.db')
        self.upload_dir = os.path.join(self.temp_dir, 'uploads')

        class TestConfig(get_config()):
            TESTING = True
            DATABASE_PATH = self.db_path
            UPLOAD_FOLDER = self.upload_dir
            WTF_CSRF_ENABLED = False

        self.app = create_app(TestConfig)
        self.client = self.app.test_client()

        auth_service = self.app.auth_service
        # Register Student 1 (College)
        _, self.student1, _ = auth_service.register({
            "email": "student1@exam.edu",
            "password": "Password123!",
            "full_name": "Student One",
            "education_level": "college",
            "degree_course": "",
            "branch": ""
        })

        # Register Student 2 (School)
        _, self.student2, _ = auth_service.register({
            "email": "student2@exam.edu",
            "password": "Password123!",
            "full_name": "Student Two",
            "education_level": "school",
            "school_class": "10",
            "board": "CBSE"
        })

        # Pre-seed the 4 required subjects for Student 1:
        # 1. Engineering Fundamentals
        # 2. Mathematics
        # 3. big data (lowercase name preserved)
        # 4. Computer Networks
        self.subj_eng = self.app.db_adapter.create_subject(
            user_id=self.student1.id,
            name="Engineering Fundamentals",
            code="ENG-101"
        )
        self.subj_math = self.app.db_adapter.create_subject(
            user_id=self.student1.id,
            name="Mathematics",
            code="MATH-102"
        )
        self.subj_bigdata = self.app.db_adapter.create_subject(
            user_id=self.student1.id,
            name="big data",
            code=""  # No code
        )
        self.subj_net = self.app.db_adapter.create_subject(
            user_id=self.student1.id,
            name="Computer Networks",
            code="CS301"
        )

        # Pre-seed Student 2's subject for multi-tenant isolation testing
        self.subj_other = self.app.db_adapter.create_subject(
            user_id=self.student2.id,
            name="Confidential Subject",
            code="CONF-99"
        )

        # Upload a document to Engineering Fundamentals
        eng_pdf = generate_pdf_bytes(["Engineering Fundamentals chapter 1 introductory concepts for systems."])
        self.doc_eng = self.app.document_service.upload_document(
            user_id=self.student1.id,
            subject_id=self.subj_eng['id'],
            file_stream=io.BytesIO(eng_pdf),
            filename="eng_fund.pdf",
            title="Engineering Fundamentals Notes"
        )

        # Upload a document to Mathematics
        math_pdf = generate_pdf_bytes(["Calculus and linear algebra vectors and matrix transformations."])
        self.doc_math = self.app.document_service.upload_document(
            user_id=self.student1.id,
            subject_id=self.subj_math['id'],
            file_stream=io.BytesIO(math_pdf),
            filename="math_calc.pdf",
            title="Mathematics Calculus Guide"
        )

        # Upload a document to big data
        bigdata_pdf = generate_pdf_bytes(["MapReduce and distributed storage partitions in Hadoop clusters."])
        self.doc_bigdata = self.app.document_service.upload_document(
            user_id=self.student1.id,
            subject_id=self.subj_bigdata['id'],
            file_stream=io.BytesIO(bigdata_pdf),
            filename="big_data.pdf",
            title="big data Architecture"
        )

        # Upload a document for Student 2
        s2_pdf = generate_pdf_bytes(["Student 2 confidential document content."])
        self.doc_s2 = self.app.document_service.upload_document(
            user_id=self.student2.id,
            subject_id=self.subj_other['id'],
            file_stream=io.BytesIO(s2_pdf),
            filename="s2_doc.pdf",
            title="Student 2 Doc"
        )

    def tearDown(self):
        shutil.rmtree(self.temp_dir, ignore_errors=True)

    def _login(self, user):
        with self.client.session_transaction() as sess:
            sess['_user_id'] = str(user.id)
            sess['_fresh'] = True

    # -------------------------------------------------------------------------
    # 1. Subject Filtering & Dropdown Change Verification
    # -------------------------------------------------------------------------
    def test_01_filter_auto_submit_markup_present(self):
        """Verify onchange='this.form.submit()' is present on the subject filter dropdown."""
        self._login(self.student1)
        resp = self.client.get('/materials')
        html = resp.data.decode('utf-8')
        self.assertIn('name="subject_id"', html)
        self.assertIn('onchange="this.form.submit()"', html)

    def test_02_filter_all_subjects(self):
        """Verify selecting All Subjects displays all documents belonging to the user."""
        self._login(self.student1)
        resp = self.client.get('/materials')
        html = resp.data.decode('utf-8')
        # All 3 student1 documents should be displayed
        self.assertIn("Engineering Fundamentals Notes", html)
        self.assertIn("Mathematics Calculus Guide", html)
        self.assertIn("big data Architecture", html)
        # Student 2 document must NOT appear
        self.assertNotIn("Student 2 Doc", html)
        # Heading should be generic "Study Materials" (without subject suffix)
        self.assertIn("Study Materials", html)
        self.assertNotIn("Study Materials – Engineering Fundamentals", html)
        self.assertNotIn("Study Materials – Mathematics", html)
        self.assertNotIn("Study Materials – big data", html)

    def test_03_filter_engineering_fundamentals(self):
        """Verify selecting Engineering Fundamentals displays only its documents."""
        self._login(self.student1)
        resp = self.client.get(f"/materials?subject_id={self.subj_eng['id']}")
        html = resp.data.decode('utf-8')
        self.assertIn("Engineering Fundamentals Notes", html)
        self.assertNotIn("Mathematics Calculus Guide", html)
        self.assertNotIn("big data Architecture", html)
        # Heading displays subject name
        self.assertIn("Study Materials – Engineering Fundamentals", html)

    def test_04_filter_mathematics(self):
        """Verify selecting Mathematics displays only its documents."""
        self._login(self.student1)
        resp = self.client.get(f"/materials?subject_id={self.subj_math['id']}")
        html = resp.data.decode('utf-8')
        self.assertNotIn("Engineering Fundamentals Notes", html)
        self.assertIn("Mathematics Calculus Guide", html)
        self.assertNotIn("big data Architecture", html)
        # Heading displays subject name
        self.assertIn("Study Materials – Mathematics", html)

    def test_05_filter_big_data(self):
        """Verify selecting big data displays only its documents and preserves lowercase name."""
        self._login(self.student1)
        resp = self.client.get(f"/materials?subject_id={self.subj_bigdata['id']}")
        html = resp.data.decode('utf-8')
        self.assertNotIn("Engineering Fundamentals Notes", html)
        self.assertNotIn("Mathematics Calculus Guide", html)
        self.assertIn("big data Architecture", html)
        # Heading displays subject name
        self.assertIn("Study Materials – big data", html)

    def test_06_unauthorized_subject_id_security(self):
        """Verify tampering with subject_id (using another user's ID) does not expose data."""
        self._login(self.student1)
        # Student 1 tries to access Student 2's subject
        resp = self.client.get(f"/materials?subject_id={self.subj_other['id']}")
        html = resp.data.decode('utf-8')
        # Fallback to All Subjects for Student 1 safely
        self.assertNotIn("Student 2 Doc", html)
        self.assertNotIn("Confidential Subject", html)
        self.assertIn("Study Materials", html)
        self.assertNotIn("Study Materials – Confidential Subject", html)

    # -------------------------------------------------------------------------
    # 2. Duplicate Detection via SHA-256
    # -------------------------------------------------------------------------
    def test_07_duplicate_pdf_upload_rejected(self):
        """Verify uploading the exact same PDF to the same subject is rejected."""
        self._login(self.student1)
        sample_pdf = generate_pdf_bytes(["IBM Cloud Project Guide content with deep explanations."])

        # First upload
        data1 = {
            'subject_id': str(self.subj_net['id']),
            'title': 'Cloud Project Guide 1',
            'file': (io.BytesIO(sample_pdf), 'guide.pdf')
        }
        resp1 = self.client.post('/materials/upload', data=data1, content_type='multipart/form-data')
        self.assertEqual(resp1.status_code, 302)

        docs_before = self.app.db_adapter.get_user_study_materials(self.student1.id, subject_id=self.subj_net['id'])
        self.assertEqual(len(docs_before), 1)
        chunks_before = self.app.db_adapter.get_user_document_chunks(self.student1.id, material_id=docs_before[0]['id'])
        initial_chunk_count = len(chunks_before)
        self.assertGreater(initial_chunk_count, 0)

        # Second upload: EXACT same PDF content, different filename & title
        data2 = {
            'subject_id': str(self.subj_net['id']),
            'title': 'Cloud Project Guide Duplicate',
            'file': (io.BytesIO(sample_pdf), 'different_name.pdf')
        }
        resp2 = self.client.post('/materials/upload', data=data2, content_type='multipart/form-data')
        self.assertEqual(resp2.status_code, 302)
        self.assertIn(f"/materials?subject_id={self.subj_net['id']}", resp2.headers.get('Location'))

        # Follow redirect and verify warning flash
        follow_resp = self.client.get(resp2.headers.get('Location'))
        html = follow_resp.data.decode('utf-8')
        self.assertIn("This PDF has already been uploaded to this subject.", html)
        self.assertIn("alert alert-warning", html)

        # Verify no duplicate document record exists
        docs_after = self.app.db_adapter.get_user_study_materials(self.student1.id, subject_id=self.subj_net['id'])
        self.assertEqual(len(docs_after), 1)

        # Verify no duplicate chunks exist
        chunks_after = self.app.db_adapter.get_user_document_chunks(self.student1.id, material_id=docs_before[0]['id'])
        self.assertEqual(len(chunks_after), initial_chunk_count)

    def test_08_different_pdf_same_filename_allowed(self):
        """Verify different PDFs with the same filename are accepted."""
        self._login(self.student1)
        pdf_v1 = generate_pdf_bytes(["Version 1 of syllabus document with basic goals."])
        pdf_v2 = generate_pdf_bytes(["Version 2 of syllabus document with different extended goals."])

        # Upload v1
        self.client.post('/materials/upload', data={
            'subject_id': str(self.subj_net['id']),
            'title': 'Syllabus V1',
            'file': (io.BytesIO(pdf_v1), 'syllabus.pdf')
        }, content_type='multipart/form-data')

        # Upload v2 with exact same filename
        resp = self.client.post('/materials/upload', data={
            'subject_id': str(self.subj_net['id']),
            'title': 'Syllabus V2',
            'file': (io.BytesIO(pdf_v2), 'syllabus.pdf')
        }, content_type='multipart/form-data')
        self.assertEqual(resp.status_code, 302)

        docs = self.app.db_adapter.get_user_study_materials(self.student1.id, subject_id=self.subj_net['id'])
        self.assertEqual(len(docs), 2)

    def test_09_same_pdf_different_subject_allowed(self):
        """Verify the same PDF can be uploaded to a different subject."""
        self._login(self.student1)
        shared_pdf = generate_pdf_bytes(["Shared cross-disciplinary computational mathematics content."])

        # Upload to Engineering Fundamentals
        self.client.post('/materials/upload', data={
            'subject_id': str(self.subj_eng['id']),
            'title': 'Shared Math 1',
            'file': (io.BytesIO(shared_pdf), 'shared.pdf')
        }, content_type='multipart/form-data')

        # Upload to Mathematics (different subject)
        resp = self.client.post('/materials/upload', data={
            'subject_id': str(self.subj_math['id']),
            'title': 'Shared Math 2',
            'file': (io.BytesIO(shared_pdf), 'shared.pdf')
        }, content_type='multipart/form-data')
        self.assertEqual(resp.status_code, 302)

        docs_eng = self.app.db_adapter.get_user_study_materials(self.student1.id, subject_id=self.subj_eng['id'])
        docs_math = self.app.db_adapter.get_user_study_materials(self.student1.id, subject_id=self.subj_math['id'])
        self.assertTrue(any(d['title'] == 'Shared Math 1' for d in docs_eng))
        self.assertTrue(any(d['title'] == 'Shared Math 2' for d in docs_math))

    # -------------------------------------------------------------------------
    # 3. Academic Labels & Clean Formatting
    # -------------------------------------------------------------------------
    def test_10_no_raw_negative_codes_or_empty_brackets(self):
        """Verify -101, -102, -103 and empty brackets () are not rendered."""
        self._login(self.student1)
        resp = self.client.get('/materials')
        html = resp.data.decode('utf-8')

        # Should never render empty parentheses ()
        self.assertNotIn("big data ()", html)
        self.assertIn("big data", html)

        # Should not display raw negative codes like (-101) or (-102)
        self.assertNotIn("(-101)", html)
        self.assertNotIn("(-102)", html)
        self.assertNotIn("(-103)", html)

    def test_11_no_empty_college_program_brackets(self):
        """Verify 'College Program ()' is not rendered on subjects page."""
        self._login(self.student1)
        resp = self.client.get('/subjects')
        html = resp.data.decode('utf-8')

        self.assertNotIn("College Program ()", html)
        self.assertIn("College Program", html)

if __name__ == '__main__':
    unittest.main()
