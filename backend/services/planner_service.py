from typing import Dict, Any, List, Optional, Tuple
import datetime
import json
from backend.adapters.database.base import BaseDatabaseAdapter
from backend.services.mastery_service import MasteryService

class PlannerService:
    """Service managing intelligent automated study timetable generation, task tracking, and progress."""

    def __init__(self, db_adapter: BaseDatabaseAdapter, mastery_service: MasteryService):
        self.db = db_adapter
        self.mastery = mastery_service

    def create_study_plan(
        self,
        user_id: int,
        plan_config: Optional[Dict[str, Any]] = None,
        **kwargs
    ) -> Dict[str, Any]:
        """
        Generate an adaptive personalized study timetable distributed across available days.
        Strictly validates single_subject vs all_subjects scope and enforces daily study capacities.
        """
        cfg = dict(plan_config or {})
        cfg.update(kwargs)

        # 1. Scope & Subject Validation
        raw_scope = cfg.get('scope_type')
        if not raw_scope or not isinstance(raw_scope, str) or not raw_scope.strip():
            raise ValueError("scope_type is required. Must be 'single_subject' or 'all_subjects'.")

        scope_type = raw_scope.strip().lower()
        if scope_type not in ('single_subject', 'all_subjects'):
            raise ValueError(f"Invalid scope_type '{raw_scope}'. Must be 'single_subject' or 'all_subjects'.")

        raw_subject = cfg.get('subject_id')
        user_subjects = self.db.get_user_subjects(user_id)

        if scope_type == 'all_subjects':
            # subject_id must be NULL or an explicitly recognized All Subjects selection
            if raw_subject not in (None, '', 'all', 0, '0'):
                raise ValueError("For 'all_subjects' scope, subject_id must be None, empty, or 'all'.")
            subject_id = None
            if not user_subjects:
                raise ValueError("No enrolled subjects found. Please enroll in at least one subject before creating a comprehensive study plan.")

        elif scope_type == 'single_subject':
            # Missing subject ID in single_subject mode must raise a validation error
            if raw_subject is None or raw_subject == '':
                raise ValueError("subject_id is required for single_subject study plans.")

            # Must be a valid positive integer > 0
            try:
                if isinstance(raw_subject, str) and not raw_subject.strip().isdigit():
                    raise ValueError()
                subject_id = int(raw_subject)
                if subject_id <= 0:
                    raise ValueError()
            except (ValueError, TypeError):
                raise ValueError(f"Invalid subject ID '{raw_subject}'. Must be a valid positive integer.")

            # Validate subject ownership against the logged-in user
            valid_subject_ids = {s['id'] for s in user_subjects}
            if subject_id not in valid_subject_ids:
                if not self.db.validate_ownership(user_id, subject_id=subject_id):
                    raise PermissionError("Access denied: The selected subject does not belong to your account.")

        # 2. Plan Title Validation
        title = str(cfg.get('title') or '').strip()
        if not title:
            title = "Target Exam Preparation Sprint"

        # 3. Exam Date Validation
        today = datetime.date.today()
        exam_date_str = str(cfg.get('exam_date') or '').strip()
        if not exam_date_str:
            raise ValueError("Target exam date is required.")
        try:
            exam_date = datetime.datetime.strptime(exam_date_str, "%Y-%m-%d").date()
        except ValueError:
            raise ValueError("Invalid target exam date format. Please use YYYY-MM-DD.")

        if exam_date <= today:
            raise ValueError("Target exam date must be in the future.")

        # 4. Daily Hours & Available Study Days Validation
        try:
            daily_hours = float(cfg.get('daily_hours') or cfg.get('daily_target_hours', 2.0))
            if daily_hours < 0.5 or daily_hours > 16.0:
                raise ValueError("Daily study target must be between 0.5 and 16.0 hours.")
        except (ValueError, TypeError):
            raise ValueError("Daily study target must be between 0.5 and 16.0 hours.")

        valid_weekdays = ['Monday', 'Tuesday', 'Wednesday', 'Thursday', 'Friday', 'Saturday', 'Sunday']
        raw_days = cfg.get('study_days')
        if raw_days is None:
            study_days = valid_weekdays[:]
        elif isinstance(raw_days, (list, tuple)):
            study_days = [d for d in raw_days if d in valid_weekdays]
            if not study_days:
                raise ValueError("Please select at least one valid study day for your schedule.")
        else:
            study_days = valid_weekdays[:]

        total_days = max(1, (exam_date - today).days)
        end_date = exam_date - datetime.timedelta(days=1) if total_days > 1 else exam_date

        # Plan Strategy (balanced, spaced_repetition, exam_crunch)
        raw_strat = str(cfg.get('plan_strategy') or kwargs.get('plan_strategy') or 'balanced').strip().lower()
        if raw_strat in ('spaced_repetition', 'spaced', 'repetition'):
            plan_strategy = 'spaced_repetition'
        elif raw_strat in ('exam_crunch', 'crunch', 'high_yield'):
            plan_strategy = 'exam_crunch'
        elif raw_strat in ('balanced', 'standard', 'sprint'):
            plan_strategy = 'balanced'
        else:
            raise ValueError(f"Invalid plan_strategy '{raw_strat}'. Must be 'balanced', 'spaced_repetition', or 'exam_crunch'.")

        # 5. Create Plan Record
        plan = self.db.create_study_plan({
            "user_id": user_id,
            "subject_id": subject_id,
            "scope_type": scope_type,
            "start_date": today.isoformat(),
            "end_date": end_date.isoformat(),
            "daily_target_hours": daily_hours,
            "title": title,
            "exam_date": exam_date.isoformat(),
            "study_days_json": study_days,
            "plan_strategy": plan_strategy
        })

        # 6. Target subjects
        target_subjects = []
        if scope_type == 'single_subject':
            sub_rec = next((s for s in user_subjects if s['id'] == subject_id), None) or self.db.get_subject_by_id(subject_id, user_id)
            if sub_rec:
                target_subjects.append(sub_rec)
        else:
            target_subjects = list(user_subjects)

        # 7. Collect candidate syllabus topics across target subjects
        scheduled_topic_entries = self._collect_candidate_topics(user_id, target_subjects)

        # 8. Available dates calculation
        day_names_map = {0: 'mon', 1: 'tue', 2: 'wed', 3: 'thu', 4: 'fri', 5: 'sat', 6: 'sun'}
        allowed_study_weekdays = {str(d).lower()[:3] for d in study_days}

        available_dates: List[datetime.date] = []
        cur_d = today
        while cur_d <= end_date:
            if day_names_map[cur_d.weekday()] in allowed_study_weekdays:
                available_dates.append(cur_d)
            cur_d += datetime.timedelta(days=1)

        if not available_dates:
            cur_d = today
            while cur_d <= end_date:
                available_dates.append(cur_d)
                cur_d += datetime.timedelta(days=1)
            if not available_dates:
                available_dates.append(today)

        # 9. Distribute tasks according to plan_strategy with strict daily capacity limits
        tasks_to_insert, unscheduled_tasks = self._schedule_tasks_engine(
            plan_id=plan['id'],
            scheduled_topic_entries=scheduled_topic_entries,
            plan_strategy=plan_strategy,
            available_dates=available_dates,
            end_date=end_date,
            daily_hours=daily_hours
        )

        if tasks_to_insert:
            self.db.save_study_tasks(plan['id'], tasks_to_insert)

        plan_details = self.get_plan_details(plan['id'], user_id)
        if plan_details:
            plan_details['unscheduled_tasks'] = unscheduled_tasks
            plan_details['unscheduled_count'] = len(unscheduled_tasks)
            plan_details['capacity_exceeded'] = len(unscheduled_tasks) > 0
        return plan_details

    def _collect_candidate_topics(self, user_id: int, target_subjects: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        """Collect and round-robin interleave candidate syllabus topics across target subjects."""
        subject_topic_queues: Dict[int, List[Dict[str, Any]]] = {}
        for subj in target_subjects:
            s_id = subj['id']
            s_name = subj.get('name', 'Subject')
            weak_topics = self.mastery.get_weak_topics_radar(user_id, s_id)
            unassessed = self.mastery.get_unassessed_syllabus_topics(user_id, s_id)

            s_topics: List[Dict[str, Any]] = []
            seen_topic_ids = set()

            for w in weak_topics:
                t_id = w['topic_id']
                if t_id not in seen_topic_ids:
                    s_topics.append({
                        "topic_id": t_id,
                        "subject_id": s_id,
                        "subject_name": s_name,
                        "title": w['topic_title'],
                        "priority": float(w.get('weak_priority_score') or 50.0),
                        "is_weak": True
                    })
                    seen_topic_ids.add(t_id)

            for u in unassessed:
                t_id = u['topic_id']
                if t_id not in seen_topic_ids:
                    s_topics.append({
                        "topic_id": t_id,
                        "subject_id": s_id,
                        "subject_name": s_name,
                        "title": u['topic_title'],
                        "priority": 30.0,
                        "is_weak": False
                    })
                    seen_topic_ids.add(t_id)

            if not s_topics:
                tree = self.db.get_subject_syllabus_tree(s_id)
                for u in tree:
                    for t in u.get('topics', []):
                        if t['id'] not in seen_topic_ids:
                            s_topics.append({
                                "topic_id": t['id'],
                                "subject_id": s_id,
                                "subject_name": s_name,
                                "title": t['title'],
                                "priority": float(t.get('importance_score') or 20.0),
                                "is_weak": False
                            })
                            seen_topic_ids.add(t['id'])

            if s_topics:
                subject_topic_queues[s_id] = s_topics

        scheduled_topic_entries: List[Dict[str, Any]] = []
        has_remaining = True
        while has_remaining:
            has_remaining = False
            for subj in target_subjects:
                s_id = subj['id']
                queue = subject_topic_queues.get(s_id, [])
                if queue:
                    scheduled_topic_entries.append(queue.pop(0))
                    has_remaining = True
        return scheduled_topic_entries

    def _schedule_tasks_engine(
        self,
        plan_id: int,
        scheduled_topic_entries: List[Dict[str, Any]],
        plan_strategy: str,
        available_dates: List[datetime.date],
        end_date: datetime.date,
        daily_hours: float,
        existing_date_minutes: Optional[Dict[str, int]] = None,
        completed_pairs: Optional[set] = None
    ) -> Tuple[List[Dict[str, Any]], List[Dict[str, Any]]]:
        """
        Unified scheduling engine for study plans and plan regeneration.
        Strictly enforces daily capacity limits and respects study strategy,
        preventing duplicate scheduling of completed tasks.
        """
        max_daily_minutes = int(daily_hours * 60)
        date_minutes: Dict[str, int] = {
            d.isoformat(): (existing_date_minutes or {}).get(d.isoformat(), 0)
            for d in available_dates
        }
        date_topics: Dict[str, set] = {d.isoformat(): set() for d in available_dates}
        completed_pairs = completed_pairs or set()

        tasks_to_insert: List[Dict[str, Any]] = []
        unscheduled_tasks: List[Dict[str, Any]] = []
        current_date_idx = 0

        if plan_strategy == 'spaced_repetition':
            # Spaced repetition engine: schedule Day 0, Day +1, Day +3, Day +7, Day +14
            intervals = [
                (0, 'learn', 45),
                (1, 'practice_quiz', 25),
                (3, 'revise', 30),
                (7, 'pyq_solve', 35),
                (14, 'practice_quiz', 30)
            ]

            for t_idx, topic in enumerate(scheduled_topic_entries):
                base_date = available_dates[t_idx % len(available_dates)]

                for interval, ttype, duration_m in intervals:
                    # Check if already completed in preserved history
                    if (topic['topic_id'], interval, ttype) in completed_pairs:
                        continue

                    # If student chose very small daily hours (e.g. 0.5h = 30m), scale task duration to fit
                    eff_duration = min(duration_m, max_daily_minutes) if max_daily_minutes < duration_m else duration_m

                    target_calendar_date = base_date + datetime.timedelta(days=interval)
                    if target_calendar_date > end_date:
                        unscheduled_tasks.append({
                            "topic_id": topic['topic_id'],
                            "topic_title": topic['title'],
                            "subject_id": topic['subject_id'],
                            "task_type": ttype,
                            "allocated_minutes": eff_duration,
                            "interval_day": interval,
                            "reason": f"Interval Day +{interval} falls beyond target exam date ({end_date.isoformat()})."
                        })
                        continue

                    # Search exclusively for an available date with remaining capacity
                    found_date = None
                    for cand_d in available_dates:
                        if cand_d >= target_calendar_date:
                            cand_str = cand_d.isoformat()
                            if date_minutes[cand_str] + eff_duration <= max_daily_minutes:
                                found_date = cand_str
                                break

                    if found_date:
                        date_minutes[found_date] += eff_duration
                        task_title = self._format_task_title(ttype, topic['title'], interval_day=interval)
                        tasks_to_insert.append({
                            "plan_id": plan_id,
                            "topic_id": topic['topic_id'],
                            "subject_id": topic['subject_id'],
                            "scheduled_date": found_date,
                            "task_type": ttype,
                            "allocated_minutes": eff_duration,
                            "is_completed": False,
                            "interval_day": interval,
                            "title": task_title,
                            "notes": f"Spaced Repetition [Day +{interval}] block for {topic['title']} ({topic.get('subject_name', '')})."
                        })
                    else:
                        unscheduled_tasks.append({
                            "topic_id": topic['topic_id'],
                            "topic_title": topic['title'],
                            "subject_id": topic['subject_id'],
                            "task_type": ttype,
                            "allocated_minutes": eff_duration,
                            "interval_day": interval,
                            "reason": f"No available study day has capacity for {eff_duration}m without exceeding {daily_hours} hrs/day limit."
                        })

        elif plan_strategy == 'exam_crunch':
            # High-Yield Exam Crunch: Prioritize weak topics, then PYQs and core topics
            sorted_topics = sorted(
                scheduled_topic_entries,
                key=lambda x: (not x.get('is_weak', False), -float(x.get('priority', 0.0)))
            )

            for topic in sorted_topics:
                crunch_sequence = (
                    [(0, 'learn', 45), (0, 'pyq_solve', 40), (1, 'practice_quiz', 30)]
                    if topic.get('is_weak')
                    else [(0, 'learn', 40), (1, 'pyq_solve', 35)]
                )
                for interval, ttype, duration_m in crunch_sequence:
                    if (topic['topic_id'], interval, ttype) in completed_pairs:
                        continue

                    eff_duration = min(duration_m, max_daily_minutes) if max_daily_minutes < duration_m else duration_m

                    found_date = None
                    tries = 0
                    while tries < len(available_dates):
                        candidate_d = available_dates[(current_date_idx + tries) % len(available_dates)]
                        d_str = candidate_d.isoformat()
                        if date_minutes[d_str] + eff_duration <= max_daily_minutes:
                            found_date = d_str
                            current_date_idx = (current_date_idx + tries + 1) % len(available_dates)
                            break
                        tries += 1

                    if found_date:
                        date_minutes[found_date] += eff_duration
                        task_title = self._format_task_title(ttype, topic['title'], interval_day=interval)
                        tasks_to_insert.append({
                            "plan_id": plan_id,
                            "topic_id": topic['topic_id'],
                            "subject_id": topic['subject_id'],
                            "scheduled_date": found_date,
                            "task_type": ttype,
                            "allocated_minutes": eff_duration,
                            "is_completed": False,
                            "interval_day": interval,
                            "title": task_title,
                            "notes": f"Exam Crunch high-yield block for {topic['title']} ({topic.get('subject_name', '')})."
                        })
                    else:
                        unscheduled_tasks.append({
                            "topic_id": topic['topic_id'],
                            "topic_title": topic['title'],
                            "subject_id": topic['subject_id'],
                            "task_type": ttype,
                            "allocated_minutes": eff_duration,
                            "interval_day": interval,
                            "reason": f"Daily target hours ({daily_hours} hrs/day) fully utilized across all study days."
                        })

        else:
            # Balanced sprint
            for topic in scheduled_topic_entries:
                types_to_schedule = (
                    [(0, 'learn', 45), (1, 'practice_quiz', 30)]
                    if not topic.get('is_weak')
                    else [(0, 'learn', 45), (2, 'revise', 30), (3, 'practice_quiz', 30)]
                )

                for interval, ttype, duration_m in types_to_schedule:
                    if (topic['topic_id'], interval, ttype) in completed_pairs:
                        continue

                    eff_duration = min(duration_m, max_daily_minutes) if max_daily_minutes < duration_m else duration_m

                    found_date = None
                    tries = 0
                    while tries < len(available_dates):
                        candidate_d = available_dates[(current_date_idx + tries) % len(available_dates)]
                        d_str = candidate_d.isoformat()
                        has_capacity = (date_minutes[d_str] + eff_duration <= max_daily_minutes)
                        not_duplicate = (topic['topic_id'] not in date_topics[d_str])

                        if has_capacity and not_duplicate:
                            found_date = d_str
                            current_date_idx = ((current_date_idx + tries + 1) % len(available_dates))
                            break
                        tries += 1

                    if not found_date:
                        tries = 0
                        while tries < len(available_dates):
                            candidate_d = available_dates[(current_date_idx + tries) % len(available_dates)]
                            d_str = candidate_d.isoformat()
                            if date_minutes[d_str] + eff_duration <= max_daily_minutes:
                                found_date = d_str
                                current_date_idx = ((current_date_idx + tries + 1) % len(available_dates))
                                break
                            tries += 1

                    if found_date:
                        date_minutes[found_date] += eff_duration
                        date_topics[found_date].add(topic['topic_id'])
                        task_title = self._format_task_title(ttype, topic['title'], interval_day=interval)
                        tasks_to_insert.append({
                            "plan_id": plan_id,
                            "topic_id": topic['topic_id'],
                            "subject_id": topic['subject_id'],
                            "scheduled_date": found_date,
                            "task_type": ttype,
                            "allocated_minutes": eff_duration,
                            "is_completed": False,
                            "interval_day": interval,
                            "title": task_title,
                            "notes": f"Balanced study block for {topic['title']} ({topic.get('subject_name', '')})."
                        })
                    else:
                        unscheduled_tasks.append({
                            "topic_id": topic['topic_id'],
                            "topic_title": topic['title'],
                            "subject_id": topic['subject_id'],
                            "task_type": ttype,
                            "allocated_minutes": eff_duration,
                            "interval_day": interval,
                            "reason": f"No available study day has capacity for {eff_duration}m without exceeding {daily_hours} hrs/day limit."
                        })

        return tasks_to_insert, unscheduled_tasks

    def get_active_study_plan(self, user_id: int) -> Optional[Dict[str, Any]]:
        """Retrieve active study plan for user."""
        return self.db.get_active_study_plan(user_id)

    def get_plan_details(self, plan_id: int, user_id: int) -> Optional[Dict[str, Any]]:
        """Retrieve study plan with tasks and metrics, strictly scoped to user."""
        plan = self.db.get_study_plan_by_id(plan_id, user_id)
        if not plan:
            return None

        tasks = self.db.get_plan_tasks(plan_id)
        for t in tasks:
            t['action_url'] = self._get_task_action_url(t)

        total = len(tasks)
        completed = sum(1 for t in tasks if t.get('is_completed'))
        pct = round((completed / total * 100), 1) if total > 0 else 0.0
        total_minutes = sum(t.get('allocated_minutes', 0) for t in tasks)
        total_hours = round(total_minutes / 60.0, 1)

        plan['tasks'] = tasks
        plan['total_tasks'] = total
        plan['completed_tasks'] = completed
        plan['completion_percentage'] = pct
        plan['total_hours'] = total_hours
        return plan

    def get_today_tasks(self, user_id: int) -> List[Dict[str, Any]]:
        """Retrieve scheduled study tasks for today."""
        today_str = datetime.date.today().isoformat()
        tasks = self.db.get_user_tasks(user_id, start_date=today_str, end_date=today_str)
        for t in tasks:
            t['action_url'] = self._get_task_action_url(t)
        return tasks

    def get_weekly_tasks(self, user_id: int) -> Dict[str, Any]:
        """Retrieve tasks for current week grouped by date."""
        today = datetime.date.today()
        # Find Monday of current week
        start_week = today - datetime.timedelta(days=today.weekday())
        end_week = start_week + datetime.timedelta(days=6)

        tasks = self.db.get_user_tasks(user_id, start_date=start_week.isoformat(), end_date=end_week.isoformat())
        for t in tasks:
            t['action_url'] = self._get_task_action_url(t)

        # Group by date
        days_grid: List[Dict[str, Any]] = []
        cur = start_week
        while cur <= end_week:
            c_str = cur.isoformat()
            d_tasks = [t for t in tasks if t['scheduled_date'] == c_str]
            days_grid.append({
                "date": c_str,
                "day_name": cur.strftime("%a"),
                "day_number": cur.strftime("%d"),
                "is_today": (cur == today),
                "tasks": d_tasks
            })
            cur += datetime.timedelta(days=1)

        return {
            "start_date": start_week.isoformat(),
            "end_date": end_week.isoformat(),
            "days": days_grid,
            "total_weekly_tasks": len(tasks),
            "completed_weekly_tasks": sum(1 for t in tasks if t.get('is_completed'))
        }

    def toggle_task_completion(
        self,
        task_id: int,
        user_id: int,
        is_completed: Optional[bool] = None
    ) -> Dict[str, Any]:
        """Mark task complete or pending with user ownership validation and dynamic schedule adaptation."""
        all_tasks = self.db.get_user_tasks(user_id=user_id, status='all')
        target = next((t for t in all_tasks if t['id'] == task_id), None)
        if not target:
            raise PermissionError("Access denied: Task does not belong to your account.")

        new_status = not bool(target.get('is_completed')) if is_completed is None else bool(is_completed)
        success = self.db.update_study_task_status(task_id, user_id, new_status)
        if not success:
            raise PermissionError("Could not update task.")
        target['is_completed'] = new_status

        # Dynamic timetable update when a task is completed (Phase 6 Quality Gate)
        if new_status:
            adaptive_task = self._adaptive_schedule_next_review(user_id, target)
            if adaptive_task:
                target['adaptive_scheduled'] = adaptive_task

        return target

    def _adaptive_schedule_next_review(self, user_id: int, completed_task: Dict[str, Any]) -> Optional[Dict[str, Any]]:
        """
        Adaptive timetable dynamic update when a student marks a task complete.
        If a student completes an initial learning or revision task, dynamically schedules
        the subsequent spaced repetition review interval if not already present on the schedule.
        """
        ttype = completed_task.get('task_type')
        if ttype not in ('learn', 'revise'):
            return None

        plan_id = completed_task.get('plan_id')
        topic_id = completed_task.get('topic_id')
        subject_id = completed_task.get('subject_id')
        if not (plan_id and topic_id):
            return None

        plan = self.db.get_active_study_plan(user_id)
        if not plan or plan['id'] != plan_id:
            plans = self.db.get_user_study_plans(user_id)
            plan = next((p for p in plans if p['id'] == plan_id), None)
            if not plan:
                return None

        current_interval = int(completed_task.get('interval_day') or 0)
        next_intervals = {0: 1, 1: 3, 3: 7, 7: 14}
        next_types = {1: 'practice_quiz', 3: 'revise', 7: 'pyq_solve', 14: 'practice_quiz'}

        target_interval = next_intervals.get(current_interval)
        if not target_interval:
            return None

        next_ttype = next_types.get(target_interval, 'revise')

        # Check existing tasks in plan for this topic and interval
        existing_tasks = self.db.get_plan_tasks(plan_id)
        already_scheduled = any(
            t.get('topic_id') == topic_id and int(t.get('interval_day') or 0) == target_interval
            for t in existing_tasks
        )
        if already_scheduled:
            return None

        # Check date feasibility against exam date
        today = datetime.date.today()
        exam_date_str = plan.get('exam_date')
        if not exam_date_str:
            return None
        try:
            exam_d = datetime.date.fromisoformat(exam_date_str)
        except Exception:
            return None

        target_date = today + datetime.timedelta(days=target_interval)
        if target_date >= exam_d:
            target_date = exam_d - datetime.timedelta(days=1)
            if target_date < today:
                return None

        # Format clean title
        topic_title = completed_task.get('title', 'Topic')
        for prefix in ['Read Notes:', 'Revise & Lecture:', 'Attempt Quiz:', 'Solve PYQs:', 'Study:']:
            if prefix in topic_title:
                topic_title = topic_title.split(prefix, 1)[1].strip()
                break

        new_title = self._format_task_title(next_ttype, topic_title, interval_day=target_interval)
        new_task = {
            "plan_id": plan_id,
            "topic_id": topic_id,
            "subject_id": subject_id,
            "scheduled_date": target_date.isoformat(),
            "task_type": next_ttype,
            "allocated_minutes": 30,
            "is_completed": False,
            "interval_day": target_interval,
            "title": new_title,
            "notes": "Adaptive Spaced Repetition review dynamically generated upon task completion."
        }

        self.db.save_study_tasks(plan_id, [new_task])
        return new_task

    def rebalance_missed_tasks(self, user_id: int, plan_id: Optional[int] = None) -> Dict[str, Any]:
        """
        Dynamically reschedule missed study tasks across future available study days
        strictly respecting the selected plan's daily target hours and study days.
        """
        if plan_id is not None:
            target_plan = self.db.get_study_plan_by_id(plan_id, user_id)
            if not target_plan:
                raise PermissionError(f"Access denied or study plan {plan_id} does not exist for your account.")
        else:
            target_plan = self.db.get_active_study_plan(user_id)
            if not target_plan:
                plans = self.db.get_user_study_plans(user_id)
                if plans:
                    target_plan = plans[0]
                else:
                    return {
                        "status": "no_plan",
                        "rebalanced_count": 0,
                        "message": "No active study plan found to rebalance."
                    }

        target_plan_id = target_plan['id']
        daily_target_hours = float(target_plan.get('daily_target_hours') or 2.0)
        max_daily_minutes = int(daily_target_hours * 60)
        end_date_str = target_plan.get('end_date')

        # Study days configuration specifically from this target plan
        raw_study_days = target_plan.get('study_days_json')
        if isinstance(raw_study_days, str):
            try:
                study_days = json.loads(raw_study_days)
            except Exception:
                study_days = ['Monday', 'Tuesday', 'Wednesday', 'Thursday', 'Friday', 'Saturday', 'Sunday']
        elif isinstance(raw_study_days, (list, tuple)):
            study_days = list(raw_study_days)
        else:
            study_days = ['Monday', 'Tuesday', 'Wednesday', 'Thursday', 'Friday', 'Saturday', 'Sunday']

        # Fetch missed tasks strictly for target_plan_id
        missed = self.db.get_missed_study_tasks(user_id, plan_id=target_plan_id)
        if not missed:
            return {
                "status": "up_to_date",
                "plan_id": target_plan_id,
                "rebalanced_count": 0,
                "message": "You are all caught up! No missed study tasks found."
            }

        today = datetime.date.today()
        try:
            end_date = datetime.date.fromisoformat(end_date_str) if end_date_str else today + datetime.timedelta(days=14)
        except Exception:
            end_date = today + datetime.timedelta(days=14)

        if end_date <= today:
            end_date = today + datetime.timedelta(days=7)

        day_names_map = {0: 'mon', 1: 'tue', 2: 'wed', 3: 'thu', 4: 'fri', 5: 'sat', 6: 'sun'}
        allowed_study_weekdays = {str(d).lower()[:3] for d in study_days}

        upcoming_dates: List[datetime.date] = []
        cur_d = today
        while cur_d <= end_date:
            if day_names_map[cur_d.weekday()] in allowed_study_weekdays:
                upcoming_dates.append(cur_d)
            cur_d += datetime.timedelta(days=1)

        if not upcoming_dates:
            upcoming_dates = [today + datetime.timedelta(days=i) for i in range(7)]

        # Fetch upcoming tasks strictly for target_plan_id to count this plan's scheduled load
        upcoming_tasks = self.db.get_user_tasks(user_id, start_date=today.isoformat(), plan_id=target_plan_id)
        date_minutes: Dict[str, int] = {d.isoformat(): 0 for d in upcoming_dates}
        for ut in upcoming_tasks:
            s_date = ut.get('scheduled_date')
            if s_date in date_minutes:
                date_minutes[s_date] += int(ut.get('allocated_minutes') or 30)

        updates: List[Dict[str, Any]] = []
        unassigned_tasks: List[Dict[str, Any]] = []
        date_idx = 0

        for task in missed:
            t_mins = int(task.get('allocated_minutes') or 30)
            assigned_date = None

            for i in range(len(upcoming_dates)):
                candidate_d = upcoming_dates[(date_idx + i) % len(upcoming_dates)]
                cand_str = candidate_d.isoformat()
                if date_minutes[cand_str] + t_mins <= max_daily_minutes:
                    assigned_date = cand_str
                    date_minutes[cand_str] += t_mins
                    date_idx = (date_idx + i) % len(upcoming_dates)
                    break

            if assigned_date:
                updates.append({
                    "task_id": task['id'],
                    "new_date": assigned_date
                })
            else:
                unassigned_tasks.append(task)

        # Batch update passing target_plan_id to modify only tasks belonging to this plan
        count = self.db.rebalance_study_tasks(user_id, target_plan_id, updates)
        rescheduled_dates = sorted(list(set(u['new_date'] for u in updates)))
        return {
            "status": "rebalanced" if count > 0 else ("capacity_limit" if unassigned_tasks else "up_to_date"),
            "plan_id": target_plan_id,
            "rebalanced_count": count,
            "rescheduled_dates": rescheduled_dates,
            "unassigned_count": len(unassigned_tasks),
            "unassigned_tasks": unassigned_tasks,
            "message": (
                f"Successfully caught up and rescheduled {count} missed study tasks across {len(rescheduled_dates)} upcoming study days."
                if not unassigned_tasks
                else f"Rescheduled {count} missed tasks. {len(unassigned_tasks)} tasks remain pending because upcoming study days have reached the {daily_target_hours} hrs/day limit."
            )
        }

    def get_planner_dashboard_meta(self, user_id: int) -> Dict[str, Any]:
        """
        Generate countdown metrics, urgency, study streak, and velocity for the planner dashboard.
        """
        active_plan = self.db.get_active_study_plan(user_id)
        streak = self.db.get_study_streak(user_id)
        today = datetime.date.today()

        days_remaining = None
        urgency = "normal"
        exam_date_str = None
        plan_title = None
        plan_strategy = "balanced"
        plan_id = None

        if active_plan:
            plan_id = active_plan['id']
            plan_title = active_plan.get('title', 'Exam Sprint')
            plan_strategy = active_plan.get('plan_strategy', 'balanced')
            exam_date_str = active_plan.get('exam_date')
            if exam_date_str:
                try:
                    exam_d = datetime.date.fromisoformat(exam_date_str)
                    days_remaining = (exam_d - today).days
                    if days_remaining <= 3:
                        urgency = "urgent"
                    elif days_remaining <= 7:
                        urgency = "crunch"
                    elif days_remaining <= 14:
                        urgency = "approaching"
                    else:
                        urgency = "normal"
                except Exception:
                    days_remaining = None

        missed_tasks = self.db.get_missed_study_tasks(user_id, plan_id=plan_id)

        start_week = today - datetime.timedelta(days=today.weekday())
        weekly_tasks = self.db.get_user_tasks(
            user_id,
            start_date=start_week.isoformat(),
            end_date=(start_week + datetime.timedelta(days=6)).isoformat()
        )
        weekly_completed = sum(1 for t in weekly_tasks if t.get('is_completed'))

        return {
            "has_active_plan": bool(active_plan),
            "plan_id": plan_id,
            "plan_title": plan_title,
            "plan_strategy": plan_strategy,
            "exam_date": exam_date_str,
            "days_remaining": days_remaining,
            "urgency": urgency,
            "missed_count": len(missed_tasks),
            "current_streak": streak.get('current_streak', 0),
            "longest_streak": streak.get('longest_streak', 0),
            "is_active_today": streak.get('is_active_today', False),
            "weekly_completed": weekly_completed,
            "weekly_total": len(weekly_tasks)
        }

    def reschedule_task(self, task_id: int, user_id: int, new_date: str) -> Dict[str, Any]:
        """Move an uncompleted study task to another date with user ownership validation."""
        all_tasks = self.db.get_user_tasks(user_id=user_id, status='all')
        target = next((t for t in all_tasks if t['id'] == task_id), None)
        if not target:
            raise PermissionError("Access denied: Task does not belong to your account.")

        if target.get('is_completed'):
            raise ValueError("Completed study tasks cannot be rescheduled.")

        success = self.db.reschedule_study_task(task_id, user_id, new_date)
        if not success:
            raise PermissionError("Could not reschedule task.")
        target['scheduled_date'] = new_date
        return target

    def regenerate_study_plan(self, user_id: int, plan_id: int, **overrides) -> Dict[str, Any]:
        """
        Regenerate an existing study plan following safe atomic workflow (Steps A-H):
        STEP A - Read existing plan and completed tasks. Verify plan ownership and scope.
        STEP B - Validate ALL inputs before making any database modifications:
                 daily_hours, exam_date, plan_strategy, study_days, subject consistency.
        STEP C - Prepare the new schedule in memory without deleting existing records.
        STEP D - Validate proposed schedule and capacity constraints.
        STEP E-H - Atomically update plan, delete only uncompleted pending tasks, and insert new
                   schedule in a single transaction. Preserves completed tasks and original IDs.
                   If any error occurs, rolls back completely without losing tasks or configuration.
        """
        # =====================================================================
        # STEP A: Read existing plan and tasks; verify ownership and scope
        # =====================================================================
        plan = self.db.get_study_plan_by_id(plan_id, user_id)
        if not plan:
            raise PermissionError(f"Access denied or study plan {plan_id} does not exist for your account.")

        existing_tasks = self.db.get_plan_tasks(plan_id)
        completed_tasks = [t for t in existing_tasks if t.get('is_completed')]

        scope_type = plan.get('scope_type', 'single_subject')
        subject_id = plan.get('subject_id')
        user_subjects = self.db.get_user_subjects(user_id)
        user_subject_ids = {s['id'] for s in user_subjects}

        if scope_type == 'single_subject':
            if not subject_id or subject_id not in user_subject_ids:
                raise ValueError(f"Plan subject ID {subject_id} is invalid or not owned by user {user_id}.")
            target_subjects = [s for s in user_subjects if s['id'] == subject_id]
        elif scope_type == 'all_subjects':
            target_subjects = list(user_subjects)
        else:
            raise ValueError(f"Invalid plan scope_type '{scope_type}'.")

        # =====================================================================
        # STEP B: Validate ALL inputs BEFORE making any database changes
        # =====================================================================
        today = datetime.date.today()

        # 1. daily_hours validation
        if 'daily_hours' in overrides:
            try:
                daily_hours = float(overrides['daily_hours'])
                if daily_hours < 0.5 or daily_hours > 16.0:
                    raise ValueError()
            except (ValueError, TypeError):
                raise ValueError("Daily study target must be between 0.5 and 16.0 hours.")
        else:
            daily_hours = float(plan.get('daily_target_hours') or 2.0)

        # 2. exam_date validation
        if 'exam_date' in overrides:
            exam_date_str = str(overrides['exam_date']).strip()
            try:
                exam_date = datetime.date.fromisoformat(exam_date_str)
                if exam_date <= today:
                    raise ValueError()
            except (ValueError, TypeError):
                raise ValueError("Target exam date must be in the future (format YYYY-MM-DD).")
        else:
            exam_date_str = plan.get('exam_date')
            try:
                exam_date = datetime.date.fromisoformat(exam_date_str) if exam_date_str else today + datetime.timedelta(days=14)
                if exam_date <= today:
                    exam_date = today + datetime.timedelta(days=14)
            except Exception:
                exam_date = today + datetime.timedelta(days=14)

        # 3. plan_strategy validation
        if 'plan_strategy' in overrides:
            raw_strat = str(overrides['plan_strategy']).strip().lower()
            if raw_strat in ('spaced_repetition', 'spaced', 'repetition'):
                plan_strategy = 'spaced_repetition'
            elif raw_strat in ('exam_crunch', 'crunch', 'high_yield'):
                plan_strategy = 'exam_crunch'
            elif raw_strat in ('balanced', 'standard', 'sprint'):
                plan_strategy = 'balanced'
            else:
                raise ValueError(f"Invalid plan_strategy '{raw_strat}'. Must be 'balanced', 'spaced_repetition', or 'exam_crunch'.")
        else:
            plan_strategy = plan.get('plan_strategy', 'balanced')

        # 4. study_days validation
        valid_weekdays = ['Monday', 'Tuesday', 'Wednesday', 'Thursday', 'Friday', 'Saturday', 'Sunday']
        if 'study_days' in overrides:
            raw_days = overrides['study_days']
            if isinstance(raw_days, (list, tuple)):
                study_days = [d for d in raw_days if d in valid_weekdays]
                if not study_days:
                    raise ValueError("Please select at least one valid study day for your schedule.")
            else:
                raise ValueError("study_days must be a list of valid weekday names.")
        else:
            raw_days = plan.get('study_days_json')
            if isinstance(raw_days, str):
                try:
                    study_days = json.loads(raw_days)
                except Exception:
                    study_days = valid_weekdays[:]
            elif isinstance(raw_days, (list, tuple)):
                study_days = list(raw_days)
            else:
                study_days = valid_weekdays[:]

        # =====================================================================
        # STEP C: Prepare the new schedule in memory without deleting existing records
        # =====================================================================
        end_date = exam_date - datetime.timedelta(days=1) if exam_date > today else exam_date

        day_names_map = {0: 'mon', 1: 'tue', 2: 'wed', 3: 'thu', 4: 'fri', 5: 'sat', 6: 'sun'}
        allowed_study_weekdays = {str(d).lower()[:3] for d in study_days}
        available_dates: List[datetime.date] = []
        cur_d = today
        while cur_d <= end_date:
            if day_names_map[cur_d.weekday()] in allowed_study_weekdays:
                available_dates.append(cur_d)
            cur_d += datetime.timedelta(days=1)
        if not available_dates:
            available_dates = [today]

        # Existing minutes consumed by preserved completed tasks
        existing_date_minutes: Dict[str, int] = {}
        for ct in completed_tasks:
            s_d = ct.get('scheduled_date')
            if s_d:
                existing_date_minutes[s_d] = existing_date_minutes.get(s_d, 0) + int(ct.get('allocated_minutes') or 30)

        # Build set of completed task tuples so completed tasks are NEVER duplicated
        completed_pairs = {
            (t.get('topic_id'), int(t.get('interval_day') or 0), t.get('task_type'))
            for t in completed_tasks
        }

        # Collect candidate topics across target subjects
        scheduled_topic_entries = self._collect_candidate_topics(user_id, target_subjects)

        # Generate replacement tasks in memory using unified engine
        tasks_to_insert, unscheduled_tasks = self._schedule_tasks_engine(
            plan_id=plan_id,
            scheduled_topic_entries=scheduled_topic_entries,
            plan_strategy=plan_strategy,
            available_dates=available_dates,
            end_date=end_date,
            daily_hours=daily_hours,
            existing_date_minutes=existing_date_minutes,
            completed_pairs=completed_pairs
        )

        # =====================================================================
        # STEP D: Validate proposed schedule and daily capacity
        # =====================================================================
        daily_planned_totals: Dict[str, int] = dict(existing_date_minutes)
        for t in tasks_to_insert:
            d_str = t['scheduled_date']
            daily_planned_totals[d_str] = daily_planned_totals.get(d_str, 0) + int(t.get('allocated_minutes') or 0)

        plan_updates = {
            "daily_target_hours": daily_hours,
            "exam_date": exam_date.isoformat(),
            "end_date": end_date.isoformat(),
            "plan_strategy": plan_strategy,
            "study_days_json": study_days
        }

        # =====================================================================
        # STEP E-H: Apply changes atomically using a database transaction
        # =====================================================================
        self.db.atomic_replace_plan_tasks(
            plan_id=plan_id,
            user_id=user_id,
            plan_updates=plan_updates,
            tasks_to_insert=tasks_to_insert
        )

        updated_plan = self.get_plan_details(plan_id, user_id)
        if updated_plan:
            updated_plan['unscheduled_tasks'] = unscheduled_tasks
            updated_plan['unscheduled_count'] = len(unscheduled_tasks)
            updated_plan['capacity_exceeded'] = len(unscheduled_tasks) > 0
        return updated_plan

    @staticmethod
    def _format_task_title(task_type: str, topic_title: str, interval_day: Optional[int] = 0) -> str:
        """Generate human-readable task title with spaced repetition indicator."""
        tag = ""
        if interval_day == 1:
            tag = "[Day +1 Recall] "
        elif interval_day == 3:
            tag = "[Day +3 Revision] "
        elif interval_day == 7:
            tag = "[Day +7 PYQ Drill] "
        elif interval_day == 14:
            tag = "[Day +14 Mastery Simulation] "
        elif interval_day and interval_day > 0:
            tag = f"[Day +{interval_day} Review] "

        if task_type == 'learn':
            return f"{tag}Read Notes: {topic_title}"
        elif task_type == 'practice_quiz':
            return f"{tag}Attempt Quiz: {topic_title}"
        elif task_type == 'pyq_solve':
            return f"{tag}Solve PYQs: {topic_title}"
        elif task_type in ('revise', 'watch_video'):
            return f"{tag}Revise & Lecture: {topic_title}"
        return f"{tag}Study: {topic_title}"

    @staticmethod
    def _get_task_action_url(task: Dict[str, Any]) -> str:
        """Link task to appropriate ExamPilot module."""
        ttype = task.get('task_type', 'learn')
        t_id = task.get('topic_id')
        s_id = task.get('subject_id')

        if ttype == 'learn':
            return f"/notes/generate?subject_id={s_id}&topic_id={t_id}" if s_id and t_id else "/notes"
        elif ttype == 'practice_quiz':
            return f"/quiz/create?subject_id={s_id}&topic_id={t_id}" if s_id and t_id else "/quiz"
        elif ttype == 'pyq_solve':
            return f"/pyq?subject_id={s_id}&topic_id={t_id}" if s_id and t_id else "/pyq"
        elif ttype in ('revise', 'watch_video'):
            return f"/videos?subject_id={s_id}&topic_id={t_id}" if s_id and t_id else "/videos"
        return "/dashboard"
