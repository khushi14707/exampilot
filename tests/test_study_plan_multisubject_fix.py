"""
Tests for Study Plan Generation: Single-Subject, All-Subjects Comprehensive Scope,
Cross-Subject Task Distribution, Validation, and Database Constraint Integrity.
"""
import unittest
import tempfile
import shutil
import os
import datetime
from datetime import date, timedelta
from backend import create_app

class TestStudyPlanMultiSubjectFix(unittest.TestCase):
    def setUp(self):
        self.temp_dir = tempfile.mkdtemp()
        self.db_path = os.path.join(self.temp_dir, 'test_planner_fix.db')
        self.upload_dir = os.path.join(self.temp_dir, 'uploads')
        self.vector_dir = os.path.join(self.temp_dir, 'vectors')
        os.makedirs(self.upload_dir, exist_ok=True)
        os.makedirs(self.vector_dir, exist_ok=True)

        class TestConfig:
            TESTING = True
            SECRET_KEY = 'test_secret_key_planner_fix'
            WTF_CSRF_ENABLED = False
            DATABASE_PATH = self.db_path
            DATABASE_BACKEND = 'sqlite'
            UPLOAD_FOLDER = self.upload_dir
            VECTOR_STORE_PATH = self.vector_dir
            YOUTUBE_API_KEY = ''

        self.app = create_app(TestConfig)
        self.client = self.app.test_client()

        with self.app.app_context():
            auth = self.app.auth_service
            _, user_a, _ = auth.register({
                "email": "student_a@exampilot.test",
                "password": "Password123!",
                "full_name": "Student A",
                "education_level": "college",
                "study_hours_per_day": 3.0
            })
            self.user_a_id = user_a.id

            _, user_b, _ = auth.register({
                "email": "student_b@exampilot.test",
                "password": "Password123!",
                "full_name": "Student B",
                "education_level": "college"
            })
            self.user_b_id = user_b.id

            # Enroll Student A in Subject 1: DBMS
            self.sub_dbms = self.app.db_adapter.create_subject(
                self.user_a_id,
                name='Database Management Systems',
                code='CS301'
            )
            self.sub_dbms_id = self.sub_dbms['id']

            # Enroll Student A in Subject 2: OS
            self.sub_os = self.app.db_adapter.create_subject(
                self.user_a_id,
                name='Operating Systems',
                code='CS302'
            )
            self.sub_os_id = self.sub_os['id']

            # Add syllabus units and topics for DBMS
            dbms_units = self.app.db_adapter.create_or_replace_syllabus_units(self.sub_dbms_id, [
                {
                    "unit_number": 1,
                    "title": "Relational Models",
                    "topics": [
                        {"title": "Relational Algebra", "importance_score": 8.0},
                        {"title": "SQL Queries & Views", "importance_score": 9.0}
                    ]
                },
                {
                    "unit_number": 2,
                    "title": "Transactions",
                    "topics": [
                        {"title": "ACID Properties", "importance_score": 9.5}
                    ]
                }
            ])

            # Add syllabus units and topics for OS
            os_units = self.app.db_adapter.create_or_replace_syllabus_units(self.sub_os_id, [
                {
                    "unit_number": 1,
                    "title": "Process Management",
                    "topics": [
                        {"title": "Process Scheduling Algorithms", "importance_score": 8.5},
                        {"title": "Deadlock Avoidance & Bankers Algorithm", "importance_score": 9.0}
                    ]
                },
                {
                    "unit_number": 2,
                    "title": "Memory Management",
                    "topics": [
                        {"title": "Virtual Memory and Paging", "importance_score": 9.2}
                    ]
                }
            ])

    def tearDown(self):
        shutil.rmtree(self.temp_dir, ignore_errors=True)

    def _login(self, email="student_a@exampilot.test", password="Password123!"):
        return self.client.post('/auth/login', data={
            'email': email,
            'password': password
        }, follow_redirects=True)

    def test_single_subject_plan_creation(self):
        """Verify single-subject plan saves subject_id and schedules topics for that subject only."""
        with self.app.app_context():
            exam_target = (date.today() + timedelta(days=14)).strftime('%Y-%m-%d')
            plan = self.app.planner_service.create_study_plan(
                user_id=self.user_a_id,
                subject_id=self.sub_dbms_id,
                scope_type='single_subject',
                title="DBMS Target Sprint",
                exam_date=exam_target,
                daily_hours=2.0
            )

            self.assertIsNotNone(plan)
            self.assertEqual(plan['subject_id'], self.sub_dbms_id)
            self.assertEqual(plan['scope_type'], 'single_subject')
            self.assertEqual(plan['subject_name'], 'Database Management Systems')
            self.assertGreater(len(plan['tasks']), 0)

            # All tasks must belong to DBMS
            for t in plan['tasks']:
                self.assertEqual(t['subject_id'], self.sub_dbms_id)
                self.assertIn("Database Management Systems", t['notes'] or t['subject_name'] or t['title'])

    def test_all_subjects_comprehensive_plan_creation_and_distribution(self):
        """Verify All Subjects plan succeeds with subject_id=NULL and distributes tasks across subjects."""
        with self.app.app_context():
            exam_target = (date.today() + timedelta(days=20)).strftime('%Y-%m-%d')
            plan = self.app.planner_service.create_study_plan(
                user_id=self.user_a_id,
                subject_id=None,
                scope_type='all_subjects',
                title="Comprehensive Multidisciplinary Sprint",
                exam_date=exam_target,
                daily_hours=3.0
            )

            self.assertIsNotNone(plan)
            # Subject_id must be NULL on comprehensive plan record
            self.assertIsNone(plan['subject_id'])
            self.assertEqual(plan['scope_type'], 'all_subjects')
            self.assertGreater(len(plan['tasks']), 0)

            # Check tasks across subjects: each task must retain its subject association
            task_subject_ids = {t['subject_id'] for t in plan['tasks']}
            self.assertIn(self.sub_dbms_id, task_subject_ids, "Comprehensive plan missing DBMS tasks")
            self.assertIn(self.sub_os_id, task_subject_ids, "Comprehensive plan missing OS tasks")

            for t in plan['tasks']:
                self.assertIsNotNone(t['subject_id'], "Task subject_id must never be NULL!")
                self.assertIn(t['subject_id'], [self.sub_dbms_id, self.sub_os_id])
                self.assertTrue(len(t['subject_name']) > 0, "Task subject_name must be populated")

            # Check details view
            details = self.app.planner_service.get_plan_details(plan['id'], self.user_a_id)
            self.assertIsNotNone(details)
            self.assertIsNone(details['subject_id'])
            self.assertEqual(details['scope_type'], 'all_subjects')

    def test_rejection_of_invalid_subject_ids(self):
        """Verify invalid subject IDs are rejected and NEVER silently converted to All Subjects."""
        with self.app.app_context():
            exam_target = (date.today() + timedelta(days=14)).strftime('%Y-%m-%d')

            # 1. Non-existent subject ID
            with self.assertRaises(PermissionError):
                self.app.planner_service.create_study_plan(
                    user_id=self.user_a_id,
                    subject_id=999999,
                    scope_type='single_subject',
                    exam_date=exam_target
                )

            # 2. Negative subject ID
            with self.assertRaises(ValueError):
                self.app.planner_service.create_study_plan(
                    user_id=self.user_a_id,
                    subject_id=-5,
                    scope_type='single_subject',
                    exam_date=exam_target
                )

            # 3. Malformed string subject ID
            with self.assertRaises(ValueError):
                self.app.planner_service.create_study_plan(
                    user_id=self.user_a_id,
                    subject_id="invalid_subject_abc",
                    scope_type='single_subject',
                    exam_date=exam_target
                )

    def test_daily_duration_limits_and_no_same_day_duplicate_topics(self):
        """Verify tasks on the same date do not exceed daily hours and avoid duplicate topics."""
        with self.app.app_context():
            exam_target = (date.today() + timedelta(days=10)).strftime('%Y-%m-%d')
            daily_hours = 1.5  # 90 minutes / day
            plan = self.app.planner_service.create_study_plan(
                user_id=self.user_a_id,
                subject_id=self.sub_dbms_id,
                scope_type='single_subject',
                exam_date=exam_target,
                daily_hours=daily_hours
            )

            # Group tasks by scheduled date
            date_tasks = {}
            for t in plan['tasks']:
                d = t['scheduled_date']
                date_tasks.setdefault(d, []).append(t)

            max_minutes = int(daily_hours * 60)
            for d, tasks in date_tasks.items():
                total_mins = sum(t.get('allocated_minutes', 0) for t in tasks)
                self.assertLessEqual(
                    total_mins, max_minutes,
                    f"Day {d} exceeded daily limit: {total_mins} mins > {max_minutes} mins"
                )

                # Check duplicate topic IDs on the same date
                topic_ids = [t['topic_id'] for t in tasks]
                self.assertEqual(
                    len(topic_ids), len(set(topic_ids)),
                    f"Day {d} has duplicate tasks for the same topic: {topic_ids}"
                )

    def test_student_isolation_on_plans(self):
        """Verify Student B cannot access or modify Student A's comprehensive study plan."""
        with self.app.app_context():
            exam_target = (date.today() + timedelta(days=14)).strftime('%Y-%m-%d')
            plan_a = self.app.planner_service.create_study_plan(
                user_id=self.user_a_id,
                subject_id=None,
                scope_type='all_subjects',
                title="Student A Comprehensive Plan",
                exam_date=exam_target
            )

            # Student B attempts to fetch Student A's plan
            plan_b_view = self.app.planner_service.get_plan_details(plan_a['id'], self.user_b_id)
            self.assertIsNone(plan_b_view, "Student B should not access Student A's plan")

            # Student B attempts to toggle Student A's task
            task_a = plan_a['tasks'][0]
            with self.assertRaises(PermissionError):
                self.app.planner_service.toggle_task_completion(task_a['id'], self.user_b_id)

    def test_web_route_planner_create_all_subjects(self):
        """Verify web route handles All Subjects submission and renders correctly."""
        self._login(email="student_a@exampilot.test", password="Password123!")

        exam_target = (date.today() + timedelta(days=14)).strftime('%Y-%m-%d')

        # POST /planner/create with subject_id='all'
        resp = self.client.post('/planner/create', data={
            'title': 'Final Multidisciplinary Review',
            'subject_id': 'all',
            'exam_date': exam_target,
            'daily_hours': '2.0',
            'study_days': ['Monday', 'Wednesday', 'Friday']
        }, follow_redirects=True)

        self.assertEqual(resp.status_code, 200)
        self.assertIn(b"created with", resp.data)
        self.assertIn(b"All Enrolled Subjects", resp.data)

if __name__ == '__main__':
    unittest.main()
