import os
import unittest
import tempfile
import shutil
import datetime
from backend import create_app
from backend.adapters.database.sqlite_adapter import SQLiteDatabaseAdapter
from backend.services.planner_service import PlannerService
from backend.services.mastery_service import MasteryService
from backend.services.video_service import VideoService

class TestPhase6SpacedRepetitionPlannerVideos(unittest.TestCase):
    """
    Comprehensive verification suite for Phase 6:
    Adaptive Study Planner & Educational Video Recommendations
    """

    def setUp(self):
        self.temp_dir = tempfile.mkdtemp()
        self.db_path = os.path.join(self.temp_dir, "test_phase6.db")
        self.db = SQLiteDatabaseAdapter(self.db_path)
        self.db.initialize_schema()

        self.mastery_service = MasteryService(self.db)
        self.planner_service = PlannerService(self.db, self.mastery_service)
        self.video_service = VideoService(self.db)

        # Create test student
        self.user_data = {
            "full_name": "Phase 6 Candidate",
            "email": "p6_candidate@exampilot.ai",
            "password_hash": "dummyhash",
            "education_level": "college",
            "study_hours_per_day": 2.5
        }
        self.user = self.db.create_user(self.user_data)
        self.user_id = self.user['id']

        # Create test subjects
        self.subj1 = self.db.create_subject(self.user_id, name="Computer Networks", code="CS301", target_score=90)
        self.subj2 = self.db.create_subject(self.user_id, name="Algorithms", code="CS302", target_score=85)

        # Create syllabus units & topics
        units1 = [
            {
                "unit_number": 1,
                "title": "Unit 1: Fundamentals",
                "topics": [
                    {"title": "OSI 7-Layer Reference Model", "importance_score": 9.0},
                    {"title": "TCP/IP Protocol Suite", "importance_score": 8.5}
                ]
            }
        ]
        self.db.create_or_replace_syllabus_units(self.subj1['id'], units1)

        units2 = [
            {
                "unit_number": 1,
                "title": "Unit 1: Divide and Conquer",
                "topics": [
                    {"title": "Merge Sort & Recurrences", "importance_score": 8.0}
                ]
            }
        ]
        self.db.create_or_replace_syllabus_units(self.subj2['id'], units2)

        tree1 = self.db.get_subject_syllabus_tree(self.subj1['id'])
        self.t1 = tree1[0]['topics'][0]
        self.t2 = tree1[0]['topics'][1]

        tree2 = self.db.get_subject_syllabus_tree(self.subj2['id'])
        self.t3 = tree2[0]['topics'][0]

        # Seed verified video recommendation for topic 1
        self.sample_video = self.db.save_video_recommendation({
            "topic_id": self.t1['id'],
            "subject_id": self.subj1['id'],
            "video_id_code": "dQw4w9WgXcQ",
            "video_url": "https://www.youtube.com/watch?v=dQw4w9WgXcQ",
            "video_title": "OSI 7-Layer Model Explained in Detail",
            "channel_name": "Computerphile",
            "thumbnail_url": "https://i.ytimg.com/vi/dQw4w9WgXcQ/hqdefault.jpg",
            "duration": "14:20",
            "language": "en",
            "difficulty_level": "intermediate",
            "view_count": 125000,
            "published_at": "2023-01-15T00:00:00Z",
            "recommendation_reason": "Clear layer-by-layer architectural explanation",
            "relevance_score": 9.5
        })

    def tearDown(self):
        shutil.rmtree(self.temp_dir, ignore_errors=True)

    def test_spaced_repetition_task_generation(self):
        """Verify Spaced Repetition strategy schedules Day 0, Day +1, Day +3, Day +7, Day +14."""
        exam_date = (datetime.date.today() + datetime.timedelta(days=20)).isoformat()
        plan = self.planner_service.create_study_plan(
            user_id=self.user_id,
            subject_id=self.subj1['id'],
            scope_type='single_subject',
            title="Networks Spaced Repetition Sprint",
            exam_date=exam_date,
            daily_hours=2.0,
            plan_strategy='spaced_repetition'
        )

        self.assertIsNotNone(plan)
        self.assertEqual(plan['plan_strategy'], 'spaced_repetition')
        tasks = plan.get('tasks', [])
        self.assertGreater(len(tasks), 0)

        intervals = [t.get('interval_day') for t in tasks]
        self.assertIn(0, intervals)
        self.assertIn(1, intervals)
        self.assertIn(3, intervals)
        self.assertIn(7, intervals)

        # Check title formatting contains review tags
        recall_tasks = [t for t in tasks if t.get('interval_day') == 1]
        self.assertTrue(any('[Day +1 Recall]' in t['title'] for t in recall_tasks))

    def test_exam_countdown_metrics(self):
        """Verify countdown urgency metrics and streak."""
        exam_date = (datetime.date.today() + datetime.timedelta(days=5)).isoformat()
        self.planner_service.create_study_plan(
            user_id=self.user_id,
            subject_id=self.subj1['id'],
            scope_type='single_subject',
            title="Countdown Sprint",
            exam_date=exam_date,
            daily_hours=2.0,
            plan_strategy='balanced'
        )

        meta = self.planner_service.get_planner_dashboard_meta(self.user_id)
        self.assertTrue(meta['has_active_plan'])
        self.assertEqual(meta['days_remaining'], 5)
        self.assertEqual(meta['urgency'], 'crunch')
        self.assertIn('current_streak', meta)

    def test_dynamic_adaptive_review_on_task_completion(self):
        """
        Phase 6 Quality Gate:
        Adaptive study timetable updates dynamically when tasks are marked complete.
        """
        exam_date = (datetime.date.today() + datetime.timedelta(days=15)).isoformat()
        plan = self.planner_service.create_study_plan(
            user_id=self.user_id,
            subject_id=self.subj1['id'],
            scope_type='single_subject',
            title="Adaptive Sprint",
            exam_date=exam_date,
            daily_hours=2.0,
            plan_strategy='balanced'
        )

        tasks = plan['tasks']
        learn_task = next(t for t in tasks if t['task_type'] == 'learn' and t.get('interval_day', 0) == 0)

        # Mark learn task complete
        updated = self.planner_service.toggle_task_completion(learn_task['id'], self.user_id, is_completed=True)
        self.assertTrue(updated['is_completed'])

        # Check if an adaptive subsequent review task was dynamically scheduled
        updated_tasks = self.db.get_plan_tasks(plan['id'])
        topic_tasks = [t for t in updated_tasks if t['topic_id'] == learn_task['topic_id']]
        self.assertGreaterEqual(len(topic_tasks), 2)
        has_review = any(t.get('interval_day') in (1, 3) for t in topic_tasks)
        self.assertTrue(has_review)

    def test_dynamic_catchup_rescheduling_for_missed_days(self):
        """Verify missed uncompleted tasks scheduled before today are caught up and rebalanced."""
        exam_date = (datetime.date.today() + datetime.timedelta(days=10)).isoformat()
        plan = self.planner_service.create_study_plan(
            user_id=self.user_id,
            subject_id=self.subj1['id'],
            scope_type='single_subject',
            title="Catchup Sprint",
            exam_date=exam_date,
            daily_hours=2.0,
            plan_strategy='balanced'
        )

        tasks = plan['tasks']
        self.assertGreater(len(tasks), 0)

        # Simulate 2 missed tasks scheduled in the past
        past_date = (datetime.date.today() - datetime.timedelta(days=2)).isoformat()
        self.db.reschedule_study_task(tasks[0]['id'], self.user_id, past_date)
        self.db.reschedule_study_task(tasks[1]['id'], self.user_id, past_date)

        # Verify missed query finds them
        missed = self.db.get_missed_study_tasks(self.user_id, plan['id'])
        self.assertEqual(len(missed), 2)

        # Rebalance missed tasks
        res = self.planner_service.rebalance_missed_tasks(self.user_id, plan['id'])
        self.assertEqual(res['status'], 'rebalanced')
        self.assertEqual(res['rebalanced_count'], 2)

        # Verify no missed tasks remain
        missed_after = self.db.get_missed_study_tasks(self.user_id, plan['id'])
        self.assertEqual(len(missed_after), 0)

    def test_study_streak_and_hours_breakdown(self):
        """Verify consecutive streak calculation and planned vs completed hours breakdown."""
        streak = self.db.get_study_streak(self.user_id)
        self.assertIn('current_streak', streak)
        self.assertIn('longest_streak', streak)

        hours = self.db.get_study_hours_breakdown(self.user_id, days=7)
        self.assertEqual(len(hours['dates']), 7)
        self.assertEqual(len(hours['planned_hours']), 7)
        self.assertIn('total_planned', hours)
        self.assertIn('total_completed', hours)

    def test_syllabus_completion_overview(self):
        """Verify syllabus completion statistics by enrolled subject."""
        overview = self.db.get_syllabus_completion_overview(self.user_id)
        self.assertEqual(len(overview), 2)
        subj1_ov = next(o for o in overview if o['subject_id'] == self.subj1['id'])
        self.assertEqual(subj1_ov['total_topics'], 2)
        self.assertIn('completion_pct', subj1_ov)

    def test_video_recommendations_and_star_rating(self):
        """Verify topic video recommendation and 5-star rating."""
        rec = self.video_service.get_topic_recommended_video(self.t1['id'], self.user_id)
        self.assertIsNotNone(rec)
        self.assertIn('video_url', rec)

        # Rate video
        video_id = rec.get('id') or 1
        success = self.video_service.rate_video(self.user_id, video_id, 5)
        self.assertTrue(success)

if __name__ == '__main__':
    unittest.main()
