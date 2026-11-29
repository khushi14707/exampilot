from flask_login import UserMixin
from typing import Dict, Any, Optional

class User(UserMixin):
    """User entity representing an authenticated school or college student."""

    def __init__(
        self,
        id: int,
        email: str,
        full_name: str,
        education_level: str = 'college',
        school_class: str = '',
        board: str = '',
        stream: str = '',
        degree_course: str = '',
        college: str = '',
        branch: str = '',
        semester: int = 1,
        target_exam_date: Optional[str] = None,
        learning_level: str = 'intermediate',
        notes_style: str = 'exam_oriented',
        explanation_format: str = 'both',
        content_language: str = 'en',
        preferred_language: str = 'en',
        study_hours_per_day: float = 3.0,
        theme: str = 'light',
        is_active: bool = True,
        created_at: Optional[str] = None,
        updated_at: Optional[str] = None
    ):
        self.id = id
        self.email = email
        self.full_name = full_name
        self.education_level = education_level or 'college'
        self.school_class = school_class or ''
        self.board = board or ''
        self.stream = stream or ''
        self.degree_course = degree_course or ''
        self.college = college or ''
        self.branch = branch or ''
        self.semester = semester or 1
        self.target_exam_date = target_exam_date
        self.learning_level = learning_level or 'intermediate'
        self.notes_style = notes_style or 'exam_oriented'
        self.explanation_format = explanation_format or 'both'
        self.content_language = content_language or preferred_language or 'en'
        self.preferred_language = self.content_language
        self.study_hours_per_day = study_hours_per_day or 3.0
        self.theme = theme or 'light'
        self._is_active = is_active
        self.created_at = created_at
        self.updated_at = updated_at

    @property
    def is_active(self) -> bool:
        return bool(self._is_active)

    @property
    def is_school_student(self) -> bool:
        return self.education_level == 'school'

    @property
    def academic_summary(self) -> str:
        """Dynamic academic summary formatted specifically for school or college student."""
        if self.is_school_student:
            parts = [f"Class {self.school_class}" if self.school_class else "School Student"]
            if self.school_class in ('11', '12') and self.stream:
                parts.append(f"({self.stream})")
            if self.board:
                parts.append(f"• {self.board} Board")
            if self.college:
                parts.append(f"• {self.college}")
            return " ".join(parts)
        else:
            degree_part = f"{self.degree_course}" if self.degree_course else "College Student"
            if self.branch:
                degree_part += f" ({self.branch})"
            sem_part = f"Semester {self.semester}" if self.semester else ""
            college_part = f"• {self.college}" if self.college else ""
            return f"{degree_part} • {sem_part} {college_part}".strip(" •")

    def get_id(self) -> str:
        return str(self.id)

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> 'User':
        content_lang = data.get('content_language') or data.get('preferred_language', 'en')
        return cls(
            id=data['id'],
            email=data['email'],
            full_name=data['full_name'],
            education_level=data.get('education_level', 'college'),
            school_class=data.get('school_class', ''),
            board=data.get('board', ''),
            stream=data.get('stream', ''),
            degree_course=data.get('degree_course', ''),
            college=data.get('college', ''),
            branch=data.get('branch', ''),
            semester=data.get('semester', 1),
            target_exam_date=data.get('target_exam_date'),
            learning_level=data.get('learning_level', 'intermediate'),
            notes_style=data.get('notes_style', 'exam_oriented'),
            explanation_format=data.get('explanation_format', 'both'),
            content_language=content_lang,
            preferred_language=content_lang,
            study_hours_per_day=float(data.get('study_hours_per_day', 3.0)),
            theme=data.get('theme', 'light'),
            is_active=bool(data.get('is_active', 1)),
            created_at=data.get('created_at'),
            updated_at=data.get('updated_at')
        )

    def to_dict(self) -> Dict[str, Any]:
        return {
            "id": self.id,
            "email": self.email,
            "full_name": self.full_name,
            "education_level": self.education_level,
            "school_class": self.school_class,
            "board": self.board,
            "stream": self.stream,
            "degree_course": self.degree_course,
            "college": self.college,
            "branch": self.branch,
            "semester": self.semester,
            "target_exam_date": self.target_exam_date,
            "learning_level": self.learning_level,
            "notes_style": self.notes_style,
            "explanation_format": self.explanation_format,
            "content_language": self.content_language,
            "preferred_language": self.preferred_language,
            "study_hours_per_day": self.study_hours_per_day,
            "theme": self.theme,
            "is_active": self.is_active,
            "created_at": self.created_at,
            "updated_at": self.updated_at
        }
