import unittest
import sys
import os

# Add root directory to path
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))

from backend.services.tutor_service import TutorService
from backend.adapters.ai.local_rag_adapter import LocalRAGAdapter
from backend.services.pyq_service import PYQService

class DummyDB:
    """Mock database adapter for isolated testing."""
    def __init__(self, user_language='en'):
        self.user_language = user_language
        self.saved_profile = {}

    def get_user_by_id(self, user_id):
        return {
            'id': user_id,
            'name': 'Test Student',
            'email': 'student@test.edu',
            'content_language': self.user_language,
            'learning_level': 'intermediate',
            'notes_style': 'exam_oriented'
        }

    def update_user_preferences(self, user_id, **kwargs):
        self.saved_profile = kwargs

    def create_chat_conversation(self, user_id, title, subject_id=None):
        return {'id': 100, 'user_id': user_id, 'subject_id': subject_id, 'title': title}

    def add_chat_message(self, conversation_id, user_id, role, content, sources_json="[]", content_language='en'):
        return {'id': 1, 'conversation_id': conversation_id, 'role': role, 'content': content}

    def get_user_document_chunks(self, user_id, subject_id=None):
        return [
            {
                'id': 1,
                'material_id': 10,
                'document_title': 'DBMS_Notes.pdf',
                'original_name': 'DBMS_Notes.pdf',
                'page_number': 1,
                'content': 'ACID properties guarantee that database transactions are processed reliably. Atomicity means all or nothing. Consistency ensures rules are obeyed. Isolation prevents dirty reads. Durability persists commits.',
                'similarity_score': 0.85
            }
        ]

    def validate_ownership(self, user_id, **kwargs):
        return True

    def get_subject_by_id(self, subject_id, user_id):
        return {'id': subject_id, 'name': 'Database Systems'}

    def get_user_study_materials(self, user_id, **kwargs):
        return [{'id': 1, 'title': '2023 PYQ'}]

    def get_subject_pyq_questions(self, subject_id, user_id):
        return [
            {'id': 1, 'topic_id': 10, 'academic_year': '2023', 'unit_title': 'Unit 1'},
            {'id': 2, 'topic_id': 10, 'academic_year': '2023', 'unit_title': 'Unit 1'},
            {'id': 3, 'topic_id': 20, 'academic_year': '2024', 'unit_title': 'Unit 2'}
        ]

    def get_subject_syllabus_tree(self, subject_id):
        return [{'id': 1, 'topics': [{'id': 10}, {'id': 20}]}]

    def get_subject_topic_importance(self, subject_id):
        return [
            {'topic_id': 10, 'topic_title': 'ACID Properties in Transactions', 'pyq_appearance_count': 5, 'total_marks_allotted': 25, 'importance_score': 85.0},
            {'topic_id': 20, 'topic_title': 'Boyce-Codd Normal Form (BCNF)', 'pyq_appearance_count': 3, 'total_marks_allotted': 15, 'importance_score': 65.0},
            {'topic_id': 30, 'topic_title': 'Two-Phase Locking Protocol', 'pyq_appearance_count': 1, 'total_marks_allotted': 5, 'importance_score': 35.0},
            {'topic_id': 40, 'topic_title': 'Unused Topic Zero Appearance', 'pyq_appearance_count': 0, 'total_marks_allotted': 0, 'importance_score': 0.0}
        ]


