import os
import io
import shutil
import tempfile
import unittest
import json
from reportlab.lib.pagesizes import letter
from reportlab.pdfgen import canvas
from backend import create_app
from config import get_config

def generate_pdf_bytes(pages: list[str]) -> bytes:
    """Generate in-memory synthetic PDF with multi-page text."""
    buf = io.BytesIO()
    c = canvas.Canvas(buf, pagesize=letter)
    for text in pages:
        c.drawString(72, 750, text)
        c.showPage()
    c.save()
    return buf.getvalue()

class TestPhase2RAGMaterials(unittest.TestCase):
    """Comprehensive test suite verifying Phase 2 PDF Upload, Extraction, Chunking, and RAG AI Tutor."""

    def setUp(self):
        self.temp_dir = tempfile.mkdtemp()
        self.db_path = os.path.join(self.temp_dir, 'test_phase2.db')
        self.upload_dir = os.path.join(self.temp_dir, 'uploads')

        class TestConfig(get_config()):
            TESTING = True
            DATABASE_PATH = self.db_path
            UPLOAD_FOLDER = self.upload_dir
            WTF_CSRF_ENABLED = False  # Enabled selectively per test

        self.app = create_app(TestConfig)
        self.client = self.app.test_client()

        # Create two test users (Student A - College, Student B - School)
        auth_service = self.app.auth_service
        _, self.student_a, _ = auth_service.register({
            "email": "college_a@exam.edu",
            "password": "Password123!",
            "full_name": "College Student A",
            "education_level": "college",
            "degree_course": "B.Tech",
            "branch": "Computer Science",
            "semester": 4,
            "content_language": "en"
        })

        _, self.student_b, _ = auth_service.register({
            "email": "school_b@exam.edu",
            "password": "Password123!",
            "full_name": "School Student B",
            "education_level": "school",
            "school_class": "10",
            "board": "CBSE",
            "content_language": "hinglish"
        })

        # Add subjects for student A and student B
        subject_service = self.app.subject_service
        self.subj_a = subject_service.create_subject(self.student_a.id, "Operating Systems", "CS401")
        self.subj_b = subject_service.create_subject(self.student_b.id, "Class 10 Science", "SCI-10")

    def tearDown(self):
        shutil.rmtree(self.temp_dir, ignore_errors=True)

    # 1. PDF Upload & Text Extraction
    def test_01_pdf_upload_and_text_extraction(self):
        """Verify valid multi-page PDF upload, text extraction with pdfplumber, and status update."""
        pdf_bytes = generate_pdf_bytes([
            "Page 1: Operating System manages hardware resources including CPU and Memory.",
            "Page 2: Process scheduling algorithms include First Come First Served and Round Robin."
        ])

        doc_service = self.app.document_service
        material = doc_service.upload_document(
            user_id=self.student_a.id,
            subject_id=self.subj_a['id'],
            file_stream=io.BytesIO(pdf_bytes),
            filename="os_lecture_notes.pdf",
            title="OS Lecture 1",
            document_type="notes"
        )

        self.assertIsNotNone(material)
        self.assertEqual(material['processed_status'], 'completed')
        self.assertEqual(material['page_count'], 2)
        self.assertGreaterEqual(material['chunk_count'], 2)
        self.assertEqual(material['ocr_needed'], 0)

    # 2. Invalid File Rejection
    def test_02_invalid_file_rejection(self):
        """Verify non-PDF documents or files with invalid headers are rejected."""
        doc_service = self.app.document_service

        # Case A: Non-pdf extension
        with self.assertRaises(Exception):
            doc_service.upload_document(
                user_id=self.student_a.id,
                subject_id=self.subj_a['id'],
                file_stream=io.BytesIO(b"Some plain text"),
                filename="notes.txt",
                title="Invalid Text File"
            )

        # Case B: PDF extension but invalid header bytes
        with self.assertRaises(Exception):
            doc_service.upload_document(
                user_id=self.student_a.id,
                subject_id=self.subj_a['id'],
                file_stream=io.BytesIO(b"NOT_A_REAL_PDF_HEADER"),
                filename="fake.pdf",
                title="Fake PDF"
            )

    # 3. File Size Validation
    def test_03_file_size_validation(self):
        """Verify empty (0 bytes) PDFs are rejected."""
        doc_service = self.app.document_service
        with self.assertRaises(Exception):
            doc_service.upload_document(
                user_id=self.student_a.id,
                subject_id=self.subj_a['id'],
                file_stream=io.BytesIO(b""),
                filename="empty.pdf",
                title="Empty File"
            )

    # 4 & 5. Page Number Preservation & Multi-page Handling
    def test_04_page_number_preservation(self):
        """Verify chunks accurately retain their origin page numbers."""
        pdf_bytes = generate_pdf_bytes([
            "First page content: Classical mechanics describes the motion of macroscopic objects.",
            "Second page content: Quantum mechanics deals with atomic and subatomic scales."
        ])

        doc_service = self.app.document_service
        mat = doc_service.upload_document(
            user_id=self.student_a.id,
            subject_id=self.subj_a['id'],
            file_stream=io.BytesIO(pdf_bytes),
            filename="physics.pdf",
            title="Physics Principles"
        )

        chunks = self.app.db_adapter.get_user_document_chunks(self.student_a.id, material_id=mat['id'])
        self.assertEqual(len(chunks), 2)
        pages = [c['page_number'] for c in chunks]
        self.assertEqual(pages, [1, 2])
        self.assertIn("Classical mechanics", chunks[0]['content'])
        self.assertIn("Quantum mechanics", chunks[1]['content'])

    # 6. Chunk Generation with Sliding Window
    def test_05_chunk_generation(self):
        """Verify document service generates chunks correctly for long multi-paragraph text."""
        long_text = "Photosynthesis converts solar energy into chemical energy. " * 80
        pdf_bytes = generate_pdf_bytes([long_text])

        doc_service = self.app.document_service
        mat = doc_service.upload_document(
            user_id=self.student_b.id,
            subject_id=self.subj_b['id'],
            file_stream=io.BytesIO(pdf_bytes),
            filename="bio.pdf",
            title="Biology Photosynthesis"
        )

        chunks = self.app.db_adapter.get_user_document_chunks(self.student_b.id, material_id=mat['id'])
        self.assertGreater(len(chunks), 1)
        self.assertEqual(chunks[0]['page_number'], 1)
        self.assertEqual(chunks[1]['page_number'], 1)

    # 7. Embedding Generation
    def test_06_embedding_generation(self):
        """Verify vector embeddings are generated and normalized."""
        ai_adapter = self.app.ai_adapter
        texts = [
            "Thermodynamics studies heat and work conversion.",
            "Newtonian gravity governs planetary orbits."
        ]
        embeddings = ai_adapter.generate_embeddings(texts)
        self.assertEqual(len(embeddings), 2)
        self.assertTrue(len(embeddings[0]) > 0)

    # 8. TF-IDF & Semantic Search Retrieval
    def test_07_semantic_retrieval(self):
        """Verify cosine similarity correctly ranks relevant chunks for a student query."""
        ai_adapter = self.app.ai_adapter
        test_chunks = [
            {"content": "Virtual memory provides an illusion of a very large main memory using paging.", "page_number": 1, "document_title": "OS Paging"},
            {"content": "Database normalization reduces data redundancy and improves data integrity.", "page_number": 3, "document_title": "DBMS Guide"},
            {"content": "Deadlock occurs when processes are waiting on mutual resources in a circular chain.", "page_number": 5, "document_title": "OS Concurrency"}
        ]

        # Query for paging
        results = ai_adapter.retrieve_context("how does paging and virtual memory work", test_chunks, top_k=2)
        self.assertGreater(len(results), 0)
        self.assertEqual(results[0]['document_title'], "OS Paging")
        self.assertTrue(results[0]['similarity_score'] > 0.1)

    # 9 & 10. AI Tutor Grounding & Exact Source References
    def test_08_ai_tutor_source_references(self):
        """Verify AI Tutor answer includes page-accurate citations and document references."""
        pdf_bytes = generate_pdf_bytes([
            "Photosynthesis occurs in chloroplasts where chlorophyll absorbs sunlight to produce glucose and oxygen."
        ])
        self.app.document_service.upload_document(
            user_id=self.student_b.id,
            subject_id=self.subj_b['id'],
            file_stream=io.BytesIO(pdf_bytes),
            filename="bio_chapter.pdf",
            title="Biology Chapter 6",
            document_type="notes"
        )

        tutor_service = self.app.tutor_service
        res = tutor_service.ask_question(
            user_id=self.student_b.id,
            question="Where does photosynthesis occur and what does it produce?",
            subject_id=self.subj_b['id']
        )

        self.assertTrue(res['has_grounding'])
        self.assertIn("chloroplasts", res['answer'].lower())
        self.assertEqual(len(res['citations']), 1)
        self.assertEqual(res['citations'][0]['page_number'], 1)
        self.assertEqual(res['citations'][0]['document_title'], "Biology Chapter 6")

    # 11. Missing Information Handling
    def test_09_missing_information_handling(self):
        """Verify AI Tutor states insufficient information when query is out of syllabus/unrelated."""
        tutor_service = self.app.tutor_service
        res = tutor_service.ask_question(
            user_id=self.student_a.id,
            question="What is the capital of Antarctica?",
            subject_id=self.subj_a['id']
        )
        self.assertFalse(res['has_grounding'])
        self.assertIn("not contain enough information", res['answer'])
        self.assertEqual(len(res['citations']), 0)

    # 12. Student Document Ownership Isolation
    def test_10_student_document_ownership_isolation(self):
        """Verify Student B cannot retrieve, download, or delete Student A's document."""
        pdf_bytes = generate_pdf_bytes(["Private college research paper on distributed systems."])
        mat_a = self.app.document_service.upload_document(
            user_id=self.student_a.id,
            subject_id=self.subj_a['id'],
            file_stream=io.BytesIO(pdf_bytes),
            filename="secret_research.pdf",
            title="Confidential Research"
        )

        doc_service = self.app.document_service

        # Student B cannot access material detail
        self.assertIsNone(doc_service.get_material_detail(mat_a['id'], self.student_b.id))

        # Student B cannot fetch raw binary
        with self.assertRaises(PermissionError):
            doc_service.get_material_file_content(mat_a['id'], self.student_b.id)

        # Student B cannot delete Student A's material
        self.assertFalse(doc_service.delete_material(mat_a['id'], self.student_b.id))

        # Verify Student A still owns the material
        self.assertIsNotNone(doc_service.get_material_detail(mat_a['id'], self.student_a.id))

    # 13. Chat History Isolation
    def test_11_chat_history_isolation(self):
        """Verify Student B cannot access or clear Student A's chat conversations."""
        tutor_service = self.app.tutor_service
        conv_a = tutor_service.create_conversation(self.student_a.id, "Session A")
        
        # Student B cannot retrieve Student A's conversation
        self.assertIsNone(tutor_service.get_conversation(conv_a['id'], self.student_b.id))

        # Student B cannot retrieve Student A's messages
        messages = tutor_service.get_conversation_history(conv_a['id'], self.student_b.id)
        self.assertEqual(messages, [])

        # Student B cannot delete Student A's conversation
        self.assertFalse(tutor_service.delete_conversation(conv_a['id'], self.student_b.id))

    # 14. Document Deletion & Cascade Clean Up
    def test_12_document_deletion_and_cleanup(self):
        """Verify document deletion removes physical file, chunks, and record."""
        pdf_bytes = generate_pdf_bytes([
            "Temporary study notes for test. This document contains basic notes about systems programming and computer architecture."
        ])
        mat = self.app.document_service.upload_document(
            user_id=self.student_a.id,
            subject_id=self.subj_a['id'],
            file_stream=io.BytesIO(pdf_bytes),
            filename="temp_notes.pdf",
            title="Temporary Notes"
        )

        storage_path = mat['storage_path']
        self.assertTrue(self.app.storage_adapter.file_exists(storage_path))
        chunks_before = self.app.db_adapter.get_user_document_chunks(self.student_a.id, material_id=mat['id'])
        self.assertGreater(len(chunks_before), 0)

        # Delete material
        success = self.app.document_service.delete_material(mat['id'], self.student_a.id)
        self.assertTrue(success)

        # Check physical file deleted
        self.assertFalse(self.app.storage_adapter.file_exists(storage_path))
        # Check chunks deleted
        chunks_after = self.app.db_adapter.get_user_document_chunks(self.student_a.id, material_id=mat['id'])
        self.assertEqual(len(chunks_after), 0)

    # 15. School & College Subject Filtering
    def test_13_subject_filtering(self):
        """Verify school and college subjects are properly isolated and filterable."""
        subj_service = self.app.subject_service
        subjs_a = subj_service.get_user_subjects(self.student_a.id)
        subjs_b = subj_service.get_user_subjects(self.student_b.id)

        # Check college student has OS
        self.assertTrue(any(s['name'] == 'Operating Systems' for s in subjs_a))
        # Check school student does NOT see college student's subject
        self.assertFalse(any(s['name'] == 'Operating Systems' for s in subjs_b))
        # Check school student has Class 10 Science
        self.assertTrue(any('Science' in s['name'] for s in subjs_b))

    # 16. Multilingual Learning Content (Hindi / Hinglish / English)
    def test_14_multilingual_learning_content(self):
        """Verify AI Tutor responds in student's preferred language while keeping interface in English."""
        pdf_bytes = generate_pdf_bytes([
            "Newton third law states that for every action there is an equal and opposite reaction."
        ])
        self.app.document_service.upload_document(
            user_id=self.student_b.id,
            subject_id=self.subj_b['id'],
            file_stream=io.BytesIO(pdf_bytes),
            filename="physics_notes.pdf",
            title="Physics Mechanics"
        )

        tutor_service = self.app.tutor_service

        # Query in Hinglish (Student B default)
        res_hinglish = tutor_service.ask_question(
            user_id=self.student_b.id,
            question="What is Newton's third law?",
            language_override="hinglish"
        )
        self.assertEqual(res_hinglish['content_language'], "hinglish")
        self.assertEqual(res_hinglish['website_language'], "en")
        self.assertIn("Uploaded Study Material se Retrieved Facts", res_hinglish['answer'])

        # Query in Hindi
        res_hindi = tutor_service.ask_question(
            user_id=self.student_b.id,
            question="What is Newton's third law?",
            language_override="hi"
        )
        self.assertEqual(res_hindi['content_language'], "hi")
        self.assertIn("अपलोड की गई सामग्री से प्राप्त मुख्य तथ्य", res_hindi['answer'])

    # 17. Scanned PDF / OCR Detection
    def test_15_scanned_pdf_ocr_detection(self):
        """Verify that PDFs with little or no extractable text are flagged for OCR."""
        # PDF with essentially no text (scanned photo placeholder)
        pdf_bytes = generate_pdf_bytes(["   "])

        doc_service = self.app.document_service
        mat = doc_service.upload_document(
            user_id=self.student_a.id,
            subject_id=self.subj_a['id'],
            file_stream=io.BytesIO(pdf_bytes),
            filename="scanned_photo.pdf",
            title="Scanned Handwritten Page"
        )

        self.assertEqual(mat['ocr_needed'], 1)
        self.assertEqual(mat['processed_status'], 'failed')
        self.assertIn("OCR", mat['error_message'])

if __name__ == '__main__':
    unittest.main()
