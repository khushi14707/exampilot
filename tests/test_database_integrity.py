import unittest
import os
import sqlite3
import tempfile
import shutil
from backend.adapters.database.sqlite_adapter import SQLiteDatabaseAdapter
from backend.adapters.storage.local_storage_adapter import LocalStorageAdapter

class TestDatabaseIntegrity(unittest.TestCase):
    """Test suite verifying schema completeness, foreign keys, cascades, and data integrity."""

    def setUp(self):
        self.temp_dir = tempfile.mkdtemp()
        self.db_path = os.path.join(self.temp_dir, 'test_integrity.db')
        self.adapter = SQLiteDatabaseAdapter(self.db_path)
        self.adapter.initialize_schema()

    def tearDown(self):
        shutil.rmtree(self.temp_dir, ignore_errors=True)

    def test_all_schema_tables_exist(self):
        """Verify that all finalized schema tables exist in the database."""
        expected_tables = {
            'schema_migrations', 'users', 'subjects', 'syllabus_units',
            'syllabus_topics', 'study_materials', 'document_chunks',
            'pyqs', 'pyq_questions', 'topic_importance', 'user_notes',
            'quizzes', 'quiz_questions', 'quiz_attempts', 'quiz_responses',
            'topic_mastery', 'study_plans', 'study_tasks',
            'video_recommendations', 'user_video_progress'
        }
        with sqlite3.connect(self.db_path) as conn:
            cursor = conn.cursor()
            cursor.execute("SELECT name FROM sqlite_master WHERE type='table';")
            actual_tables = {row[0] for row in cursor.fetchall()}

        missing = expected_tables - actual_tables
        self.assertEqual(len(missing), 0, f"Missing required tables in schema: {missing}")

    def test_foreign_key_enforcement(self):
        """Verify that foreign key constraints prevent orphan records."""
        with self.assertRaises(sqlite3.IntegrityError):
            with self.adapter._connection() as conn:
                # Attempt to insert a subject referencing non-existent user_id 9999
                conn.execute(
                    "INSERT INTO subjects (user_id, name) VALUES (?, ?)",
                    (9999, "Nonexistent Subject")
                )
                conn.commit()

    def test_cascade_delete(self):
        """Verify that deleting a user cascades to subjects, materials, and quizzes."""
        user = self.adapter.create_user({
            "email": "cascade@example.com",
            "password_hash": "hash123",
            "full_name": "Cascade User"
        })
        user_id = user['id']

        with self.adapter._connection() as conn:
            conn.execute("INSERT INTO subjects (user_id, name) VALUES (?, ?)", (user_id, "Subject 1"))
            subject_id = conn.execute("SELECT id FROM subjects WHERE user_id = ?", (user_id,)).fetchone()[0]
            conn.execute(
                "INSERT INTO user_notes (user_id, subject_id, title, content_markdown) VALUES (?, ?, ?, ?)",
                (user_id, subject_id, "Note 1", "Content 1")
            )
            conn.commit()

            # Delete user
            conn.execute("DELETE FROM users WHERE id = ?", (user_id,))
            conn.commit()

            # Verify subjects and notes are cascaded
            remaining_subjects = conn.execute("SELECT COUNT(*) FROM subjects WHERE user_id = ?", (user_id,)).fetchone()[0]
            remaining_notes = conn.execute("SELECT COUNT(*) FROM user_notes WHERE user_id = ?", (user_id,)).fetchone()[0]
            self.assertEqual(remaining_subjects, 0)
            self.assertEqual(remaining_notes, 0)

    def test_tenant_ownership_validation(self):
        """Verify validate_ownership strictly enforces tenant consistency."""
        u1 = self.adapter.create_user({"email": "u1@test.com", "password_hash": "h", "full_name": "U1"})
        u2 = self.adapter.create_user({"email": "u2@test.com", "password_hash": "h", "full_name": "U2"})

        with self.adapter._connection() as conn:
            cursor = conn.cursor()
            cursor.execute("INSERT INTO subjects (user_id, name) VALUES (?, ?)", (u1['id'], "U1 Subject"))
            s1_id = cursor.lastrowid
            cursor.execute("INSERT INTO syllabus_units (subject_id, unit_number, title) VALUES (?, ?, ?)", (s1_id, 1, "Unit 1"))
            u1_unit_id = cursor.lastrowid
            cursor.execute("INSERT INTO syllabus_topics (unit_id, title) VALUES (?, ?)", (u1_unit_id, "Topic 1"))
            t1_id = cursor.lastrowid
            conn.commit()

        # U1 owns Subject 1 and Topic 1
        self.assertTrue(self.adapter.validate_ownership(u1['id'], subject_id=s1_id))
        self.assertTrue(self.adapter.validate_ownership(u1['id'], topic_id=t1_id))
        self.assertTrue(self.adapter.validate_ownership(u1['id'], subject_id=s1_id, topic_id=t1_id))

        # U2 does NOT own Subject 1 or Topic 1
        self.assertFalse(self.adapter.validate_ownership(u2['id'], subject_id=s1_id))
        self.assertFalse(self.adapter.validate_ownership(u2['id'], topic_id=t1_id))

    def test_quiz_answers_never_exposed_before_submission(self):
        """Security check: verify get_quiz_for_taking strips all answers and rubrics."""
        user = self.adapter.create_user({"email": "quizsec@test.com", "password_hash": "h", "full_name": "Quiz Sec"})
        with self.adapter._connection() as conn:
            cursor = conn.cursor()
            cursor.execute("INSERT INTO subjects (user_id, name) VALUES (?, ?)", (user['id'], "Sub"))
            sub_id = cursor.lastrowid
            cursor.execute("INSERT INTO quizzes (user_id, subject_id, title) VALUES (?, ?, ?)", (user['id'], sub_id, "Midterm"))
            q_id = cursor.lastrowid
            cursor.execute("""
                INSERT INTO quiz_questions (
                    quiz_id, question_text, option_a, option_b, option_c, option_d,
                    correct_answer, model_answer, evaluation_rubric, explanation
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """, (q_id, "What is Semaphore?", "A", "B", "C", "D", "A", "Model Ans", "Rubric 100", "Detailed Explanation"))
            conn.commit()

        quiz_data = self.adapter.get_quiz_for_taking(q_id, user['id'])
        self.assertIsNotNone(quiz_data)
        question = quiz_data['questions'][0]

        # Verify sensitive evaluation criteria are stripped
        self.assertNotIn('correct_answer', question)
        self.assertNotIn('model_answer', question)
        self.assertNotIn('evaluation_rubric', question)
        self.assertNotIn('explanation', question)
        # Public fields are retained
        self.assertEqual(question['question_text'], "What is Semaphore?")
        self.assertEqual(question['option_a'], "A")

    def test_storage_path_traversal_protection(self):
        """Verify storage adapter strictly blocks path traversal attacks."""
        storage = LocalStorageAdapter(self.temp_dir)
        
        # Normal write and retrieve
        saved_path = storage.save_file(b"Sample PDF Content", "user_1/notes.pdf")
        self.assertTrue(storage.file_exists(saved_path))
        self.assertEqual(storage.retrieve_file(saved_path), b"Sample PDF Content")

        # Path traversal attacks MUST raise PermissionError
        with self.assertRaises(PermissionError):
            storage.save_file(b"Malicious", "../../outside.txt")

        with self.assertRaises(PermissionError):
            storage.retrieve_file("../../../etc/passwd")

if __name__ == '__main__':
    unittest.main()
