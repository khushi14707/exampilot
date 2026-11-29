import os
import io
import json
import shutil
import tempfile
import unittest
from datetime import date, timedelta
from unittest.mock import patch, MagicMock

from backend import create_app
from config import get_config

class TestPhase5QuizMasteryPlanner(unittest.TestCase):
    """
    Comprehensive test suite for Phase 5:
    1. Smart Quiz System (Generation across types, difficulties, languages)
    2. Anti-leakage of quiz answers before submission
    3. Server-side Quiz Evaluation (MCQ, True/False, Short Answer, Descriptive)
    4. Topic Mastery Calculation formula (0.7*old + 0.3*result, initial assessment, self-assessment)
    5. Mastery categories (Needs Improvement, Weak, Developing, Strong)
    6. Weak Topic Identification & Priority formula (importance * (1 - mastery/100))
    7. Unassessed syllabus topics tracking
    8. Personalised Adaptive Study Planner (Constraints, distribution, task generation)
    9. Study task completion toggle and rescheduling
    10. Genuine Progress Analytics metrics and Chart.js feeds
    11. Strict Multi-Student Security and Isolation
    """

    def setUp(self):
        self.temp_dir = tempfile.mkdtemp()
        self.db_path = os.path.join(self.temp_dir, 'test_phase5.db')
        self.upload_dir = os.path.join(self.temp_dir, 'uploads')
        self.vector_dir = os.path.join(self.temp_dir, 'vectors')
        os.makedirs(self.upload_dir, exist_ok=True)
        os.makedirs(self.vector_dir, exist_ok=True)

        class TestConfig:
            TESTING = True
            SECRET_KEY = 'test_secret_key_phase5'
            WTF_CSRF_ENABLED = False
            DATABASE_PATH = self.db_path
            DATABASE_BACKEND = 'sqlite'
            UPLOAD_FOLDER = self.upload_dir
            VECTOR_STORE_PATH = self.vector_dir
            YOUTUBE_API_KEY = ''

        self.app = create_app(TestConfig)
        self.client = self.app.test_client()

        # Seed Student A
        with self.app.app_context():
            auth = self.app.auth_service
            _, user_a, _ = auth.register({
                "email": "student_a@exampilot.test",
                "password": "Password123!",
                "full_name": "Student Alpha",
                "education_level": "college",
                "degree_course": "B.Tech",
                "branch": "Computer Science",
                "learning_level": "intermediate",
                "notes_style": "exam_oriented",
                "content_language": "en",
                "study_hours_per_day": 2.5,
                "target_exam_date": "2026-12-31"
            })
            self.user_a_id = user_a.id

            # Seed Student B
            _, user_b, _ = auth.register({
                "email": "student_b@exampilot.test",
                "password": "Password123!",
                "full_name": "Student Beta",
                "education_level": "school",
                "school_class": "12",
                "board": "CBSE",
                "branch": "Science",
                "learning_level": "beginner",
                "notes_style": "concept_oriented",
                "content_language": "hinglish",
                "study_hours_per_day": 1.5,
                "target_exam_date": "2026-12-15"
            })
            self.user_b_id = user_b.id

            # Seed Subject for Student A
            sub_a = self.app.subject_service.create_subject(
                user_id=self.user_a_id,
                name="Database Management Systems",
                code="CS301",
                description="Relational database concepts and SQL",
                target_score=85
            )
            self.sub_a_id = sub_a['id']

            # Seed Syllabus Units and Topics for Student A
            units_data = [
                {
                    "unit_number": 1,
                    "title": "Relational Model & Architecture",
                    "topics": [
                        {"title": "Relational Data Model", "importance_score": 8.5},
                        {"title": "Keys and Constraints", "importance_score": 9.0}
                    ]
                },
                {
                    "unit_number": 2,
                    "title": "Transaction Management",
                    "topics": [
                        {"title": "ACID Properties", "importance_score": 9.5},
                        {"title": "Concurrency Control Protocols", "importance_score": 7.0}
                    ]
                }
            ]
            created_units = self.app.db_adapter.create_or_replace_syllabus_units(self.sub_a_id, units_data)
            self.unit_1_id = created_units[0]['id']
            self.unit_2_id = created_units[1]['id']

            tree = self.app.db_adapter.get_subject_syllabus_tree(self.sub_a_id)
            topics = []
            for u in tree:
                topics.extend(u.get('topics', []))
            self.topic_acid_id = next(t['id'] for t in topics if t['title'] == 'ACID Properties')
            self.topic_relational_id = next(t['id'] for t in topics if t['title'] == 'Relational Data Model')
            self.topic_keys_id = next(t['id'] for t in topics if t['title'] == 'Keys and Constraints')

    def tearDown(self):
        shutil.rmtree(self.temp_dir, ignore_errors=True)

    def _login(self, email="student_a@exampilot.test", password="Password123!"):
        return self.client.post('/auth/login', data={
            'email': email,
            'password': password
        }, follow_redirects=True)

    # -------------------------------------------------------------------------
    # 1. Smart Quiz Generation & Anti-Leakage
    # -------------------------------------------------------------------------
    def test_quiz_generation_and_anti_leakage(self):
        """Verify quiz creation generates questions and get_quiz_for_taking strips answers."""
        with self.app.app_context():
            quiz = self.app.quiz_service.create_and_generate_quiz(
                user_id=self.user_a_id,
                subject_id=self.sub_a_id,
                unit_id=self.unit_2_id,
                topic_id=self.topic_acid_id,
                title="ACID Mastery Quiz",
                difficulty="medium",
                language="en",
                num_questions=4,
                question_type="all",
                time_limit_mins=10
            )

            self.assertIsNotNone(quiz)
            self.assertEqual(quiz['subject_id'], self.sub_a_id)
            self.assertEqual(quiz['difficulty'], 'medium')
            self.assertGreaterEqual(len(quiz['questions']), 3)

            # Test Anti-Leakage: correct_answer, model_answer, explanation MUST be stripped
            quiz_for_taking = self.app.quiz_service.get_quiz_for_taking(quiz['id'], self.user_a_id)
            self.assertIsNotNone(quiz_for_taking)
            for q in quiz_for_taking['questions']:
                self.assertNotIn('correct_answer', q, "Anti-leakage failed: correct_answer exposed to student!")
                self.assertNotIn('model_answer', q, "Anti-leakage failed: model_answer exposed to student!")
                self.assertNotIn('evaluation_rubric', q, "Anti-leakage failed: evaluation_rubric exposed to student!")
                self.assertNotIn('explanation', q, "Anti-leakage failed: explanation exposed to student!")

    # -------------------------------------------------------------------------
    # 2. Server-side Quiz Evaluation & Scoring
    # -------------------------------------------------------------------------
    def test_server_side_quiz_submission_and_evaluation(self):
        """Verify answers are graded server-side with MCQ, True/False and Short Answer logic."""
        with self.app.app_context():
            # Create a quiz manually with known questions
            quiz = self.app.db_adapter.create_quiz(
                user_id=self.user_a_id,
                subject_id=self.sub_a_id,
                title="Diagnostic Test 1",
                difficulty="medium",
                language="en",
                unit_id=self.unit_2_id,
                topic_id=self.topic_acid_id
            )

            test_questions = [
                {
                    "question_text": "What does 'A' in ACID stand for?",
                    "question_type": "mcq",
                    "options": ["Atomicity", "Accuracy", "Abstraction", "Access"],
                    "correct_answer": "Atomicity",
                    "model_answer": "Atomicity ensures all operations succeed or none do.",
                    "explanation": "Atomicity means all-or-nothing.",
                    "points": 1,
                    "difficulty": "medium",
                    "topic_id": self.topic_acid_id
                },
                {
                    "question_text": "Isolation ensures concurrent transactions do not interfere with each other.",
                    "question_type": "true_false",
                    "options": ["True", "False"],
                    "correct_answer": "True",
                    "model_answer": "True",
                    "explanation": "Isolation prevents concurrency anomalies.",
                    "points": 1,
                    "difficulty": "medium",
                    "topic_id": self.topic_acid_id
                },
                {
                    "question_text": "Define Durability in database transactions.",
                    "question_type": "short_answer",
                    "options": None,
                    "correct_answer": "Durability guarantees that once a transaction has been committed, it will remain committed even in the event of a system crash.",
                    "model_answer": "Durability guarantees committed transaction updates persist permanently across crashes.",
                    "explanation": "Write-ahead logging ensures durability.",
                    "points": 2,
                    "difficulty": "medium",
                    "topic_id": self.topic_acid_id
                }
            ]
            self.app.db_adapter.save_quiz_questions(quiz['id'], test_questions)
            quiz_with_qs = self.app.db_adapter.get_quiz_by_id(quiz['id'], self.user_a_id)
            saved_qs = quiz_with_qs.get('questions', [])
            self.assertEqual(len(saved_qs), 3)

            q_mcq_id = saved_qs[0]['id']
            q_tf_id = saved_qs[1]['id']
            q_short_id = saved_qs[2]['id']

            # Student answers: Q1 correct, Q2 incorrect, Q3 good conceptual answer
            responses = {
                str(q_mcq_id): "Atomicity",
                str(q_tf_id): "False",
                str(q_short_id): "Durability means that once a transaction commits, the changes persist permanently in storage even if the system crashes."
            }

            attempt = self.app.quiz_service.submit_quiz(
                quiz_id=quiz['id'],
                user_id=self.user_a_id,
                responses=responses,
                time_spent_seconds=120
            )

            self.assertIsNotNone(attempt)
            self.assertEqual(attempt['total_possible'], 4)
            # MCQ (1.0) + TF (0) + Short (~1.38) = ~2.38
            self.assertGreaterEqual(attempt['score'], 2.0)
            self.assertGreaterEqual(attempt['percentage'], 50.0)

            # Check attempt review
            review = self.app.quiz_service.get_attempt_review(attempt['id'], self.user_a_id)
            self.assertIsNotNone(review)
            self.assertEqual(len(review['responses']), 3)

            # Model answers and explanations must now be visible in review
            first_resp = review['responses'][0]
            self.assertTrue(first_resp['is_correct'])
            self.assertEqual(first_resp['correct_answer'], 'Atomicity')
            self.assertIn('all-or-nothing', first_resp['explanation'])

    # -------------------------------------------------------------------------
    # 3. Dynamic Topic Mastery Formula & Categorization
    # -------------------------------------------------------------------------
    def test_topic_mastery_formula_and_self_assessment(self):
        """
        Verify formula: new_mastery = 0.7 * old_mastery + 0.3 * result
        And self-assessment: know_it=100, partial=50, dont_know=0
        """
        with self.app.app_context():
            mastery_service = self.app.mastery_service

            # First assessment on topic_keys_id: Initial assessment initializes directly
            m1 = mastery_service.update_mastery(self.user_a_id, self.topic_keys_id, 80.0)
            self.assertEqual(m1['mastery_score'], 80.0)
            self.assertFalse(m1['is_weak_topic'])

            # Second assessment: result = 40.0
            # Expected = 0.7 * 80.0 + 0.3 * 40.0 = 56.0 + 12.0 = 68.0
            m2 = mastery_service.update_mastery(self.user_a_id, self.topic_keys_id, 40.0)
            self.assertAlmostEqual(m2['mastery_score'], 68.0, places=1)
            self.assertFalse(m2['is_weak_topic'])

            # Third assessment: result = 20.0
            # Expected = 0.7 * 68.0 + 0.3 * 20.0 = 47.6 + 6.0 = 53.6 (<60 => weak topic!)
            m3 = mastery_service.update_mastery(self.user_a_id, self.topic_keys_id, 20.0)
            self.assertAlmostEqual(m3['mastery_score'], 53.6, places=1)
            self.assertTrue(m3['is_weak_topic'])

            # Test self-assessment mapping
            # 'know_it' on topic_acid_id => 100.0
            sa_know = mastery_service.record_self_assessment(self.user_a_id, self.topic_acid_id, 'know_it')
            self.assertEqual(sa_know['mastery_score'], 100.0)
            self.assertFalse(sa_know['is_weak_topic'])

            # 'dont_know' on topic_relational_id => 0.0 => weak topic
            sa_dont = mastery_service.record_self_assessment(self.user_a_id, self.topic_relational_id, 'dont_know')
            self.assertEqual(sa_dont['mastery_score'], 0.0)
            self.assertTrue(sa_dont['is_weak_topic'])

            # Verify categories
            self.assertEqual(mastery_service._get_mastery_category(35.0), "Needs Improvement")
            self.assertEqual(mastery_service._get_mastery_category(45.0), "Weak")
            self.assertEqual(mastery_service._get_mastery_category(65.0), "Developing")
            self.assertEqual(mastery_service._get_mastery_category(85.0), "Strong")

    # -------------------------------------------------------------------------
    # 4. Weak Topic Identification & Priority Score Formula
    # -------------------------------------------------------------------------
    def test_weak_topics_priority_radar(self):
        """
        Verify: priority_score = importance_score * (1 - mastery_score / 100)
        And topics with higher vulnerability and higher exam yield rank first.
        """
        with self.app.app_context():
            mastery_service = self.app.mastery_service

            # ACID Properties: importance = 9.5, set mastery to 30%
            # priority = 9.5 * (1 - 0.30) = 9.5 * 0.70 = 6.65 (scaled to 66.5)
            mastery_service.update_mastery(self.user_a_id, self.topic_acid_id, 30.0)

            # Keys and Constraints: importance = 9.0, set mastery to 50%
            # priority = 9.0 * (1 - 0.50) = 9.0 * 0.50 = 4.5 (scaled to 45.0)
            mastery_service.update_mastery(self.user_a_id, self.topic_keys_id, 50.0)

            # Relational Model: importance = 8.5, set mastery to 90%
            # priority = 8.5 * (1 - 0.90) = 0.85 (scaled to 8.5, not weak topic because mastery >= 60%)
            mastery_service.update_mastery(self.user_a_id, self.topic_relational_id, 90.0)

            weak_radar = mastery_service.get_weak_topics_radar(self.user_a_id, self.sub_a_id)
            self.assertGreaterEqual(len(weak_radar), 2)

            # First weak topic must be ACID Properties due to highest priority score
            top_weak = weak_radar[0]
            self.assertEqual(top_weak['topic_title'], 'ACID Properties')
            self.assertGreater(top_weak['priority_score'], weak_radar[1]['priority_score'])
            self.assertIn("Remediation recommended", top_weak['recommendation_reason'])

            # Unassessed topics check
            unassessed = mastery_service.get_unassessed_syllabus_topics(self.user_a_id, self.sub_a_id)
            # Concurrency Control was never assessed
            unassessed_titles = [u['title'] for u in unassessed]
            self.assertIn('Concurrency Control Protocols', unassessed_titles)

    # -------------------------------------------------------------------------
    # 5. Personalised Study Planner & Daily Constraints
    # -------------------------------------------------------------------------
    def test_adaptive_study_planner_generation_and_tasks(self):
        """Verify plan generates tasks distributed across days respecting daily study hours."""
        with self.app.app_context():
            planner_service = self.app.planner_service

            # Target exam in 7 days
            exam_target = (date.today() + timedelta(days=7)).strftime('%Y-%m-%d')
            plan = planner_service.create_study_plan(
                user_id=self.user_a_id,
                subject_id=self.sub_a_id,
                scope_type='single_subject',
                title="Sprint to Midterms",
                exam_date=exam_target,
                daily_hours=2.0,  # 120 minutes/day max
                study_days=['Monday', 'Tuesday', 'Wednesday', 'Thursday', 'Friday', 'Saturday', 'Sunday']
            )

            self.assertIsNotNone(plan)
            self.assertGreater(len(plan['tasks']), 0)

            # Check daily duration limits: no day should exceed 2.0 hours (120 mins)
            day_durations = {}
            for t in plan['tasks']:
                d = t['scheduled_date']
                day_durations[d] = day_durations.get(d, 0) + t['estimated_minutes']

            for d, total_mins in day_durations.items():
                self.assertLessEqual(total_mins, 120, f"Day {d} exceeded daily limit with {total_mins} mins!")

            # Verify task completion toggle
            task_1 = plan['tasks'][0]
            self.assertFalse(task_1['is_completed'])
            updated_task = planner_service.toggle_task_completion(task_1['id'], self.user_a_id)
            self.assertTrue(updated_task['is_completed'])

            # Verify rescheduling an uncompleted task
            task_2 = plan['tasks'][1]
            new_date = (date.today() + timedelta(days=5)).strftime('%Y-%m-%d')
            rescheduled = planner_service.reschedule_task(task_2['id'], self.user_a_id, new_date)
            self.assertEqual(rescheduled['scheduled_date'], new_date)

            # Verify plan details
            details = planner_service.get_plan_details(plan['id'], self.user_a_id)
            self.assertEqual(details['completed_tasks'], 1)
            self.assertGreater(details['completion_percentage'], 0)

    # -------------------------------------------------------------------------
    # 6. Genuine Progress Analytics Metrics & Feeds
    # -------------------------------------------------------------------------
    def test_analytics_kpi_and_chart_data(self):
        """Verify genuine database-driven analytics metrics with no mock numbers."""
        with self.app.app_context():
            # Setup a quiz attempt
            quiz = self.app.db_adapter.create_quiz(
                user_id=self.user_a_id,
                subject_id=self.sub_a_id,
                title="Analytics Verification Quiz",
                difficulty="easy",
                language="en"
            )
            self.app.db_adapter.create_quiz_attempt(
                quiz_id=quiz['id'],
                user_id=self.user_a_id,
                score=9.0,
                total_possible=10.0,
                percentage=90.0,
                time_spent_seconds=300
            )

            metrics = self.app.db_adapter.get_user_analytics_metrics(self.user_a_id)
            self.assertGreaterEqual(metrics['total_quizzes'], 1)
            self.assertEqual(metrics['avg_quiz_score'], 90.0)

            # Trend chart data
            trend = self.app.db_adapter.get_quiz_score_trend(self.user_a_id)
            self.assertGreaterEqual(len(trend), 1)
            self.assertEqual(trend[0]['percentage'], 90.0)

            # Radar chart data
            radar = self.app.db_adapter.get_mastery_radar_data(self.user_a_id)
            self.assertIn('labels', radar)
            self.assertIn('scores', radar)

    # -------------------------------------------------------------------------
    # 7. Student Ownership Isolation & Security
    # -------------------------------------------------------------------------
    def test_student_isolation_and_security(self):
        """Ensure Student B cannot view or submit Student A's quizzes or study plans."""
        with self.app.app_context():
            # Create a quiz for Student A
            quiz_a = self.app.db_adapter.create_quiz(
                user_id=self.user_a_id,
                subject_id=self.sub_a_id,
                title="Student A Confidential Quiz"
            )

            # Student B attempts to fetch quiz for taking
            taking_b = self.app.quiz_service.get_quiz_for_taking(quiz_a['id'], self.user_b_id)
            self.assertIsNone(taking_b, "Security violation: Student B accessed Student A's quiz!")

            # Student B attempts to submit Student A's quiz
            with self.assertRaises(PermissionError):
                self.app.quiz_service.submit_quiz(quiz_a['id'], self.user_b_id, {})

            # Create a study plan for Student A
            exam_target = (date.today() + timedelta(days=10)).strftime('%Y-%m-%d')
            plan_a = self.app.planner_service.create_study_plan(
                user_id=self.user_a_id,
                subject_id=self.sub_a_id,
                scope_type='single_subject',
                title="Student A Private Plan",
                exam_date=exam_target
            )
            task_a = plan_a['tasks'][0]

            # Student B attempts to toggle task completion
            with self.assertRaises(PermissionError):
                self.app.planner_service.toggle_task_completion(task_a['id'], self.user_b_id)

            # Student B attempts to reschedule task
            with self.assertRaises(PermissionError):
                self.app.planner_service.reschedule_task(task_a['id'], self.user_b_id, "2026-12-01")

    # -------------------------------------------------------------------------
    # 8. Web Route Integration Tests
    # -------------------------------------------------------------------------
    def test_web_routes_render_and_operate(self):
        """Verify web routes render templates with correct HTTP 200 responses."""
        self._login(email="student_a@exampilot.test", password="Password123!")

        # 1. /quiz index
        resp = self.client.get('/quiz')
        self.assertEqual(resp.status_code, 200)
        self.assertIn(b"Smart Practice", resp.data)

        # 2. /quiz/create
        resp = self.client.get('/quiz/create')
        self.assertEqual(resp.status_code, 200)
        self.assertIn(b"Create Smart Quiz", resp.data)

        # 3. /weak-topics
        resp = self.client.get('/weak-topics')
        self.assertEqual(resp.status_code, 200)
        self.assertIn(b"Weak Topics Radar", resp.data)

        # 4. /planner
        resp = self.client.get('/planner')
        self.assertEqual(resp.status_code, 200)
        self.assertIn(b"Adaptive Personalised Study Planner", resp.data)

        # 5. /planner/create
        resp = self.client.get('/planner/create')
        self.assertEqual(resp.status_code, 200)
        self.assertIn(b"Create Personalised Study Plan", resp.data)

        # 6. /analytics
        resp = self.client.get('/analytics')
        self.assertEqual(resp.status_code, 200)
        self.assertIn(b"Academic Progress", resp.data)

        # 7. /quiz/history
        resp = self.client.get('/quiz/history')
        self.assertEqual(resp.status_code, 200)
        self.assertIn(b"Quiz Attempt History", resp.data)

if __name__ == '__main__':
    unittest.main()
