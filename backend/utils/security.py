from werkzeug.security import generate_password_hash, check_password_hash

def hash_password(password: str) -> str:
    """Hash password using PBKDF2 with SHA-256 and secure salt."""
    if not password or len(password) < 6:
        raise ValueError("Password must be at least 6 characters long.")
    return generate_password_hash(password, method='pbkdf2:sha256:260000')

def verify_password(password: str, password_hash: str) -> bool:
    """Verify raw password against stored hash with timing attack resistance."""
    if not password or not password_hash:
        return False
    return check_password_hash(password_hash, password)
