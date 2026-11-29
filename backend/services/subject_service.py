from typing import List, Dict, Any, Optional
from backend.adapters.database.base import BaseDatabaseAdapter
from backend.utils.validators import sanitize_text

DEFAULT_SUBJECT_COLORS = [
    '#4F46E5', # Indigo
    '#0EA5E9', # Sky Blue
    '#10B981', # Emerald
    '#F59E0B', # Amber
    '#8B5CF6', # Purple
    '#EC4899', # Pink
    '#14B8A6', # Teal
    '#F97316', # Orange
]

class SubjectService:
    """Service layer managing academic subjects and curricula for school & college students."""

    def __init__(self, db_adapter: BaseDatabaseAdapter):
        self.db = db_adapter

    def get_user_subjects(self, user_id: int) -> List[Dict[str, Any]]:
        """Get all subjects for a student. Auto-seeds default subjects for school students if student has none."""
        subjects = self.db.get_user_subjects(user_id)
        if not subjects:
            user = self.db.get_user_by_id(user_id)
            # Only auto-seed standard major subjects for school students; college students start clean with 0 subjects
            if user and user.get('education_level') == 'school':
                self._auto_seed_initial_subjects(user_id)
                subjects = self.db.get_user_subjects(user_id)
        return subjects

    def get_subject(self, subject_id: int, user_id: int) -> Optional[Dict[str, Any]]:
        return self.db.get_subject_by_id(subject_id, user_id)

    def create_subject(
        self,
        user_id: int,
        name: str,
        code: str = '',
        description: str = '',
        target_score: int = 85,
        color_code: Optional[str] = None
    ) -> Dict[str, Any]:
        clean_name = sanitize_text(name, 100)
        if not clean_name:
            raise ValueError("Subject name cannot be empty.")
        clean_code = sanitize_text(code, 30)
        clean_desc = sanitize_text(description, 300)
        
        # Pick color code
        if not color_code or color_code not in DEFAULT_SUBJECT_COLORS:
            existing = self.db.get_user_subjects(user_id)
            color_index = len(existing) % len(DEFAULT_SUBJECT_COLORS)
            color_code = DEFAULT_SUBJECT_COLORS[color_index]

        return self.db.create_subject(
            user_id=user_id,
            name=clean_name,
            code=clean_code,
            description=clean_desc,
            target_score=max(1, min(100, int(target_score or 85))),
            color_code=color_code
        )

    def delete_subject(self, subject_id: int, user_id: int) -> bool:
        return self.db.delete_subject(subject_id, user_id)

    def _auto_seed_initial_subjects(self, user_id: int) -> None:
        """Seed initial academic subjects based on student profile curriculum tier."""
        user = self.db.get_user_by_id(user_id)
        if not user:
            return

        # Check if user entered subjects in profile branch field during school registration
        branch_text = user.get('branch', '')
        if user.get('education_level') == 'school' and branch_text and ',' in branch_text:
            items = [s.strip() for s in branch_text.split(',') if s.strip()]
            for idx, item in enumerate(items[:6]):
                color = DEFAULT_SUBJECT_COLORS[idx % len(DEFAULT_SUBJECT_COLORS)]
                self.db.create_subject(user_id, item, code=f"SCH-{idx+1:02d}", color_code=color)
            return

        if user.get('education_level') == 'school':
            cls = user.get('school_class', '10')
            stream = user.get('stream', '')
            if cls in ('11', '12'):
                if stream == 'Science':
                    initial = [("Physics", "PHY-12"), ("Chemistry", "CHEM-12"), ("Mathematics", "MATH-12"), ("English Core", "ENG-12")]
                elif stream == 'Commerce':
                    initial = [("Accountancy", "ACC-12"), ("Business Studies", "BST-12"), ("Economics", "ECO-12"), ("English Core", "ENG-12")]
                elif stream == 'Arts/Humanities':
                    initial = [("History", "HIST-12"), ("Political Science", "POL-12"), ("Geography", "GEO-12"), ("English Core", "ENG-12")]
                else:
                    initial = [("General Science", "SCI-12"), ("Mathematics", "MATH-12"), ("English", "ENG-12")]
            else:
                initial = [("Mathematics", f"MATH-0{cls}"), ("Science", f"SCI-0{cls}"), ("Social Science", f"SST-0{cls}"), ("English", f"ENG-0{cls}")]
        else:
            # College students start with 0 subjects initially
            return

        for idx, (name, code) in enumerate(initial):
            color = DEFAULT_SUBJECT_COLORS[idx % len(DEFAULT_SUBJECT_COLORS)]
            self.db.create_subject(user_id, name, code=code, color_code=color)
