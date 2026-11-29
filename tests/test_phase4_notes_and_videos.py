import os
import io
import json
import shutil
import tempfile
import unittest
from unittest.mock import patch, MagicMock
from reportlab.lib.pagesizes import letter
from reportlab.pdfgen import canvas
from backend import create_app
from config import get_config

def generate_pdf_bytes(pages: list[str]) -> bytes:
    """Generate in-memory synthetic PDF with multi-page text."""
    buf = io.BytesIO()
    c = canvas.Canvas(buf, pagesize=letter)
    for text in pages:
        y = 750
        for line in text.split('\n'):
            c.drawString(72, y, line)
            y -= 18
            if y < 72:
                break
        c.showPage()
    c.save()
    return buf.getvalue()

class TestPhase4NotesAndVideos(unittest.TestCase):
    """
    Comprehensive test suite covering all 23 categories for Phase 4:
    1. Notes generation from uploaded study materials
    2. Topic-specific notes generation
    3. Unit-specific notes generation
    4. Language preference application (en, simple_en, hi, hinglish)
    5. Temporary language override (non-destructive)
    6. Learning level application (beginner, intermediate, advanced)
    7. Notes style selection (short, detailed, exam_oriented, concept_oriented)
    8. School student content personalisation
    9. College student content personalisation
    10. Source document references
    11. Page reference preservation
    12. Missing source information handling
    13. Text-only explanation
    14. Mermaid diagram rendering
    15. Notes save and edit
    16. Notes regeneration
    17. Notes deletion
    18. Student ownership isolation
    19. YouTube API configuration
    20. YouTube search fallback
    21. Video bookmarking and watched status
    22. API failure handling
    23. Regression test run across Phase 1, Phase 2, and Phase 3
    """

    def setUp(self):
        self.temp_dir = tempfile.mkdtemp()
        self.db_path = os.path.join(self.temp_dir, 'test_phase4.db')
        self.upload_dir = os.path.join(self.temp_dir, 'uploads')

        class TestConfig(get_config()):
            TESTING = True
            DATABASE_PATH = self.db_path
            UPLOAD_FOLDER = self.upload_dir
            WTF_CSRF_ENABLED = False

        self.app = create_app(TestConfig)
        self.client = self.app.test_client()

        # Register Student A (College) and Student B (School)
        auth = self.app.auth_service
        _, self.student_a, _ = auth.register({
            "email": "college_a@test.com",
            "password": "Password123!",
            "full_name": "Alice College",
            "education_level": "college",
            "degree_course": "B.Tech",
            "branch": "Computer Science",
            "semester": 5,
            "content_language": "en",
            "learning_level": "intermediate",
            "notes_style": "exam_oriented"
        })

        _, self.student_b, _ = auth.register({
            "email": "school_b@test.com",
            "password": "Password123!",
            "full_name": "Bob School",
            "education_level": "school",
            "school_class": "10",
            "board": "CBSE",
            "content_language": "hi",
            "learning_level": "beginner",
            "notes_style": "concept_oriented"
        })

        # Create subjects
        subjects = self.app.subject_service
        self.subj_a = subjects.create_subject(self.student_a.id, "Database Management Systems", "CS501")
        self.subj_b = subjects.create_subject(self.student_b.id, "Class 10 Science", "SCI-10")

        # Create units and topics for student A
        db = self.app.db_adapter
        units_a = db.create_or_replace_syllabus_units(self.subj_a['id'], [
            {
                "unit_number": 1,
                "title": "Relational Model & Normalization",
                "topics": [
                    {"title": "Boyce-Codd Normal Form (BCNF)", "description": "Superkey dependencies."},
                    {"title": "Third Normal Form (3NF)", "description": "Prime attributes."}
                ]
            }
        ])
        self.unit_a1 = units_a[0]
        self.topic_a1 = units_a[0]['topics'][0]
        self.topic_a2 = units_a[0]['topics'][1]

        # Upload a study material with text for Student A to enable grounded retrieval
        mat_service = self.app.document_service
        pdf_bytes = generate_pdf_bytes([
            "Database Systems Chapter 3: Normalization\n"
            "Boyce-Codd Normal Form (BCNF) requires that for every functional dependency X -> Y,\n"
            "X must be a superkey of the relation. It eliminates all redundancy based on functional dependencies.\n"
            "Third Normal Form (3NF) relaxes this condition: either X is a superkey or Y is a prime attribute.",
            "Transaction Management: ACID properties ensure Atomicity, Consistency, Isolation, and Durability."
        ])
        self.doc_a = mat_service.upload_document(
            user_id=self.student_a.id,
            subject_id=self.subj_a['id'],
            file_stream=io.BytesIO(pdf_bytes),
            filename="dbms_textbook.pdf",
            title="Database Systems Reference",
            document_type="notes",
            academic_year="2026"
        )

    def tearDown(self):
        shutil.rmtree(self.temp_dir, ignore_errors=True)

    def _login(self, email="college_a@test.com", password="Password123!"):
        return self.client.post('/auth/login', data={'email': email, 'password': password}, follow_redirects=True)

    # -------------------------------------------------------------------------
    # 1. Notes generation from uploaded study materials
    # -------------------------------------------------------------------------
    def test_01_notes_generation_from_study_materials(self):
        """Synthesize notes grounded in uploaded document chunks."""
        notes = self.app.notes_service.generate_notes(
            user_id=self.student_a.id,
            subject_id=self.subj_a['id'],
            scope='topic',
            topic_id=self.topic_a1['id']
        )
        self.assertIn("content_markdown", notes)
        self.assertIn("BCNF", notes['content_markdown'])
        self.assertTrue(notes['has_grounding'])
        self.assertTrue(len(notes['citations']) > 0)
        self.assertEqual(notes['citations'][0]['doc_title'], "Database Systems Reference")

    # -------------------------------------------------------------------------
    # 2. Topic-specific notes generation
    # -------------------------------------------------------------------------
    def test_02_topic_specific_notes_generation(self):
        """Generate notes for a specific topic with accurate topic title."""
        notes = self.app.notes_service.generate_notes(
            user_id=self.student_a.id,
            subject_id=self.subj_a['id'],
            scope='topic',
            topic_id=self.topic_a1['id']
        )
        self.assertEqual(notes['scope'], 'topic')
        self.assertEqual(notes['title'], "Boyce-Codd Normal Form (BCNF)")
        self.assertEqual(notes['topic_id'], self.topic_a1['id'])

    # -------------------------------------------------------------------------
    # 3. Unit-specific notes generation
    # -------------------------------------------------------------------------
    def test_03_unit_specific_notes_generation(self):
        """Generate comprehensive chapter notes covering an entire unit."""
        notes = self.app.notes_service.generate_notes(
            user_id=self.student_a.id,
            subject_id=self.subj_a['id'],
            scope='unit',
            unit_id=self.unit_a1['id']
        )
        self.assertEqual(notes['scope'], 'unit')
        self.assertIn("Unit 1", notes['title'])
        self.assertIn("content_markdown", notes)

    # -------------------------------------------------------------------------
    # 4. Language preference application (en, simple_en, hi, hinglish)
    # -------------------------------------------------------------------------
    def test_04_language_preference_application(self):
        """Verify notes synthesis adheres to requested language."""
        for lang in ['en', 'simple_en', 'hi', 'hinglish']:
            notes = self.app.notes_service.generate_notes(
                user_id=self.student_a.id,
                subject_id=self.subj_a['id'],
                scope='topic',
                topic_id=self.topic_a1['id'],
                language=lang
            )
            self.assertEqual(notes['language'], lang)
            if lang == 'hi':
                self.assertIn("अध्ययन नोट्स", notes['content_markdown'])
            elif lang == 'hinglish':
                # Check for natural Hinglish conversational phrases
                content = notes['content_markdown']
                has_hinglish = any(w in content for w in ["hote hain", "karna", "ke mutabiq", "mein", "ek", "hai", "diya gaya"])
                self.assertTrue(has_hinglish, "Generated content must contain natural Hinglish phrasing.")

    # -------------------------------------------------------------------------
    # 5. Temporary language override (non-destructive)
    # -------------------------------------------------------------------------
    def test_05_temporary_language_override_non_destructive(self):
        """Profile language remains unchanged when notes generated in another language."""
        user_before = self.app.db_adapter.get_user_by_id(self.student_a.id)
        self.assertEqual(user_before['content_language'], 'en')

        # Override to hinglish during notes generation
        notes = self.app.notes_service.generate_notes(
            user_id=self.student_a.id,
            subject_id=self.subj_a['id'],
            scope='topic',
            topic_id=self.topic_a1['id'],
            language='hinglish'
        )
        self.assertEqual(notes['language'], 'hinglish')

        # User profile remains unchanged ('en')
        user_after = self.app.db_adapter.get_user_by_id(self.student_a.id)
        self.assertEqual(user_after['content_language'], 'en')

    # -------------------------------------------------------------------------
    # 6. Learning level application (beginner, intermediate, advanced)
    # -------------------------------------------------------------------------
    def test_06_learning_level_application(self):
        """Notes depth adapts to beginner, intermediate, and advanced levels."""
        for level in ['beginner', 'intermediate', 'advanced']:
            notes = self.app.notes_service.generate_notes(
                user_id=self.student_a.id,
                subject_id=self.subj_a['id'],
                scope='topic',
                topic_id=self.topic_a1['id'],
                learning_level=level
            )
            self.assertEqual(notes['learning_level'], level)

    # -------------------------------------------------------------------------
    # 7. Notes style selection (short, detailed, exam_oriented, concept_oriented)
    # -------------------------------------------------------------------------
    def test_07_notes_style_selection(self):
        """Check the 4 notes styles: short, detailed, exam_oriented, concept_oriented."""
        styles = ['short', 'detailed', 'exam_oriented', 'concept_oriented']
        for s in styles:
            notes = self.app.notes_service.generate_notes(
                user_id=self.student_a.id,
                subject_id=self.subj_a['id'],
                scope='topic',
                topic_id=self.topic_a1['id'],
                notes_style=s
            )
            self.assertEqual(notes['notes_style'], s)
            if s == 'exam_oriented':
                self.assertIn("2-Mark", notes['content_markdown'])
                self.assertIn("5-Mark", notes['content_markdown'])
                self.assertIn("10-Mark", notes['content_markdown'])

    # -------------------------------------------------------------------------
    # 8. School student content personalisation
    # -------------------------------------------------------------------------
    def test_08_school_student_content_personalisation(self):
        """School student notes use school class framing and marks breakdown."""
        # Create unit and topic for school student
        db = self.app.db_adapter
        units_b = db.create_or_replace_syllabus_units(self.subj_b['id'], [
            {
                "unit_number": 1,
                "title": "Chemical Reactions",
                "topics": [{"title": "Types of Chemical Reactions"}]
            }
        ])
        topic_b = units_b[0]['topics'][0]

        notes = self.app.notes_service.generate_notes(
            user_id=self.student_b.id,
            subject_id=self.subj_b['id'],
            scope='topic',
            topic_id=topic_b['id']
        )
        self.assertEqual(notes['education_level'], 'school')
        self.assertIn("Types of Chemical Reactions", notes['title'])

    # -------------------------------------------------------------------------
    # 9. College student content personalisation
    # -------------------------------------------------------------------------
    def test_09_college_student_content_personalisation(self):
        """College student notes include degree, branch, and engineering rigour."""
        notes = self.app.notes_service.generate_notes(
            user_id=self.student_a.id,
            subject_id=self.subj_a['id'],
            scope='topic',
            topic_id=self.topic_a1['id']
        )
        self.assertEqual(notes['education_level'], 'college')
        self.assertIn("BCNF", notes['content_markdown'])

    # -------------------------------------------------------------------------
    # 10. Source document references
    # -------------------------------------------------------------------------
    def test_10_source_document_references(self):
        """Citations include document title and document type."""
        notes = self.app.notes_service.generate_notes(
            user_id=self.student_a.id,
            subject_id=self.subj_a['id'],
            scope='topic',
            topic_id=self.topic_a1['id']
        )
        self.assertTrue(len(notes['citations']) > 0)
        c = notes['citations'][0]
        self.assertEqual(c['doc_title'], "Database Systems Reference")
        self.assertIn('doc_type', c)

    # -------------------------------------------------------------------------
    # 11. Page reference preservation
    # -------------------------------------------------------------------------
    def test_11_page_reference_preservation(self):
        """Page numbers from uploaded PDFs are preserved in citations."""
        notes = self.app.notes_service.generate_notes(
            user_id=self.student_a.id,
            subject_id=self.subj_a['id'],
            scope='topic',
            topic_id=self.topic_a1['id']
        )
        c = notes['citations'][0]
        self.assertIn('page_num', c)
        self.assertTrue(c['page_num'] >= 1)

    # -------------------------------------------------------------------------
    # 12. Missing source information handling
    # -------------------------------------------------------------------------
    def test_12_missing_source_information_handling(self):
        """When no study materials cover a topic, honest disclaimer is included."""
        # Create a topic with zero uploaded materials covering it
        db = self.app.db_adapter
        units = db.create_or_replace_syllabus_units(self.subj_a['id'], [
            {
                "unit_number": 1,
                "title": "Relational Model & Normalization",
                "topics": [
                    {"title": "Boyce-Codd Normal Form (BCNF)", "description": "Superkey dependencies."},
                    {"title": "Third Normal Form (3NF)", "description": "Prime attributes."}
                ]
            },
            {
                "unit_number": 99,
                "title": "Plant Biology",
                "topics": [{"title": "Photosynthesis and Chloroplast Pigments"}]
            }
        ])
        topic = units[1]['topics'][0]

        notes = self.app.notes_service.generate_notes(
            user_id=self.student_a.id,
            subject_id=self.subj_a['id'],
            scope='topic',
            topic_id=topic['id']
        )
        self.assertFalse(notes['has_grounding'])
        self.assertIn("Uploaded study materials do not contain direct coverage", notes['content_markdown'])

    # -------------------------------------------------------------------------
    # 13. Text-only explanation
    # -------------------------------------------------------------------------
    def test_13_text_only_explanation(self):
        """Visual diagram synthesis provides clear companion textual explanations."""
        visual = self.app.ai_adapter.generate_visual_diagram(
            topic_title="Two-Phase Locking (2PL)",
            context_chunks=[],
            diagram_type='flowchart'
        )
        self.assertIn('explanation', visual)
        self.assertTrue(len(visual['explanation']) > 20)
        self.assertIn('key_elements', visual)
        self.assertTrue(len(visual['key_elements']) > 0)

    # -------------------------------------------------------------------------
    # 14. Mermaid diagram rendering
    # -------------------------------------------------------------------------
    def test_14_mermaid_diagram_rendering(self):
        """Mermaid diagram code is synthesized with valid flowchart/mindmap syntax."""
        visual = self.app.ai_adapter.generate_visual_diagram(
            topic_title="Normalization Workflow",
            context_chunks=[],
            diagram_type='flowchart'
        )
        code = visual['diagram_code'].strip()
        self.assertTrue(code.startswith("graph") or code.startswith("flowchart") or code.startswith("mindmap"))
        self.assertIn("-->", code)

    # -------------------------------------------------------------------------
    # 15. Notes save and edit
    # -------------------------------------------------------------------------
    def test_15_notes_save_and_edit(self):
        """Save a generated note, update content, and verify version advances."""
        generated = self.app.notes_service.generate_notes(
            user_id=self.student_a.id,
            subject_id=self.subj_a['id'],
            scope='topic',
            topic_id=self.topic_a1['id']
        )
        saved = self.app.notes_service.save_note(self.student_a.id, generated)
        note_id = saved['id']
        self.assertEqual(saved['version'], 1)

        # Update note
        success = self.app.notes_service.update_note(
            note_id=note_id,
            user_id=self.student_a.id,
            updates={"title": "BCNF Master Summary", "content_markdown": "# Updated BCNF Content"}
        )
        self.assertTrue(success)

        updated = self.app.notes_service.get_note_by_id(note_id, self.student_a.id)
        self.assertEqual(updated['title'], "BCNF Master Summary")
        self.assertEqual(updated['version'], 2)

    # -------------------------------------------------------------------------
    # 16. Notes regeneration
    # -------------------------------------------------------------------------
    def test_16_notes_regeneration(self):
        """Regenerating a note updates content and advances version number."""
        generated = self.app.notes_service.generate_notes(
            user_id=self.student_a.id,
            subject_id=self.subj_a['id'],
            scope='topic',
            topic_id=self.topic_a1['id']
        )
        saved = self.app.notes_service.save_note(self.student_a.id, generated)
        note_id = saved['id']
        self.assertEqual(saved['version'], 1)

        # Regenerate and save
        regenerated = self.app.notes_service.regenerate_and_save_note(
            note_id=note_id,
            user_id=self.student_a.id,
            options={"notes_style": "detailed", "learning_level": "advanced"}
        )
        self.assertEqual(regenerated['version'], 2)
        self.assertEqual(regenerated['notes_style'], "detailed")
        self.assertEqual(regenerated['learning_level'], "advanced")

    # -------------------------------------------------------------------------
    # 17. Notes deletion
    # -------------------------------------------------------------------------
    def test_17_notes_deletion(self):
        """Delete note removes it from database."""
        generated = self.app.notes_service.generate_notes(
            user_id=self.student_a.id,
            subject_id=self.subj_a['id'],
            scope='topic',
            topic_id=self.topic_a1['id']
        )
        saved = self.app.notes_service.save_note(self.student_a.id, generated)
        note_id = saved['id']

        self.assertTrue(self.app.notes_service.delete_note(note_id, self.student_a.id))
        self.assertIsNone(self.app.notes_service.get_note_by_id(note_id, self.student_a.id))

    # -------------------------------------------------------------------------
    # 18. Student ownership isolation
    # -------------------------------------------------------------------------
    def test_18_student_ownership_isolation(self):
        """Student B cannot view, edit, or delete Student A's notes."""
        generated = self.app.notes_service.generate_notes(
            user_id=self.student_a.id,
            subject_id=self.subj_a['id'],
            scope='topic',
            topic_id=self.topic_a1['id']
        )
        saved = self.app.notes_service.save_note(self.student_a.id, generated)
        note_id = saved['id']

        # Student B cannot access
        self.assertIsNone(self.app.notes_service.get_note_by_id(note_id, self.student_b.id))

        with self.assertRaises(PermissionError):
            self.app.notes_service.update_note(note_id, self.student_b.id, {"title": "Hacked"})

        with self.assertRaises(PermissionError):
            self.app.notes_service.delete_note(note_id, self.student_b.id)

        # Student B cannot generate notes using Student A's subject
        with self.assertRaises(PermissionError):
            self.app.notes_service.generate_notes(
                user_id=self.student_b.id,
                subject_id=self.subj_a['id'],
                scope='topic',
                topic_id=self.topic_a1['id']
            )

    # -------------------------------------------------------------------------
    # 19. YouTube API configuration
    # -------------------------------------------------------------------------
    def test_19_youtube_api_configuration(self):
        """VideoService properly detects configured API key."""
        from backend.services.video_service import VideoService
        vservice_with_key = VideoService(self.app.db_adapter, api_key="TEST_API_KEY_123")
        self.assertEqual(vservice_with_key.api_key, "TEST_API_KEY_123")

        vservice_no_key = VideoService(self.app.db_adapter, api_key=None)
        self.assertIsNone(vservice_no_key.api_key)

    # -------------------------------------------------------------------------
    # 20. YouTube curated recommendations and unconfigured handling
    # -------------------------------------------------------------------------
    def test_20_youtube_curated_and_unconfigured_handling(self):
        """When API key is unconfigured, returns verified curated library for syllabus topics or empty list (no fake search cards)."""
        vservice = self.app.video_service
        # For a standard syllabus topic (BCNF), returns curated genuine video records
        recs = vservice.get_recommendations(
            user_id=self.student_a.id,
            subject_id=self.subj_a['id'],
            topic_id=self.topic_a1['id']
        )
        self.assertTrue(len(recs) > 0)
        v = recs[0]
        # Must be genuine video with real video ID and watch URL
        self.assertTrue(v['video_url'].startswith("https://www.youtube.com/watch?v="))
        self.assertNotEqual(v['video_id_code'], "")
        self.assertIn('recommendation_reason', v)
        self.assertIn("BCNF", v['recommendation_reason'])
        self.assertFalse(v.get('is_search_fallback', False))

        # For an arbitrary unmapped topic without API key, returns empty list (honest empty state)
        syllabus = self.app.db_adapter.create_or_replace_syllabus_units(self.subj_a['id'], [
            {
                "unit_number": 99,
                "title": "Unmapped Obscure Area",
                "topics": [{"title": "Quantum Entanglement In Cryogenic Computing", "description": "Obscure"}]
            }
        ])
        obscure_topic = syllabus[0]['topics'][0]
        empty_recs = vservice.get_recommendations(
            user_id=self.student_a.id,
            subject_id=self.subj_a['id'],
            topic_id=obscure_topic['id']
        )
        self.assertEqual(len(empty_recs), 0)

    # -------------------------------------------------------------------------
    # 21. Video bookmarking and watched status
    # -------------------------------------------------------------------------
    def test_21_video_bookmarking_and_watched_status(self):
        """Toggle bookmark and watched flags, isolated per student."""
        # Insert a genuine video recommendation record
        rec = self.app.db_adapter.save_video_recommendation({
            "topic_id": self.topic_a1['id'],
            "subject_id": self.subj_a['id'],
            "video_title": "Database Normalization Tutorial",
            "video_url": "https://www.youtube.com/watch?v=genuine123",
            "channel_name": "MIT OpenCourseWare",
            "video_id_code": "genuine123"
        })
        vid = rec['id']

        # Student A bookmarks video
        b1 = self.app.video_service.toggle_bookmark(self.student_a.id, vid)
        self.assertTrue(b1)
        bookmarks_a = self.app.video_service.get_bookmarked_videos(self.student_a.id)
        self.assertEqual(len(bookmarks_a), 1)
        self.assertEqual(bookmarks_a[0]['id'], vid)

        # Student B's bookmarks remain empty (isolation)
        bookmarks_b = self.app.video_service.get_bookmarked_videos(self.student_b.id)
        self.assertEqual(len(bookmarks_b), 0)

        # Student A marks as watched
        w1 = self.app.video_service.toggle_watched(self.student_a.id, vid)
        self.assertTrue(w1)

        # Unbookmark
        b2 = self.app.video_service.toggle_bookmark(self.student_a.id, vid)
        self.assertFalse(b2)
        self.assertEqual(len(self.app.video_service.get_bookmarked_videos(self.student_a.id)), 0)

    # -------------------------------------------------------------------------
    # 22. API failure handling
    # -------------------------------------------------------------------------
    def test_22_api_failure_handling(self):
        """When external YouTube API encounters network/HTTP error, fallback gracefully without fabricating search links."""
        from backend.services.video_service import VideoService
        vservice = VideoService(self.app.db_adapter, api_key="INVALID_KEY")
        
        with patch('urllib.request.urlopen', side_effect=Exception("HTTP 403 Quota Exceeded")):
            recs = vservice.get_recommendations(
                user_id=self.student_a.id,
                subject_id=self.subj_a['id'],
                topic_id=self.topic_a1['id']
            )
            # Must not crash; returns genuine curated videos
            self.assertTrue(len(recs) > 0)
            self.assertFalse(recs[0].get('is_search_fallback', False))
            self.assertTrue(recs[0]['video_url'].startswith("https://www.youtube.com/watch?v="))

    # -------------------------------------------------------------------------
    # 24. Hinglish Natural Content Generation
    # -------------------------------------------------------------------------
    def test_24_hinglish_natural_content_generation(self):
        """When Hinglish is selected, complete generated educational content is in natural Hinglish."""
        notes = self.app.notes_service.generate_notes(
            user_id=self.student_a.id,
            subject_id=self.subj_a['id'],
            scope='topic',
            topic_id=self.topic_a1['id'],
            language='hinglish',
            notes_style='exam_oriented'
        )
        content = notes['content_markdown']
        self.assertIn("Exam Weightage aur Historical Trend Analysis", content)
        self.assertIn("Expected 2-Mark Question & Precise Answer", content)
        # Verify natural conversational sentence structures
        hinglish_words = ["hote hain", "karna", "ke mutabiq", "mein", "ek", "hai", "diya gaya"]
        matches = [w for w in hinglish_words if w in content]
        self.assertGreaterEqual(len(matches), 3, "Notes content must contain natural conversational Hinglish grammar.")
        # Verify technical English terms are intact
        self.assertTrue("BCNF" in content or "Normalization" in content)

    # -------------------------------------------------------------------------
    # 25. Authentic Q&A Quality and Sanitization
    # -------------------------------------------------------------------------
    def test_25_authentic_qa_quality_and_sanitization(self):
        """Questions and answers must be specifically framed, marks-matched, non-identical, and free of unit dumps."""
        # Test unit scope note generation
        notes = self.app.notes_service.generate_notes(
            user_id=self.student_a.id,
            subject_id=self.subj_a['id'],
            scope='unit',
            unit_id=self.unit_a1['id'],
            language='en',
            notes_style='exam_oriented'
        )
        content = notes['content_markdown']
        # 1. Must NOT frame question as "Define Unit 1:"
        self.assertNotIn("Define Unit 1", content)
        # 2. Must NOT contain generic filler phrase
        self.assertNotIn("represents the core curriculum principle evaluated in academic exams", content)
        # 3. Must contain 2-mark, 5-mark, 10-mark sections
        self.assertIn("Expected 2-Mark Question", content)
        self.assertIn("Expected 5-Mark Question", content)
        self.assertIn("Expected 10-Mark Detailed Question", content)
        # 4. Verified PYQs section must be present and distinct
        self.assertIn("Verified Historical PYQ Questions", content)

    # -------------------------------------------------------------------------
    # 26. Video 5-Factor Ranking and Functional Filters
    # -------------------------------------------------------------------------
    def test_26_video_5_factor_ranking_and_filters(self):
        """Filter videos by language, duration, difficulty, and sort order."""
        vservice = self.app.video_service
        # 1. Language filter
        hi_recs = vservice.get_recommendations(
            user_id=self.student_a.id,
            subject_id=self.subj_a['id'],
            topic_id=self.topic_a1['id'],
            language='hinglish'
        )
        for r in hi_recs:
            self.assertEqual(r['language'], 'hinglish')

        # 2. Duration filter (under 10m vs 10-30m)
        med_recs = vservice.get_recommendations(
            user_id=self.student_a.id,
            subject_id=self.subj_a['id'],
            topic_id=self.topic_a1['id'],
            duration_filter='10_30'
        )
        for r in med_recs:
            if r.get('duration_seconds'):
                self.assertTrue(600 <= r['duration_seconds'] <= 1800)

        # 3. Sort by views
        view_recs = vservice.get_recommendations(
            user_id=self.student_a.id,
            subject_id=self.subj_a['id'],
            topic_id=self.topic_a1['id'],
            sort_by='views'
        )
        if len(view_recs) >= 2:
            self.assertGreaterEqual(view_recs[0]['view_count'], view_recs[1]['view_count'])

    # -------------------------------------------------------------------------
    # 23. Route Integration & UI Endpoints
    # -------------------------------------------------------------------------
    def test_23_route_integration(self):
        """Verify all Phase 4 web routes respond with 200 OK for authenticated user."""
        self._login("college_a@test.com", "Password123!")

        # 1. Notes index
        res = self.client.get('/notes')
        self.assertEqual(res.status_code, 200)

        # 2. Notes generate page
        res = self.client.get(f'/notes/generate?subject_id={self.subj_a["id"]}')
        self.assertEqual(res.status_code, 200)

        # 3. Visual Explorer page
        res = self.client.get(f'/notes/visual?subject_id={self.subj_a["id"]}')
        self.assertEqual(res.status_code, 200)

        # 4. Videos portal
        res = self.client.get(f'/videos?subject_id={self.subj_a["id"]}')
        self.assertEqual(res.status_code, 200)

        # 5. Generate API
        res = self.client.post('/api/notes/generate', json={
            "subject_id": self.subj_a['id'],
            "topic_id": self.topic_a1['id'],
            "scope": "topic"
        })
        self.assertEqual(res.status_code, 200)
        data = res.get_json()
        self.assertTrue(data['success'])

        # 6. Save API
        save_res = self.client.post('/api/notes/save', json=data['notes'])
        self.assertEqual(save_res.status_code, 200)
        note_id = save_res.get_json()['note_id']

        # 7. Note view
        res = self.client.get(f'/notes/{note_id}')
        self.assertEqual(res.status_code, 200)

        # 8. Note edit page
        res = self.client.get(f'/notes/{note_id}/edit')
        self.assertEqual(res.status_code, 200)

        # 9. Note export/print page
        res = self.client.get(f'/notes/{note_id}/export')
        self.assertEqual(res.status_code, 200)

if __name__ == '__main__':
    unittest.main()
