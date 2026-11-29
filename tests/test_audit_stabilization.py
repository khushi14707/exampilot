import os
import shutil
import tempfile
import unittest
import datetime
from unittest.mock import patch

from backend import create_app
from backend.adapters.database.sqlite_adapter import SQLiteDatabaseAdapter
from backend.services.planner_service import PlannerService
from backend.services.mastery_service import MasteryService
from backend.services.quiz_service import QuizService
from backend.routes.auth_routes import is_safe_redirect_url

class TestAuditStabilization(unittest.TestCase):
    """
    Stabilization & Audit Verification Suite:
    1. Open redirect protection & backend adapter validation
    2. Strict Study Planner capacity limits (1h, 2h, multi-subject, variable duration)
    3. No overloading or assigning tasks to full days
    4. Task regeneration preserving completed tasks and avoiding duplicates
    5. Completed tasks cannot be rescheduled or rebalanced
    6. Quiz scoring weighting with points & mastery 0-100 bounds
    7. No answer leakage in quiz taking
    8. Missing PYQ importance not fabricated
    """

    def setUp(self):
        self.temp_dir = tempfile.mkdtemp()
        self.db_path = os.path.join(self.temp_dir, "test_stabilization.db")
        self.db = SQLiteDatabaseAdapter(self.db_path)
        self.db.initialize_schema()

        self.mastery = MasteryService(self.db)
        self.planner = PlannerService(self.db, self.mastery)

        # Create student
        self.user = self.db.create_user({
            "full_name": "Audit Student",
            "email": "audit_student@exampilot.ai",
            "password_hash": "dummyhash",
            "education_level": "college",
            "study_hours_per_day": 2.0
        })
        self.user_id = self.user['id']

        # Create 2 subjects
        self.sub1 = self.db.create_subject(self.user_id, name="Database Systems", code="CS201")
        self.sub2 = self.db.create_subject(self.user_id, name="Operating Systems", code="CS202")

        # Create syllabus units & topics
        units1 = [{
            "unit_number": 1,
            "title": "Relational Theory",
            "topics": [
                {"title": "Normal Forms (1NF, 2NF, 3NF, BCNF)", "importance_score": 9.0},
                {"title": "Relational Algebra & Calculus", "importance_score": 8.0}
            ]
        }]
        self.db.create_or_replace_syllabus_units(self.sub1['id'], units1)

        units2 = [{
            "unit_number": 1,
            "title": "Process Scheduling",
            "topics": [
                {"title": "CPU Scheduling Algorithms", "importance_score": 8.5},
                {"title": "Deadlock Detection & Prevention", "importance_score": 9.0}
            ]
        }]
        self.db.create_or_replace_syllabus_units(self.sub2['id'], units2)

        tree1 = self.db.get_subject_syllabus_tree(self.sub1['id'])
        self.t1 = tree1[0]['topics'][0]
        self.t2 = tree1[0]['topics'][1]

        tree2 = self.db.get_subject_syllabus_tree(self.sub2['id'])
        self.t3 = tree2[0]['topics'][0]
        self.t4 = tree2[0]['topics'][1]

    def tearDown(self):
        shutil.rmtree(self.temp_dir, ignore_errors=True)

    # =========================================================================
    # Part 7: Security & Backend Adapter Validation
    # =========================================================================

    def test_open_redirect_protection(self):
        """Verify is_safe_redirect_url rejects protocol-relative and malicious redirect bypasses."""
        self.assertTrue(is_safe_redirect_url('/dashboard'))
        self.assertTrue(is_safe_redirect_url('/planner?tab=weekly'))
        self.assertTrue(is_safe_redirect_url('/notes/view/5'))

        # Must reject protocol-relative and external attacks
        self.assertFalse(is_safe_redirect_url('//evil.com'))
        self.assertFalse(is_safe_redirect_url('//evil.com/phish'))
        self.assertFalse(is_safe_redirect_url('/\\evil.com'))
        self.assertFalse(is_safe_redirect_url('https://evil.com'))
        self.assertFalse(is_safe_redirect_url('http://127.0.0.1:8000'))
        self.assertFalse(is_safe_redirect_url('javascript:alert(1)'))
        self.assertFalse(is_safe_redirect_url(''))
        self.assertFalse(is_safe_redirect_url(None))

    def test_backend_adapter_validation(self):
        """Verify create_app fails clearly when unsupported backend adapters are configured."""
        class UnsupportedDBConfig:
            TESTING = True
            SECRET_KEY = 'test'
            DATABASE_BACKEND = 'cloudant'
            DATABASE_PATH = self.db_path
            UPLOAD_FOLDER = self.temp_dir
            VECTOR_STORE_PATH = os.path.join(self.temp_dir, 'vs')

        with self.assertRaises(ValueError) as ctx:
            create_app(UnsupportedDBConfig)
        self.assertIn("Unsupported DATABASE_BACKEND 'cloudant'", str(ctx.exception))

    # =========================================================================
    # Part 2: Study Planner Capacity & Constraints
    # =========================================================================

    def test_daily_target_capacity_1_hour(self):
        """
        Verify that with a 1.0 hour target (60 mins), no day ever exceeds 60 minutes.
        A 45-min task and a 30-min task must NOT be forced into the same day.
        """
        exam_date = (datetime.date.today() + datetime.timedelta(days=7)).isoformat()
        plan = self.planner.create_study_plan(
            user_id=self.user_id,
            subject_id=self.sub1['id'],
            scope_type='single_subject',
            title="1-Hour Strict Capacity Plan",
            exam_date=exam_date,
            daily_hours=1.0,  # 60 mins max
            plan_strategy='balanced'
        )

        tasks = plan['tasks']
        # Group tasks by scheduled date
        date_load = {}
        for t in tasks:
            d = t['scheduled_date']
            date_load[d] = date_load.get(d, 0) + int(t['allocated_minutes'])

        for d, total_mins in date_load.items():
            self.assertLessEqual(
                total_mins, 60,
                f"Date {d} exceeded 1-hour target: {total_mins} mins scheduled!"
            )

    def test_daily_target_capacity_2_hours(self):
        """Verify that with a 2.0 hour target (120 mins), no day ever exceeds 120 minutes."""
        exam_date = (datetime.date.today() + datetime.timedelta(days=10)).isoformat()
        plan = self.planner.create_study_plan(
            user_id=self.user_id,
            scope_type='all_subjects',
            title="2-Hour Comprehensive Plan",
            exam_date=exam_date,
            daily_hours=2.0,  # 120 mins max
            plan_strategy='spaced_repetition'
        )

        tasks = plan['tasks']
        date_load = {}
        for t in tasks:
            d = t['scheduled_date']
            date_load[d] = date_load.get(d, 0) + int(t['allocated_minutes'])

        for d, total_mins in date_load.items():
            self.assertLessEqual(
                total_mins, 120,
                f"Date {d} exceeded 2-hour target: {total_mins} mins scheduled!"
            )

    def test_no_capacity_overflow_when_days_are_full(self):
        """
        If exam is only 2 days away and candidate topics exceed 2 days' capacity,
        excess tasks must NOT overflow full days. They must be tracked as unscheduled.
        """
        exam_date = (datetime.date.today() + datetime.timedelta(days=2)).isoformat()
        plan = self.planner.create_study_plan(
            user_id=self.user_id,
            scope_type='all_subjects',
            title="Tight Capacity Crunch",
            exam_date=exam_date,
            daily_hours=1.0,  # Only 60 mins per day!
            plan_strategy='balanced'
        )

        tasks = plan['tasks']
        date_load = {}
        for t in tasks:
            d = t['scheduled_date']
            date_load[d] = date_load.get(d, 0) + int(t['allocated_minutes'])

        for d, total_mins in date_load.items():
            self.assertLessEqual(total_mins, 60)

        # Unscheduled tasks tracked honestly without silent discard
        self.assertIn('unscheduled_tasks', plan)
        self.assertGreater(plan['unscheduled_count'], 0)

    def test_completed_tasks_cannot_be_rescheduled(self):
        """Verify completed tasks cannot have their date altered or be moved."""
        exam_date = (datetime.date.today() + datetime.timedelta(days=10)).isoformat()
        plan = self.planner.create_study_plan(
            user_id=self.user_id,
            subject_id=self.sub1['id'],
            scope_type='single_subject',
            exam_date=exam_date,
            daily_hours=2.0
        )

        task = plan['tasks'][0]
        # Complete task
        self.planner.toggle_task_completion(task['id'], self.user_id, is_completed=True)

        tomorrow = (datetime.date.today() + datetime.timedelta(days=1)).isoformat()
        # Attempt to reschedule completed task
        with self.assertRaises(ValueError):
            self.planner.reschedule_task(task['id'], self.user_id, tomorrow)

    def test_missed_tasks_rebalancing_respects_capacity(self):
        """Verify catch-up rebalancing never assigns tasks beyond daily minutes limit."""
        exam_date = (datetime.date.today() + datetime.timedelta(days=4)).isoformat()
        plan = self.planner.create_study_plan(
            user_id=self.user_id,
            subject_id=self.sub1['id'],
            scope_type='single_subject',
            exam_date=exam_date,
            daily_hours=1.0  # 60 mins max
        )

        tasks = plan['tasks']
        # Backdate 2 tasks into the past
        past_date = (datetime.date.today() - datetime.timedelta(days=2)).isoformat()
        self.db.reschedule_study_task(tasks[0]['id'], self.user_id, past_date)
        self.db.reschedule_study_task(tasks[1]['id'], self.user_id, past_date)

        # Rebalance
        res = self.planner.rebalance_missed_tasks(self.user_id, plan['id'])
        self.assertIn(res['status'], ('rebalanced', 'capacity_limit'))

        # Verify no upcoming date exceeds 60 mins
        all_user_tasks = self.db.get_user_tasks(self.user_id, start_date=datetime.date.today().isoformat(), plan_id=plan['id'])
        date_load = {}
        for t in all_user_tasks:
            d = t['scheduled_date']
            date_load[d] = date_load.get(d, 0) + int(t['allocated_minutes'])

        for d, total_mins in date_load.items():
            self.assertLessEqual(total_mins, 60)

    def test_plan_regeneration_preserves_completed_and_avoids_duplicates(self):
        """Verify plan regeneration keeps completed history and generates no duplicate tasks."""
        exam_date = (datetime.date.today() + datetime.timedelta(days=14)).isoformat()
        plan = self.planner.create_study_plan(
            user_id=self.user_id,
            subject_id=self.sub1['id'],
            scope_type='single_subject',
            exam_date=exam_date,
            daily_hours=2.0
        )

        first_task = plan['tasks'][0]
        self.planner.toggle_task_completion(first_task['id'], self.user_id, is_completed=True)

        # Regenerate plan
        regen = self.planner.regenerate_study_plan(self.user_id, plan['id'], daily_hours=3.0)
        regen_tasks = regen['tasks']

        # Completed task must still be present and marked completed
        completed_in_regen = [t for t in regen_tasks if t['id'] == first_task['id']]
        self.assertEqual(len(completed_in_regen), 1)
        self.assertTrue(completed_in_regen[0]['is_completed'])

        # No duplicate tasks for the completed item
        matches = [t for t in regen_tasks if t['topic_id'] == first_task['topic_id'] and t['task_type'] == first_task['task_type'] and t.get('interval_day', 0) == first_task.get('interval_day', 0)]
        self.assertEqual(len(matches), 1)

    # =========================================================================
    # Part 3: Quiz & Mastery Rules
    # =========================================================================

    def test_quiz_answer_no_leakage_and_points_weighting(self):
        """Verify correct answers are stripped before submission and score is weighted by points."""
        quiz_rec = self.db.create_quiz({
            "user_id": self.user_id,
            "subject_id": self.sub1['id'],
            "topic_id": self.t1['id'],
            "title": "Confidential Assessment",
            "quiz_type": "mcq",
            "total_questions": 2,
            "difficulty": "medium",
            "language": "en"
        })

        questions = [
            {
                "question_type": "mcq",
                "question_text": "What is 1NF?",
                "option_a": "Atomic values",
                "option_b": "No partial dependency",
                "option_c": "No transitive dependency",
                "option_d": "All of the above",
                "correct_answer": "A",
                "model_answer": "1NF requires atomic values.",
                "evaluation_rubric": "Option A is correct.",
                "points": 2.0
            },
            {
                "question_type": "true_false",
                "question_text": "BCNF is strictly stronger than 3NF.",
                "option_a": "True",
                "option_b": "False",
                "correct_answer": "True",
                "model_answer": "BCNF eliminates all transitive and functional anomalies.",
                "evaluation_rubric": "True is correct.",
                "points": 3.0
            }
        ]
        self.db.save_quiz_questions(quiz_rec['id'], questions)

        # 1. Retrieve quiz for taking -> verify NO correct answer, model answer, or rubric leaked
        taking_quiz = self.db.get_quiz_for_taking(quiz_rec['id'], self.user_id)
        self.assertIsNotNone(taking_quiz)
        for q in taking_quiz['questions']:
            self.assertNotIn('correct_answer', q)
            self.assertNotIn('model_answer', q)
            self.assertNotIn('evaluation_rubric', q)

        # 2. Submit quiz via QuizService with points weighting
        quiz_service = QuizService(self.db, ai_adapter=None, mastery_service=self.mastery)
        # Answer Q1 correct (2.0 pts), Q2 incorrect (0.0 pts)
        # Total possible = 5.0 pts, Score = 2.0 pts -> Percentage = 40.0%
        q1_id = taking_quiz['questions'][0]['id']
        q2_id = taking_quiz['questions'][1]['id']
        sub_resp = {
            str(q1_id): "A",
            str(q2_id): "False"
        }
        res = quiz_service.submit_quiz(quiz_rec['id'], self.user_id, submission=sub_resp)
        self.assertEqual(res['score'], 2.0)
        self.assertEqual(res['total_possible'], 5.0)
        self.assertEqual(res['percentage'], 40.0)

        # Topic mastery bounded between 0 and 100
        tm = self.db.get_topic_mastery(self.user_id, self.t1['id'])
        self.assertIsNotNone(tm)
        self.assertGreaterEqual(tm['mastery_score'], 0.0)
        self.assertLessEqual(tm['mastery_score'], 100.0)

    def test_missing_pyq_importance_not_fabricated(self):
        """Verify topics without PYQ data do not fabricate a fake 50% importance score."""
        weak_list = self.mastery.get_weak_topics_radar(self.user_id, self.sub1['id'])
        for w in weak_list:
            if not w.get('has_pyq_data'):
                # Must not claim high PYQ exam importance
                self.assertNotIn("Frequently tested in previous exams", w.get('reason', ''))

if __name__ == '__main__':
    unittest.main()
