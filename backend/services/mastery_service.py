from typing import Dict, Any, List, Optional
from backend.adapters.database.base import BaseDatabaseAdapter

class MasteryService:
    """Service managing topic mastery calculations, self-assessments, and weak topic radar."""

    def __init__(self, db_adapter: BaseDatabaseAdapter):
        self.db = db_adapter

    def update_mastery(
        self,
        user_id: int,
        *args,
        subject_id: Optional[int] = None,
        topic_id: Optional[int] = None,
        assessed_result_pct: Optional[float] = None,
        confidence_rating: Optional[int] = None,
        **kwargs
    ) -> Dict[str, Any]:
        """
        Update topic mastery using the exponential moving average formula:
        new_mastery = 0.7 * old_mastery + 0.3 * result
        If first assessment, initialises directly to result.
        """
        if len(args) == 2:
            topic_id = args[0]
            assessed_result_pct = args[1]
        elif len(args) == 3:
            subject_id = args[0]
            topic_id = args[1]
            assessed_result_pct = args[2]

        if topic_id is None and 'topic_id' in kwargs:
            topic_id = kwargs['topic_id']
        if assessed_result_pct is None and 'assessed_result_pct' in kwargs:
            assessed_result_pct = kwargs['assessed_result_pct']
        if subject_id is None and 'subject_id' in kwargs:
            subject_id = kwargs['subject_id']

        if subject_id is None and topic_id is not None:
            topic = self.db.get_topic_by_id(topic_id)
            if topic:
                subject_id = topic.get('subject_id')

        result = max(0.0, min(100.0, float(assessed_result_pct or 0.0)))
        existing = self.db.get_topic_mastery(user_id, topic_id)

        if existing and existing.get('mastery_score') is not None and existing.get('total_attempts', 0) > 0:
            old_mastery = float(existing['mastery_score'])
            new_mastery = round((0.7 * old_mastery) + (0.3 * result), 1)
        else:
            new_mastery = round(result, 1)

        # Retrieve topic importance from Phase 3 if available
        importance_score = None
        try:
            imp_list = self.db.get_subject_topic_importance(subject_id)
            for imp in imp_list:
                if imp['topic_id'] == topic_id and imp.get('importance_score') is not None:
                    importance_score = float(imp['importance_score'])
                    break
        except Exception:
            importance_score = None

        # Weak topic determination: mastery < 60
        new_mastery = max(0.0, min(100.0, new_mastery))
        is_weak = bool(new_mastery < 60.0)

        # Priority formula: priority_score = importance_score * (1 - mastery_score / 100)
        effective_imp = importance_score if importance_score is not None else 50.0
        priority_score = round(effective_imp * (1.0 - (new_mastery / 100.0)), 2)

        return self.db.update_topic_mastery_record(
            user_id=user_id,
            subject_id=subject_id,
            topic_id=topic_id,
            mastery_score=new_mastery,
            is_weak=is_weak,
            weak_priority_score=priority_score,
            result_score=result,
            confidence_rating=confidence_rating
        )

    def record_self_assessment(
        self,
        user_id: int,
        *args,
        subject_id: Optional[int] = None,
        topic_id: Optional[int] = None,
        rating: Optional[str] = None,
        assessment_level: Optional[str] = None,
        **kwargs
    ) -> Dict[str, Any]:
        """
        Map self-assessment rating:
        - 'know_it' -> 100
        - 'partially_know_it' / 'partial' -> 50
        - 'dont_know_it' / 'dont_know' -> 0
        """
        if len(args) == 2:
            topic_id = args[0]
            rating = args[1]
        elif len(args) == 3:
            subject_id = args[0]
            topic_id = args[1]
            rating = args[2]

        r = rating or assessment_level or kwargs.get('rating') or kwargs.get('assessment_level') or 'partial'
        r_str = str(r).strip().lower()

        mapping = {
            'know_it': 100.0,
            'strong': 100.0,
            'partially_know_it': 50.0,
            'partial': 50.0,
            'dont_know_it': 0.0,
            'dont_know': 0.0
        }
        score = mapping.get(r_str, 50.0)
        confidence = 5 if score >= 80.0 else (3 if score >= 40.0 else 1)

        if subject_id is None and topic_id is not None:
            topic = self.db.get_topic_by_id(topic_id)
            if topic:
                subject_id = topic.get('subject_id')

        return self.update_mastery(
            user_id=user_id,
            subject_id=subject_id,
            topic_id=topic_id,
            assessed_result_pct=score,
            confidence_rating=confidence
        )

    def get_topic_mastery(self, user_id: int, topic_id: int) -> Optional[Dict[str, Any]]:
        """Fetch a single topic's mastery status."""
        return self.db.get_topic_mastery(user_id, topic_id)

    def get_user_subject_mastery(self, user_id: int, subject_id: Optional[int] = None) -> List[Dict[str, Any]]:
        """List assessed topic mastery for a subject or all subjects."""
        records = self.db.get_user_subject_mastery(user_id, subject_id)
        for r in records:
            r['category'] = self._get_mastery_category(r.get('mastery_score', 0))
        return records

    def get_weak_topics_radar(self, user_id: int, subject_id: Optional[int] = None) -> List[Dict[str, Any]]:
        """
        Identify and rank weak topics by calculated priority score.
        Includes reason for recommendation.
        """
        weak_list = self.db.get_weak_topics(user_id, subject_id)
        for w in weak_list:
            m_score = w.get('mastery_score', 0.0)
            imp_score = w.get('importance_score')
            has_pyq = (imp_score is not None)
            w['has_pyq_data'] = has_pyq
            w['category'] = self._get_mastery_category(m_score)
            w['mastery_category'] = w['category']
            w['priority_score'] = w.get('weak_priority_score', 0.0)
            
            # Recommendation reasoning grounded in measured records
            if has_pyq and imp_score >= 70.0 and m_score < 40.0:
                reason = f"High PYQ exam importance ({int(imp_score)}/100) with critical mastery deficit ({int(m_score)}%). Urgent priority."
            elif has_pyq and imp_score >= 60.0 and m_score < 60.0:
                reason = f"Frequently tested in previous exams ({int(imp_score)}/100 importance) with below-target accuracy ({int(m_score)}%)."
            elif m_score < 40.0:
                reason = f"Diagnostic assessment shows mastery deficit ({int(m_score)}%). Practice recommended."
            else:
                reason = f"Mastery developing ({int(m_score)}%). Additional revision needed for exam readiness."

            w['reason'] = reason
            w['recommendation_reason'] = f"Remediation recommended: {reason}"

        return weak_list

    def get_unassessed_syllabus_topics(self, user_id: int, subject_id: int) -> List[Dict[str, Any]]:
        """Return syllabus topics for a subject that have not yet been evaluated."""
        all_units = self.db.get_subject_syllabus_tree(subject_id)
        assessed = self.db.get_user_subject_mastery(user_id, subject_id)
        assessed_topic_ids = {a['topic_id'] for a in assessed}

        unassessed: List[Dict[str, Any]] = []
        for u in all_units:
            for t in u.get('topics', []):
                if t['id'] not in assessed_topic_ids:
                    unassessed.append({
                        "id": t['id'],
                        "topic_id": t['id'],
                        "title": t['title'],
                        "topic_title": t['title'],
                        "unit_number": u['unit_number'],
                        "unit_title": u['title'],
                        "difficulty_level": t.get('difficulty_level', 'medium'),
                        "status": "Not Assessed"
                    })
        return unassessed

    @staticmethod
    def _get_mastery_category(score: float) -> str:
        """Categorize 0-100 mastery score."""
        s = float(score)
        if s >= 80:
            return "Strong"
        elif s >= 60:
            return "Developing"
        elif s >= 40:
            return "Weak"
        else:
            return "Needs Improvement"
