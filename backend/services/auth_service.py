from typing import Tuple, Optional, Dict, Any
from backend.adapters.database.base import BaseDatabaseAdapter
from backend.models.user import User
from backend.utils.security import hash_password, verify_password
from backend.utils.validators import validate_email, validate_password, sanitize_text

class AuthService:
    """Service layer coordinating user identity, security checks, and profiles."""

    def __init__(self, db_adapter: BaseDatabaseAdapter):
        self.db = db_adapter

    def register(self, form_data: Dict[str, Any]) -> Tuple[bool, Optional[User], str]:
        email = (form_data.get('email') or '').strip().lower()
        password = form_data.get('password', '')
        full_name = sanitize_text(form_data.get('full_name', ''), max_length=100)

        if not validate_email(email):
            return False, None, "Please provide a valid email address."

        is_valid_pw, pw_msg = validate_password(password)
        if not is_valid_pw:
            return False, None, pw_msg

        if not full_name:
            return False, None, "Full name is required."

        # Verify uniqueness
        existing = self.db.get_user_by_email(email)
        if existing:
            return False, None, "An account with this email address already exists."

        # Secure password hashing
        pwd_hash = hash_password(password)

        education_level = form_data.get('education_level', 'college')
        if education_level not in ('school', 'college'):
            education_level = 'college'

        school_class = ''
        board = ''
        stream = ''
        degree_course = ''
        branch = ''
        semester = 1
        college = sanitize_text(form_data.get('college', ''), 120)

        if education_level == 'school':
            raw_class = str(form_data.get('school_class', '')).strip()
            if raw_class in ('9', '10', '11', '12'):
                school_class = raw_class
            board = sanitize_text(form_data.get('board', ''), 50)
            # Only Class 11 and 12 have a stream
            if school_class in ('11', '12'):
                stream = sanitize_text(form_data.get('stream', ''), 50)
            else:
                stream = ''
            # For school students, record subjects in branch field
            branch = sanitize_text(form_data.get('subjects') or form_data.get('branch', ''), 120)
        else:
            degree_course = sanitize_text(form_data.get('degree_course', ''), 50)
            branch = sanitize_text(form_data.get('branch', ''), 80)
            try:
                semester = int(form_data.get('semester', 1) or 1)
            except ValueError:
                semester = 1

        content_lang = form_data.get('content_language') or form_data.get('preferred_language', 'en')
        if content_lang not in ('en', 'simple_en', 'hi', 'hinglish'):
            content_lang = 'en'

        user_data = {
            "email": email,
            "password_hash": pwd_hash,
            "full_name": full_name,
            "education_level": education_level,
            "school_class": school_class,
            "board": board,
            "stream": stream,
            "degree_course": degree_course,
            "college": college,
            "branch": branch,
            "semester": semester,
            "target_exam_date": form_data.get('target_exam_date') or None,
            "learning_level": form_data.get('learning_level', 'intermediate'),
            "notes_style": form_data.get('notes_style', 'exam_oriented'),
            "explanation_format": form_data.get('explanation_format', 'both'),
            "content_language": content_lang,
            "preferred_language": content_lang,
            "study_hours_per_day": float(form_data.get('study_hours_per_day', 3.0) or 3.0),
            "theme": form_data.get('theme', 'light')
        }

        created = self.db.create_user(user_data)
        if not created:
            return False, None, "Database error: Could not complete registration."

        return True, User.from_dict(created), "Registration successful."

    def authenticate(self, email: str, password: str) -> Tuple[bool, Optional[User], str]:
        clean_email = (email or '').strip().lower()
        if not clean_email or not password:
            return False, None, "Email and password are required."

        user_dict = self.db.get_user_by_email(clean_email)
        if not user_dict:
            return False, None, "Invalid email or password."

        if not user_dict.get('is_active', 1):
            return False, None, "This account is currently deactivated."

        if not verify_password(password, user_dict.get('password_hash', '')):
            return False, None, "Invalid email or password."

        return True, User.from_dict(user_dict), "Authentication successful."

    def get_user_by_id(self, user_id: int) -> Optional[User]:
        user_dict = self.db.get_user_by_id(user_id)
        if user_dict:
            return User.from_dict(user_dict)
        return None

    def update_profile(self, user_id: int, form_data: Dict[str, Any]) -> Tuple[bool, str]:
        preferences = {}
        for field in [
            'education_level', 'school_class', 'board', 'stream', 'degree_course',
            'learning_level', 'notes_style', 'explanation_format',
            'content_language', 'preferred_language', 'theme', 'college', 'branch'
        ]:
            if field in form_data:
                preferences[field] = sanitize_text(form_data[field], 100)

        # Clear stream if class is 9 or 10
        if preferences.get('education_level') == 'school':
            if preferences.get('school_class') in ('9', '10'):
                preferences['stream'] = ''
            if 'subjects' in form_data:
                preferences['branch'] = sanitize_text(form_data['subjects'], 120)

        # Synchronize content_language and preferred_language
        if 'content_language' in preferences:
            preferences['preferred_language'] = preferences['content_language']
        elif 'preferred_language' in preferences:
            preferences['content_language'] = preferences['preferred_language']

        if 'study_hours_per_day' in form_data and form_data['study_hours_per_day']:
            try:
                preferences['study_hours_per_day'] = float(form_data['study_hours_per_day'])
            except ValueError:
                pass

        if 'semester' in form_data and form_data['semester']:
            try:
                preferences['semester'] = int(form_data['semester'])
            except ValueError:
                pass

        if 'target_exam_date' in form_data:
            preferences['target_exam_date'] = form_data['target_exam_date'] or None

        success = self.db.update_user_preferences(user_id, preferences)
        if success:
            return True, "Profile and learning preferences updated successfully."
        return False, "Failed to update profile."