class TestTutorLanguagePriorityAndResponses(unittest.TestCase):
    """Verify AI Tutor language priority rules and substantive responses."""

    def setUp(self):
        self.mock_db = DummyDB(user_language='en')
        self.ai_adapter = LocalRAGAdapter()
        self.tutor_service = TutorService(db_adapter=self.mock_db, ai_adapter=self.ai_adapter)

    def test_explicit_language_detection(self):
        """Test explicit language instruction parsing in user messages."""
        # Hinglish patterns
        self.assertEqual(self.tutor_service.detect_explicit_language("acid properties ko hinglish mai samjhao"), "hinglish")
        self.assertEqual(self.tutor_service.detect_explicit_language("explain normalization in hinglish"), "hinglish")
        self.assertEqual(self.tutor_service.detect_explicit_language("hinglish me batao"), "hinglish")

        # Hindi patterns
        self.assertEqual(self.tutor_service.detect_explicit_language("Explain this in simple Hindi"), "hi")
        self.assertEqual(self.tutor_service.detect_explicit_language("shuddh hindi me samjhaiye"), "hi")
        self.assertEqual(self.tutor_service.detect_explicit_language("हिंदी में समझाइए"), "hi")

        # Simple English patterns
        self.assertEqual(self.tutor_service.detect_explicit_language("explain in simple english"), "simple_en")
        self.assertEqual(self.tutor_service.detect_explicit_language("easy english please"), "simple_en")

        # Standard English patterns
        self.assertEqual(self.tutor_service.detect_explicit_language("explain in english"), "en")

        # No instruction
        self.assertIsNone(self.tutor_service.detect_explicit_language("What are ACID properties?"))

    def test_three_tier_language_priority(self):
        """
        Verify Priority Tier:
        1. Explicit message instruction overrides dropdown and profile.
        2. Dropdown override applies if no explicit message instruction.
        3. User profile setting applies if neither explicit nor dropdown.
        """
        # Case 1: Explicit instruction overrides both dropdown ('en') and user profile ('en')
        res1 = self.tutor_service.ask_question(
            user_id=1,
            question="acid properties ko hinglish mai samjhao",
            subject_id=1,
            language_override="en"
        )
        self.assertEqual(res1['content_language'], 'hinglish')
        self.assertIn("Saral Bhasha Mein", res1['answer'])
        self.assertIn("Atomicity", res1['answer'])

        # Case 2: Dropdown override applies when no explicit mention
        res2 = self.tutor_service.ask_question(
            user_id=1,
            question="What is Atomicity and Durability?",
            subject_id=1,
            language_override="hi"
        )
        self.assertEqual(res2['content_language'], 'hi')
        self.assertIn("परमाणुता", res2['answer'])

        # Case 3: Profile preference used when no explicit instruction and no dropdown
        self.mock_db.user_language = 'simple_en'
        res3 = self.tutor_service.ask_question(
            user_id=1,
            question="What is consistency?",
            subject_id=1,
            language_override=None
        )
        self.assertEqual(res3['content_language'], 'simple_en')
        self.assertIn("Easy Concept Summary", res3['answer'])

        # Profile remains unmutated (non-destructive)
        self.assertEqual(len(self.mock_db.saved_profile), 0)

    def test_hinglish_response_substance_and_terms(self):
        """Verify Hinglish response contains full concept breakdown, real-world examples, and English terms."""
        chunks = self.mock_db.get_user_document_chunks(1)
        res = self.ai_adapter.generate_answer(
            query="ACID properties ko Hinglish me samjhao",
            context_chunks=chunks,
            language="hinglish"
        )
        ans = res["answer"]

        # Verifies English technical terms are kept
        self.assertIn("Atomicity", ans)
        self.assertIn("Consistency", ans)
        self.assertIn("Isolation", ans)
        self.assertIn("Durability", ans)
        self.assertIn("Transaction", ans)

        # Verifies full Hinglish explanation
        self.assertIn("Saral Bhasha Mein", ans)
        self.assertIn("Bank Fund Transfer", ans)
        self.assertIn("Exam Tips", ans)

        # Verifies Mermaid flowchart syntax
        self.assertIn("```mermaid", ans)
        self.assertIn("flowchart", ans)

    def test_hindi_response_substance(self):
        """Verify Hindi response uses Devanagari with technical terms in parentheses."""
        chunks = self.mock_db.get_user_document_chunks(1)
        res = self.ai_adapter.generate_answer(
            query="ACID गुण क्या हैं?",
            context_chunks=chunks,
            language="hi"
        )
        ans = res["answer"]
        self.assertIn("परमाणुता (Atomicity)", ans)
        self.assertIn("निरंतरता (Consistency)", ans)
        self.assertIn("अलगाव (Isolation)", ans)
        self.assertIn("स्थायित्व (Durability)", ans)
        self.assertIn("व्यावहारिक उदाहरण", ans)

    def test_insufficient_materials_empty_grounding(self):
        """Verify proper fallback in requested language when no materials match."""
        res_hinglish = self.ai_adapter.generate_answer(
            query="Quantum Computing",
            context_chunks=[],
            language="hinglish"
        )
        self.assertFalse(res_hinglish["has_grounding"])
        self.assertIn("Uploaded Study Material mein Information available nahi hai", res_hinglish["answer"])

        res_hi = self.ai_adapter.generate_answer(
            query="Quantum Computing",
            context_chunks=[],
            language="hi"
        )
        self.assertFalse(res_hi["has_grounding"])
        self.assertIn("अपलोड की गई अध्ययन सामग्री में जानकारी उपलब्ध नहीं है", res_hi["answer"])


class TestPYQChartOptimization(unittest.TestCase):
    """Verify PYQ Chart data formatting and sorting."""

    def setUp(self):
        self.mock_db = DummyDB()
        self.pyq_service = PYQService(db_adapter=self.mock_db)

    def test_pyq_dashboard_chart_sorting_and_limits(self):
        """Verify Chart 1 and Chart 2 are sorted descending, exclude zero appearances, and contain metadata."""
        dashboard = self.pyq_service.get_pyq_analysis_dashboard(subject_id=1, user_id=1)
        charts = dashboard["charts"]

        # Chart 1: Frequently asked topics
        freq = charts["frequency"]
        self.assertIn("labels", freq)
        self.assertIn("data", freq)
        self.assertIn("full_titles", freq)
        self.assertEqual(len(freq["data"]), 3) # Excludes 0 appearance topic
        self.assertEqual(freq["data"], sorted(freq["data"], reverse=True))
        self.assertEqual(freq["labels"][0], 'ACID Properties in Transactions')
        self.assertEqual(freq["data"][0], 5)

        # Chart 2: Total Marks Allotted
        marks = charts["marks"]
        self.assertEqual(len(marks["data"]), 3)
        self.assertEqual(marks["data"], sorted(marks["data"], reverse=True))
        self.assertEqual(marks["data"][0], 25)

        # Chart 3: Unit-wise questions with percentages
        units = charts["units"]
        self.assertIn("percentages", units)
        self.assertIn("total_questions", units)
        self.assertEqual(units["total_questions"], 3)
        self.assertEqual(sum(units["percentages"]), 100.0)

if __name__ == '__main__':
    unittest.main()
