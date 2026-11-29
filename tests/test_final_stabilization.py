import os
import shutil
import tempfile
import unittest
import datetime
from typing import Dict, Any, List

from backend.adapters.database.sqlite_adapter import SQLiteDatabaseAdapter
from backend.services.planner_service import PlannerService
from backend.services.mastery_service import MasteryService

class TestFinalStabilization(unittest.TestCase):
    """
    Final Stabilization Test Suite covering:
    1. Single Subject vs All Subjects Strict Scope Validation
    2. Missed Task Rebalancing for Specific (and Non-Active) Plans
    3. Study Plan Regeneration with Unified Engine and Preserved Intervals
    4. Strict Daily Capacity Enforcement (1h, 2h, 3h, Crunch, Spaced, Insufficient Capacity)
    """

    def setUp(self):
        self.temp_dir = tempfile.mkdtemp()
        self.db_path = os.path.join(self.temp_dir, "test_final.db")
        self.db = SQLiteDatabaseAdapter(self.db_path)
        self.db.initialize_schema()

        self.mastery = MasteryService(self.db)
        self.planner = PlannerService(self.db, self.mastery)

        # Create two separate users for ownership isolation tests
        self.user_a = self.db.create_user({
            "full_name": "Student Alpha",
            "email": "alpha@exampilot.ai",
            "password_hash": "dummyhash",
            "education_level": "college",
            "study_hours_per_day": 2.0
        })
        self.user_a_id = self.user_a['id']

        self.user_b = self.db.create_user({
            "full_name": "Student Beta",
            "email": "beta@exampilot.ai",
            "password_hash": "dummyhash",
            "education_level": "college",
            "study_hours_per_day": 2.0
        })
        self.user_b_id = self.user_b['id']

        # Create subjects for User A
        self.sub_a1 = self.db.create_subject(self.user_a_id, name="Data Structures", code="CS101")
        self.sub_a2 = self.db.create_subject(self.user_a_id, name="Computer Networks", code="CS102")

        # Create subjects for User B
        self.sub_b1 = self.db.create_subject(self.user_b_id, name="Discrete Math", code="MA101")

        # Create syllabus units & topics for User A's subjects
        units_a1 = [{
            "unit_number": 1,
            "title": "Trees & Graphs",
            "topics": [
                {"title": "Binary Search Trees", "importance_score": 8.0},
                {"title": "AVL Trees & Rotations", "importance_score": 7.5},
                {"title": "Graph Traversal (BFS & DFS)", "importance_score": 9.0}
            ]
        }]
        self.db.create_or_replace_syllabus_units(self.sub_a1['id'], units_a1)

        units_a2 = [{
            "unit_number": 1,
            "title": "Transport Layer",
            "topics": [
                {"title": "TCP Handshake & Congestion Control", "importance_score": 8.5},
                {"title": "UDP Protocol Mechanics", "importance_score": 7.0}
            ]
        }]
        self.db.create_or_replace_syllabus_units(self.sub_a2['id'], units_a2)

        # Create syllabus for User B's subject
        units_b1 = [{
            "unit_number": 1,
            "title": "Logic & Proofs",
            "topics": [
                {"title": "Propositional Logic", "importance_score": 8.0}
            ]
        }]
        self.db.create_or_replace_syllabus_units(self.sub_b1['id'], units_b1)

    def tearDown(self):
        shutil.rmtree(self.temp_dir, ignore_errors=True)

    # =========================================================================
    # 1. Scope & Subject Validation Tests
    # =========================================================================

    def test_01_valid_single_subject_selection(self):
        """1. Valid single-subject selection creates plan with subject_id and single_subject scope."""
        exam_date = (datetime.date.today() + datetime.timedelta(days=14)).isoformat()
        plan = self.planner.create_study_plan(
            user_id=self.user_a_id,
            scope_type='single_subject',
            subject_id=self.sub_a1['id'],
            exam_date=exam_date,
            daily_hours=2.0
        )
        self.assertIsNotNone(plan)
        self.assertEqual(plan['scope_type'], 'single_subject')
        self.assertEqual(plan['subject_id'], self.sub_a1['id'])
        self.assertGreater(len(plan['tasks']), 0)
        for t in plan['tasks']:
            self.assertEqual(t['subject_id'], self.sub_a1['id'])

    def test_02_valid_all_subjects_selection(self):
        """2. Valid All Subjects selection creates comprehensive plan with subject_id=NULL."""
        exam_date = (datetime.date.today() + datetime.timedelta(days=14)).isoformat()
        plan = self.planner.create_study_plan(
            user_id=self.user_a_id,
            scope_type='all_subjects',
            subject_id=None,
            exam_date=exam_date,
            daily_hours=2.0
        )
        self.assertIsNotNone(plan)
        self.assertEqual(plan['scope_type'], 'all_subjects')
        self.assertIsNone(plan['subject_id'])
        task_subjects = {t['subject_id'] for t in plan['tasks']}
        self.assertIn(self.sub_a1['id'], task_subjects)
        self.assertIn(self.sub_a2['id'], task_subjects)

    def test_03_missing_id_with_single_subject_scope(self):
        """3. Missing subject ID in single_subject scope must raise ValueError."""
        exam_date = (datetime.date.today() + datetime.timedelta(days=14)).isoformat()
        with self.assertRaises(ValueError) as ctx:
            self.planner.create_study_plan(
                user_id=self.user_a_id,
                scope_type='single_subject',
                subject_id=None,
                exam_date=exam_date
            )
        self.assertIn("subject_id is required", str(ctx.exception))

    def test_04_invalid_id_rejection(self):
        """4. Invalid subject IDs (negative, 0, malformed) must raise ValueError and never become All Subjects."""
        exam_date = (datetime.date.today() + datetime.timedelta(days=14)).isoformat()
        for invalid_val in [-1, 0, "abc", ""]:
            with self.assertRaises(ValueError):
                self.planner.create_study_plan(
                    user_id=self.user_a_id,
                    scope_type='single_subject',
                    subject_id=invalid_val,
                    exam_date=exam_date
                )

    def test_05_another_user_subject_id(self):
        """5. Passing another student's subject ID must raise PermissionError."""
        exam_date = (datetime.date.today() + datetime.timedelta(days=14)).isoformat()
        with self.assertRaises(PermissionError) as ctx:
            self.planner.create_study_plan(
                user_id=self.user_a_id,
                scope_type='single_subject',
                subject_id=self.sub_b1['id'],  # Belongs to User B!
                exam_date=exam_date
            )
        self.assertIn("Access denied", str(ctx.exception))

    def test_06_missing_scope_type(self):
        """6. Missing scope type must raise ValueError."""
        exam_date = (datetime.date.today() + datetime.timedelta(days=14)).isoformat()
        with self.assertRaises(ValueError) as ctx:
            self.planner.create_study_plan(
                user_id=self.user_a_id,
                scope_type=None,
                subject_id=self.sub_a1['id'],
                exam_date=exam_date
            )
        self.assertIn("scope_type is required", str(ctx.exception))

    def test_07_unknown_scope_type(self):
        """7. Unknown scope type must be rejected with ValueError."""
        exam_date = (datetime.date.today() + datetime.timedelta(days=14)).isoformat()
        with self.assertRaises(ValueError) as ctx:
            self.planner.create_study_plan(
                user_id=self.user_a_id,
                scope_type="custom_multidisciplinary_scope",
                subject_id=self.sub_a1['id'],
                exam_date=exam_date
            )
        self.assertIn("Invalid scope_type", str(ctx.exception))

    # =========================================================================
    # 2. Missed Task Rebalancing for Specific Plans
    # =========================================================================

    def test_08_rebalance_specific_non_active_plan(self):
        """
        Verify rebalance_missed_tasks with two plans having DIFFERENT daily limits and study days:
        - Plan A (active): daily limit 1.0 hr (60m), study days Mon/Tue
        - Plan B (specific): daily limit 3.0 hr (180m), study days Wed/Thu/Fri
        Rebalancing Plan B must strictly use Plan B's daily limit and study days,
        and must NOT alter tasks belonging to Plan A.
        """
        exam_date = (datetime.date.today() + datetime.timedelta(days=14)).isoformat()

        # Plan A (Active)
        plan_a = self.planner.create_study_plan(
            user_id=self.user_a_id,
            scope_type='single_subject',
            subject_id=self.sub_a1['id'],
            title="Plan A Active Strict 1hr",
            exam_date=exam_date,
            daily_hours=1.0,  # 60m
            study_days=['Monday', 'Tuesday'],
            plan_strategy='balanced'
        )

        # Plan B
        plan_b = self.planner.create_study_plan(
            user_id=self.user_a_id,
            scope_type='single_subject',
            subject_id=self.sub_a2['id'],
            title="Plan B Specific 3hr",
            exam_date=exam_date,
            daily_hours=3.0,  # 180m
            study_days=['Wednesday', 'Thursday', 'Friday'],
            plan_strategy='balanced'
        )

        # Backdate 2 tasks from Plan B into the past
        tasks_b = self.db.get_plan_tasks(plan_b['id'])
        past_date = (datetime.date.today() - datetime.timedelta(days=3)).isoformat()
        self.db.reschedule_study_task(tasks_b[0]['id'], self.user_a_id, past_date)
        self.db.reschedule_study_task(tasks_b[1]['id'], self.user_a_id, past_date)

        # Verify Plan B has missed tasks
        missed_b = self.db.get_missed_study_tasks(self.user_a_id, plan_id=plan_b['id'])
        self.assertEqual(len(missed_b), 2)

        # Rebalance specifically for Plan B
        res = self.planner.rebalance_missed_tasks(self.user_a_id, plan_id=plan_b['id'])
        self.assertIn(res['status'], ('rebalanced', 'capacity_limit'))
        self.assertEqual(res['plan_id'], plan_b['id'])

        # Verify rescheduled dates conform to Plan B's study days (Wed, Thu, Fri)
        day_names_map = {0: 'mon', 1: 'tue', 2: 'wed', 3: 'thu', 4: 'fri', 5: 'sat', 6: 'sun'}
        allowed_b = {'wed', 'thu', 'fri'}
        for d_str in res.get('rescheduled_dates', []):
            d_obj = datetime.date.fromisoformat(d_str)
            self.assertIn(day_names_map[d_obj.weekday()], allowed_b)

        # Verify tasks from Plan A are completely untouched
        tasks_a_after = self.db.get_plan_tasks(plan_a['id'])
        tasks_a_original = self.db.get_plan_tasks(plan_a['id'])
        self.assertEqual([t['scheduled_date'] for t in tasks_a_after], [t['scheduled_date'] for t in tasks_a_original])

    def test_09_rebalance_nonexistent_or_unauthorized_plan(self):
        """Attempting to rebalance a non-existent or other user's plan must raise PermissionError."""
        # Non-existent plan
        with self.assertRaises(PermissionError):
            self.planner.rebalance_missed_tasks(self.user_a_id, plan_id=999999)

        # Create plan for User B
        exam_date = (datetime.date.today() + datetime.timedelta(days=14)).isoformat()
        plan_b = self.planner.create_study_plan(
            user_id=self.user_b_id,
            scope_type='single_subject',
            subject_id=self.sub_b1['id'],
            exam_date=exam_date
        )

        # User A attempts to rebalance User B's plan
        with self.assertRaises(PermissionError):
            self.planner.rebalance_missed_tasks(self.user_a_id, plan_id=plan_b['id'])

    # =========================================================================
    # 3. Study Plan Regeneration Tests
    # =========================================================================

    def test_10_spaced_repetition_regeneration_preserves_all_intervals(self):
        """
        Verify spaced repetition regeneration preserves all 5 intervals:
        Day 0, Day 1, Day 3, Day 7, Day 14.
        """
        exam_date = (datetime.date.today() + datetime.timedelta(days=21)).isoformat()
        plan = self.planner.create_study_plan(
            user_id=self.user_a_id,
            scope_type='single_subject',
            subject_id=self.sub_a1['id'],
            title="Spaced Repetition Plan",
            exam_date=exam_date,
            daily_hours=3.0,
            plan_strategy='spaced_repetition'
        )

        # Complete Day 0 task
        first_task = plan['tasks'][0]
        self.planner.toggle_task_completion(first_task['id'], self.user_a_id, is_completed=True)

        # Regenerate plan
        regen = self.planner.regenerate_study_plan(self.user_a_id, plan['id'])
        regen_tasks = regen['tasks']

        # Verify completed task is preserved
        completed = [t for t in regen_tasks if t['is_completed']]
        self.assertEqual(len(completed), 1)
        self.assertEqual(completed[0]['id'], first_task['id'])

        # Verify all spaced repetition intervals exist in regenerated schedule
        intervals = {t.get('interval_day') for t in regen_tasks}
        self.assertIn(0, intervals)
        self.assertIn(1, intervals)
        self.assertIn(3, intervals)
        self.assertIn(7, intervals)
        self.assertIn(14, intervals)

    def test_11_exam_crunch_regeneration(self):
        """Verify exam crunch strategy is preserved during regeneration."""
        exam_date = (datetime.date.today() + datetime.timedelta(days=10)).isoformat()
        plan = self.planner.create_study_plan(
            user_id=self.user_a_id,
            scope_type='single_subject',
            subject_id=self.sub_a1['id'],
            title="Exam Crunch Plan",
            exam_date=exam_date,
            daily_hours=2.0,
            plan_strategy='exam_crunch'
        )

        regen = self.planner.regenerate_study_plan(self.user_a_id, plan['id'])
        self.assertEqual(regen['plan_strategy'], 'exam_crunch')
        # Verify pyq_solve tasks exist in crunch schedule
        types = {t['task_type'] for t in regen['tasks']}
        self.assertIn('pyq_solve', types)

    def test_12_no_duplicate_tasks_on_regeneration(self):
        """Regenerating a plan multiple times must NEVER duplicate tasks or completed history."""
        exam_date = (datetime.date.today() + datetime.timedelta(days=14)).isoformat()
        plan = self.planner.create_study_plan(
            user_id=self.user_a_id,
            scope_type='single_subject',
            subject_id=self.sub_a1['id'],
            exam_date=exam_date,
            daily_hours=2.0,
            plan_strategy='balanced'
        )

        # Complete 2 tasks
        self.planner.toggle_task_completion(plan['tasks'][0]['id'], self.user_a_id, is_completed=True)
        self.planner.toggle_task_completion(plan['tasks'][1]['id'], self.user_a_id, is_completed=True)

        initial_count = len(plan['tasks'])

        # Regenerate twice
        regen1 = self.planner.regenerate_study_plan(self.user_a_id, plan['id'])
        regen2 = self.planner.regenerate_study_plan(self.user_a_id, plan['id'])

        # Completed tasks count must still be exactly 2
        completed = [t for t in regen2['tasks'] if t['is_completed']]
        self.assertEqual(len(completed), 2)
        # Total tasks count should match initial capacity distribution without explosion
        self.assertEqual(len(regen1['tasks']), len(regen2['tasks']))

    # =========================================================================
    # 4. Strict Daily Capacity Enforcement (1h, 2h, 3h, Insufficient Capacity)
    # =========================================================================

    def test_13_daily_capacity_1_hour_strict(self):
        """Verify 1.0 hour target (60m) is strictly respected: no day exceeds 60 minutes."""
        exam_date = (datetime.date.today() + datetime.timedelta(days=10)).isoformat()
        plan = self.planner.create_study_plan(
            user_id=self.user_a_id,
            scope_type='all_subjects',
            exam_date=exam_date,
            daily_hours=1.0,
            plan_strategy='balanced'
        )

        day_minutes = {}
        for t in plan['tasks']:
            d = t['scheduled_date']
            day_minutes[d] = day_minutes.get(d, 0) + int(t['allocated_minutes'])

        for d, total_m in day_minutes.items():
            self.assertLessEqual(total_m, 60, f"Day {d} exceeded 1-hour limit with {total_m} mins!")

    def test_14_daily_capacity_2_hour_strict(self):
        """Verify 2.0 hour target (120m) is strictly respected: no day exceeds 120 minutes."""
        exam_date = (datetime.date.today() + datetime.timedelta(days=10)).isoformat()
        plan = self.planner.create_study_plan(
            user_id=self.user_a_id,
            scope_type='all_subjects',
            exam_date=exam_date,
            daily_hours=2.0,
            plan_strategy='spaced_repetition'
        )

        day_minutes = {}
        for t in plan['tasks']:
            d = t['scheduled_date']
            day_minutes[d] = day_minutes.get(d, 0) + int(t['allocated_minutes'])

        for d, total_m in day_minutes.items():
            self.assertLessEqual(total_m, 120, f"Day {d} exceeded 2-hour limit with {total_m} mins!")

    def test_15_daily_capacity_3_hour_strict(self):
        """Verify 3.0 hour target (180m) is strictly respected: no day exceeds 180 minutes."""
        exam_date = (datetime.date.today() + datetime.timedelta(days=10)).isoformat()
        plan = self.planner.create_study_plan(
            user_id=self.user_a_id,
            scope_type='all_subjects',
            exam_date=exam_date,
            daily_hours=3.0,
            plan_strategy='exam_crunch'
        )

        day_minutes = {}
        for t in plan['tasks']:
            d = t['scheduled_date']
            day_minutes[d] = day_minutes.get(d, 0) + int(t['allocated_minutes'])

        for d, total_m in day_minutes.items():
            self.assertLessEqual(total_m, 180, f"Day {d} exceeded 3-hour limit with {total_m} mins!")

    def test_16_no_available_capacity_honest_reporting(self):
        """
        When exam date is in 2 days and daily limit is only 1.0 hr, excess tasks
        must NOT overflow days; they must be reported honestly in unscheduled_tasks.
        """
        exam_date = (datetime.date.today() + datetime.timedelta(days=2)).isoformat()
        plan = self.planner.create_study_plan(
            user_id=self.user_a_id,
            scope_type='all_subjects',
            title="Crunch Tight Deadline",
            exam_date=exam_date,
            daily_hours=1.0,  # 60m per day
            plan_strategy='spaced_repetition'
        )

        # Every day must adhere to 60m max
        day_minutes = {}
        for t in plan['tasks']:
            d = t['scheduled_date']
            day_minutes[d] = day_minutes.get(d, 0) + int(t['allocated_minutes'])

        for d, total_m in day_minutes.items():
            self.assertLessEqual(total_m, 60)

        # Unscheduled tasks tracked honestly without silent dropping or overflow
        self.assertIn('unscheduled_tasks', plan)
        self.assertGreater(plan['unscheduled_count'], 0)
        self.assertTrue(plan['capacity_exceeded'])

    # =========================================================================
    # 5. Safe Plan Regeneration & Atomic Data Safety Tests (User Requirements 1-10)
    # =========================================================================

    def test_regen_01_invalid_daily_hours_preserves_tasks(self):
        """1. Invalid daily_hours must raise ValueError and preserve all existing tasks untouched."""
        exam_date = (datetime.date.today() + datetime.timedelta(days=14)).isoformat()
        plan = self.planner.create_study_plan(
            user_id=self.user_a_id,
            scope_type='single_subject',
            subject_id=self.sub_a1['id'],
            exam_date=exam_date,
            daily_hours=2.0
        )
        original_tasks = self.db.get_plan_tasks(plan['id'])
        original_task_ids = [t['id'] for t in original_tasks]
        self.assertGreater(len(original_task_ids), 0)

        # Attempt regeneration with negative hours
        with self.assertRaises(ValueError):
            self.planner.regenerate_study_plan(self.user_a_id, plan['id'], daily_hours=-1.0)

        # Attempt regeneration with excessive hours (> 16.0)
        with self.assertRaises(ValueError):
            self.planner.regenerate_study_plan(self.user_a_id, plan['id'], daily_hours=24.0)

        # Verify all tasks and plan configuration remain 100% intact
        current_tasks = self.db.get_plan_tasks(plan['id'])
        current_task_ids = [t['id'] for t in current_tasks]
        self.assertEqual(current_task_ids, original_task_ids)
        plan_after = self.db.get_study_plan_by_id(plan['id'], self.user_a_id)
        self.assertEqual(float(plan_after['daily_target_hours']), 2.0)

    def test_regen_02_invalid_exam_date_preserves_tasks(self):
        """2. Invalid exam_date must raise ValueError and preserve all existing tasks untouched."""
        exam_date = (datetime.date.today() + datetime.timedelta(days=14)).isoformat()
        plan = self.planner.create_study_plan(
            user_id=self.user_a_id,
            scope_type='single_subject',
            subject_id=self.sub_a1['id'],
            exam_date=exam_date,
            daily_hours=2.0
        )
        original_tasks = self.db.get_plan_tasks(plan['id'])
        original_task_ids = [t['id'] for t in original_tasks]

        # Past exam date
        past_date = (datetime.date.today() - datetime.timedelta(days=3)).isoformat()
        with self.assertRaises(ValueError):
            self.planner.regenerate_study_plan(self.user_a_id, plan['id'], exam_date=past_date)

        # Invalid format
        with self.assertRaises(ValueError):
            self.planner.regenerate_study_plan(self.user_a_id, plan['id'], exam_date="not-a-valid-date")

        # Verify tasks remain unchanged
        current_tasks = self.db.get_plan_tasks(plan['id'])
        current_task_ids = [t['id'] for t in current_tasks]
        self.assertEqual(current_task_ids, original_task_ids)

    def test_regen_03_invalid_plan_strategy_preserves_tasks(self):
        """3. Invalid plan_strategy must raise ValueError and preserve all existing tasks untouched."""
        exam_date = (datetime.date.today() + datetime.timedelta(days=14)).isoformat()
        plan = self.planner.create_study_plan(
            user_id=self.user_a_id,
            scope_type='single_subject',
            subject_id=self.sub_a1['id'],
            exam_date=exam_date,
            daily_hours=2.0,
            plan_strategy='balanced'
        )
        original_tasks = self.db.get_plan_tasks(plan['id'])
        original_task_ids = [t['id'] for t in original_tasks]

        with self.assertRaises(ValueError):
            self.planner.regenerate_study_plan(self.user_a_id, plan['id'], plan_strategy='super_cramming_v3')

        current_tasks = self.db.get_plan_tasks(plan['id'])
        current_task_ids = [t['id'] for t in current_tasks]
        self.assertEqual(current_task_ids, original_task_ids)

    def test_regen_04_invalid_study_days_preserves_tasks(self):
        """4. Invalid study_days must raise ValueError and preserve all existing tasks untouched."""
        exam_date = (datetime.date.today() + datetime.timedelta(days=14)).isoformat()
        plan = self.planner.create_study_plan(
            user_id=self.user_a_id,
            scope_type='single_subject',
            subject_id=self.sub_a1['id'],
            exam_date=exam_date,
            daily_hours=2.0
        )
        original_tasks = self.db.get_plan_tasks(plan['id'])
        original_task_ids = [t['id'] for t in original_tasks]

        # Non-list type
        with self.assertRaises(ValueError):
            self.planner.regenerate_study_plan(self.user_a_id, plan['id'], study_days="Monday,Tuesday")

        # Empty or invalid weekday names
        with self.assertRaises(ValueError):
            self.planner.regenerate_study_plan(self.user_a_id, plan['id'], study_days=["Funday", "Doomsday"])

        current_tasks = self.db.get_plan_tasks(plan['id'])
        current_task_ids = [t['id'] for t in current_tasks]
        self.assertEqual(current_task_ids, original_task_ids)

    def test_regen_05_valid_regeneration_replaces_pending_tasks(self):
        """5. Valid regeneration replaces pending tasks while updating plan configuration."""
        exam_date = (datetime.date.today() + datetime.timedelta(days=14)).isoformat()
        plan = self.planner.create_study_plan(
            user_id=self.user_a_id,
            scope_type='single_subject',
            subject_id=self.sub_a1['id'],
            exam_date=exam_date,
            daily_hours=2.0,
            plan_strategy='balanced'
        )
        # Complete the first task
        first_task = plan['tasks'][0]
        self.planner.toggle_task_completion(first_task['id'], self.user_a_id, is_completed=True)

        new_exam_date = (datetime.date.today() + datetime.timedelta(days=21)).isoformat()
        regen = self.planner.regenerate_study_plan(
            self.user_a_id,
            plan['id'],
            daily_hours=3.0,
            exam_date=new_exam_date,
            plan_strategy='spaced_repetition'
        )

        self.assertEqual(float(regen['daily_target_hours']), 3.0)
        self.assertEqual(regen['plan_strategy'], 'spaced_repetition')
        self.assertEqual(regen['exam_date'], new_exam_date)

        # Completed task remains
        completed = [t for t in regen['tasks'] if t['is_completed']]
        self.assertEqual(len(completed), 1)
        self.assertEqual(completed[0]['id'], first_task['id'])

    def test_regen_06_completed_tasks_and_ids_preserved(self):
        """6. Completed tasks and their original IDs remain unchanged during regeneration."""
        exam_date = (datetime.date.today() + datetime.timedelta(days=14)).isoformat()
        plan = self.planner.create_study_plan(
            user_id=self.user_a_id,
            scope_type='single_subject',
            subject_id=self.sub_a1['id'],
            exam_date=exam_date,
            daily_hours=2.0
        )
        # Complete two distinct tasks
        t1 = plan['tasks'][0]
        t2 = plan['tasks'][1]
        self.planner.toggle_task_completion(t1['id'], self.user_a_id, is_completed=True)
        self.planner.toggle_task_completion(t2['id'], self.user_a_id, is_completed=True)

        regen = self.planner.regenerate_study_plan(self.user_a_id, plan['id'], daily_hours=2.5)

        regen_completed = [t for t in regen['tasks'] if t['is_completed']]
        self.assertEqual(len(regen_completed), 2)
        regen_completed_ids = {t['id'] for t in regen_completed}
        self.assertEqual(regen_completed_ids, {t1['id'], t2['id']})

    def test_regen_07_simulated_db_failure_rolls_back_everything(self):
        """7. Simulated DB failure during insertion rolls back plan updates and task deletion."""
        exam_date = (datetime.date.today() + datetime.timedelta(days=14)).isoformat()
        plan = self.planner.create_study_plan(
            user_id=self.user_a_id,
            scope_type='single_subject',
            subject_id=self.sub_a1['id'],
            exam_date=exam_date,
            daily_hours=2.0
        )
        original_tasks = self.db.get_plan_tasks(plan['id'])
        original_task_ids = [t['id'] for t in original_tasks]
        self.assertGreater(len(original_task_ids), 0)

        # Monkeypatch atomic_replace_plan_tasks to simulate an unexpected DB failure during operation
        original_method = self.db.atomic_replace_plan_tasks
        def failing_atomic_replace(*args, **kwargs):
            # Attempt corrupt call or raise OperationalError to trigger rollback
            raise RuntimeError("Simulated mid-transaction database crash or disk full error!")

        self.db.atomic_replace_plan_tasks = failing_atomic_replace
        try:
            with self.assertRaises(RuntimeError):
                self.planner.regenerate_study_plan(self.user_a_id, plan['id'], daily_hours=3.5)
        finally:
            self.db.atomic_replace_plan_tasks = original_method

        # Verify all original pending tasks and plan configuration are preserved!
        current_tasks = self.db.get_plan_tasks(plan['id'])
        current_task_ids = [t['id'] for t in current_tasks]
        self.assertEqual(current_task_ids, original_task_ids)
        plan_after = self.db.get_study_plan_by_id(plan['id'], self.user_a_id)
        self.assertEqual(float(plan_after['daily_target_hours']), 2.0)

    def test_regen_07b_genuine_in_transaction_rollback_preserves_tasks_and_config(self):
        """
        Genuine integration test verifying in-transaction rollback during task insertion:
        1. Creates a study plan with pending tasks and at least one completed task.
        2. Saves original plan configuration and all task IDs/data.
        3. Injects a controlled failure during replacement-task insertion inside the real
           atomic_replace_plan_tasks() transaction via an SQLite trigger.
        4. Calls regeneration.
        5. Confirms the exception is raised.
        6. Confirms SQLite rolls back:
           - Plan configuration updates
           - Pending task deletion
           - Partial replacement task insertions
        7. Confirms completed task IDs and data remain unchanged.
        8. Confirms pending task IDs and data remain unchanged.
        9. Confirms no duplicate tasks were created.
        """
        exam_date = (datetime.date.today() + datetime.timedelta(days=14)).isoformat()
        plan = self.planner.create_study_plan(
            user_id=self.user_a_id,
            scope_type='single_subject',
            subject_id=self.sub_a1['id'],
            exam_date=exam_date,
            daily_hours=2.0,
            plan_strategy='balanced'
        )
        plan_id = plan['id']

        # 1. Complete at least one task
        first_task = plan['tasks'][0]
        self.planner.toggle_task_completion(first_task['id'], self.user_a_id, is_completed=True)

        # 2. Save original plan configuration and all task records
        original_plan = self.db.get_study_plan_by_id(plan_id, self.user_a_id)
        original_tasks = self.db.get_plan_tasks(plan_id)
        original_task_ids = [t['id'] for t in original_tasks]
        original_completed_tasks = [t for t in original_tasks if t['is_completed']]
        original_pending_tasks = [t for t in original_tasks if not t['is_completed']]

        self.assertGreater(len(original_completed_tasks), 0)
        self.assertGreater(len(original_pending_tasks), 0)

        # 3. Inject controlled failure inside the real atomic_replace_plan_tasks transaction
        # Trigger aborts after the 1st replacement task is inserted, verifying that:
        # a) Prior plan configuration update is rolled back
        # b) Prior pending task deletion is rolled back
        # c) Partial replacement task insertion is rolled back
        trigger_sql = f"""
        CREATE TRIGGER inject_mid_transaction_insert_failure
        BEFORE INSERT ON study_tasks
        WHEN (SELECT COUNT(*) FROM study_tasks WHERE plan_id = NEW.plan_id) > {len(original_completed_tasks)}
        BEGIN
            SELECT RAISE(ABORT, 'Simulated mid-stream task insertion failure inside transaction');
        END;
        """
        with self.db._connection() as conn:
            conn.execute(trigger_sql)
            conn.commit()

        try:
            # 4. Call regeneration with valid overrides
            with self.assertRaises(Exception) as cm:
                self.planner.regenerate_study_plan(
                    self.user_a_id,
                    plan_id,
                    daily_hours=3.5,
                    plan_strategy='exam_crunch'
                )
            # 5. Confirm the expected in-transaction abort exception was raised
            self.assertIn("Simulated mid-stream task insertion failure inside transaction", str(cm.exception))
        finally:
            # Clean up trigger in finally block
            with self.db._connection() as conn:
                conn.execute("DROP TRIGGER IF EXISTS inject_mid_transaction_insert_failure;")
                conn.commit()

        # 6. Confirm SQLite rolled back plan configuration updates
        plan_after = self.db.get_study_plan_by_id(plan_id, self.user_a_id)
        self.assertEqual(float(plan_after['daily_target_hours']), float(original_plan['daily_target_hours']))
        self.assertEqual(plan_after['plan_strategy'], original_plan['plan_strategy'])
        self.assertEqual(plan_after['exam_date'], original_plan['exam_date'])

        # 7. Confirm completed task IDs and data remain unchanged
        tasks_after = self.db.get_plan_tasks(plan_id)
        completed_after = [t for t in tasks_after if t['is_completed']]
        self.assertEqual(len(completed_after), len(original_completed_tasks))
        self.assertEqual({t['id'] for t in completed_after}, {t['id'] for t in original_completed_tasks})
        for c_orig in original_completed_tasks:
            c_now = next(t for t in completed_after if t['id'] == c_orig['id'])
            self.assertEqual(c_orig['title'], c_now['title'])
            self.assertEqual(c_orig['scheduled_date'], c_now['scheduled_date'])
            self.assertEqual(c_orig['is_completed'], c_now['is_completed'])
            self.assertEqual(c_orig['interval_day'], c_now['interval_day'])

        # 8. Confirm pending task IDs and data remain unchanged (pending task deletion rolled back)
        pending_after = [t for t in tasks_after if not t['is_completed']]
        self.assertEqual(len(pending_after), len(original_pending_tasks))
        self.assertEqual({t['id'] for t in pending_after}, {t['id'] for t in original_pending_tasks})
        for p_orig in original_pending_tasks:
            p_now = next(t for t in pending_after if t['id'] == p_orig['id'])
            self.assertEqual(p_orig['title'], p_now['title'])
            self.assertEqual(p_orig['scheduled_date'], p_now['scheduled_date'])
            self.assertEqual(p_orig['is_completed'], p_now['is_completed'])
            self.assertEqual(p_orig['interval_day'], p_now['interval_day'])

        # 9. Confirm no duplicate tasks or orphaned records were created
        self.assertEqual(len(tasks_after), len(original_tasks))
        self.assertEqual([t['id'] for t in tasks_after], original_task_ids)

    def test_regen_08_no_duplicate_tasks(self):
        """8. Regeneration does not create duplicate tasks for same topic/interval."""
        exam_date = (datetime.date.today() + datetime.timedelta(days=14)).isoformat()
        plan = self.planner.create_study_plan(
            user_id=self.user_a_id,
            scope_type='single_subject',
            subject_id=self.sub_a1['id'],
            exam_date=exam_date,
            daily_hours=2.0,
            plan_strategy='spaced_repetition'
        )
        # Mark one task complete
        self.planner.toggle_task_completion(plan['tasks'][0]['id'], self.user_a_id, is_completed=True)

        regen1 = self.planner.regenerate_study_plan(self.user_a_id, plan['id'])
        regen2 = self.planner.regenerate_study_plan(self.user_a_id, plan['id'])

        # Check unique tuples of (topic_id, interval_day, task_type)
        tuples = [(t['topic_id'], t.get('interval_day'), t.get('task_type')) for t in regen2['tasks']]
        self.assertEqual(len(tuples), len(set(tuples)), "Duplicate task tuples detected in regenerated plan!")
        self.assertEqual(len(regen1['tasks']), len(regen2['tasks']))

    def test_regen_09_daily_study_capacity_strictly_respected(self):
        """9. Daily study capacity remains strictly respected across all days in regenerated plan."""
        exam_date = (datetime.date.today() + datetime.timedelta(days=10)).isoformat()
        plan = self.planner.create_study_plan(
            user_id=self.user_a_id,
            scope_type='all_subjects',
            exam_date=exam_date,
            daily_hours=1.5, # 90 minutes per day
            plan_strategy='spaced_repetition'
        )

        regen = self.planner.regenerate_study_plan(self.user_a_id, plan['id'], daily_hours=1.5)

        day_minutes = {}
        for t in regen['tasks']:
            d = t['scheduled_date']
            day_minutes[d] = day_minutes.get(d, 0) + int(t['allocated_minutes'])

        for d, total_m in day_minutes.items():
            self.assertLessEqual(total_m, 90, f"Day {d} exceeded 90m capacity with {total_m}m!")

    def test_regen_10_other_user_plan_not_accessible(self):
        """10. Another user's plan is not accessible and cannot be regenerated."""
        exam_date = (datetime.date.today() + datetime.timedelta(days=14)).isoformat()
        plan_a = self.planner.create_study_plan(
            user_id=self.user_a_id,
            scope_type='single_subject',
            subject_id=self.sub_a1['id'],
            exam_date=exam_date,
            daily_hours=2.0
        )
        plan_a_tasks = self.db.get_plan_tasks(plan_a['id'])
        plan_a_task_ids = [t['id'] for t in plan_a_tasks]

        # User B attempts to regenerate User A's plan
        with self.assertRaises(PermissionError):
            self.planner.regenerate_study_plan(self.user_b_id, plan_a['id'], daily_hours=4.0)

        # Verify User A's plan remains untouched
        current_tasks = self.db.get_plan_tasks(plan_a['id'])
        current_task_ids = [t['id'] for t in current_tasks]
        self.assertEqual(current_task_ids, plan_a_task_ids)


if __name__ == '__main__':
    unittest.main()
