import re
import os
from werkzeug.utils import secure_filename

EMAIL_REGEX = re.compile(r'^[a-zA-Z0-9_.+-]+@[a-zA-Z0-9-]+\.[a-zA-Z0-9-.]+$')

def validate_email(email: str) -> bool:
    """Validate email address format."""
    if not email or len(email) > 254:
        return False
    return bool(EMAIL_REGEX.match(email.strip()))

def validate_password(password: str) -> tuple[bool, str]:
    """Validate password strength."""
    if not password:
        return False, "Password cannot be empty."
    if len(password) < 6:
        return False, "Password must be at least 6 characters long."
    if len(password) > 128:
        return False, "Password cannot exceed 128 characters."
    return True, ""

def sanitize_text(text: str, max_length: int = 500) -> str:
    """Clean and constrain user-supplied text inputs."""
    if not text:
        return ""
    cleaned = text.strip()
    return cleaned[:max_length]

def validate_pdf_filename(filename: str) -> tuple[bool, str]:
    """Sanitize and validate an uploaded filename ensuring it is a safe PDF or supported image."""
    if not filename:
        return False, "No filename provided."
    safe_name = secure_filename(filename)
    if not safe_name:
        return False, "Invalid filename."
    ext = os.path.splitext(safe_name)[1].lower()
    allowed = ('.pdf', '.png', '.jpg', '.jpeg', '.webp')
    if ext not in allowed:
        return False, f"Unsupported file extension '{ext}'. Only PDF and image documents (PNG, JPG, JPEG) are accepted."
    return True, safe_name
