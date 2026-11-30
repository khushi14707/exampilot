import os
from datetime import timedelta

class BaseConfig:
    """Base configuration loaded across all environments."""
    BASE_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), '..'))
    
    # Application Security
    SECRET_KEY = os.environ.get('SECRET_KEY', 'exampilot-default-dev-secret-key-change-in-prod')
    PERMANENT_SESSION_LIFETIME = timedelta(seconds=int(os.environ.get('PERMANENT_SESSION_LIFETIME', 604800)))
    SESSION_COOKIE_HTTPONLY = os.environ.get('SESSION_COOKIE_HTTPONLY', 'True').lower() in ('true', '1', 'yes')
    SESSION_COOKIE_SAMESITE = os.environ.get('SESSION_COOKIE_SAMESITE', 'Lax')
    SESSION_COOKIE_SECURE = os.environ.get('SESSION_COOKIE_SECURE', 'False').lower() in ('true', '1', 'yes')
    
    # Adapter Backends
    DATABASE_BACKEND = os.environ.get('DATABASE_BACKEND', 'sqlite').lower()
    DATABASE_PATH = os.environ.get('DATABASE_PATH', os.path.join(BASE_DIR, 'exampilot.db'))
    CLOUDANT_API_KEY = os.environ.get('CLOUDANT_API_KEY', '')
    CLOUDANT_URL = os.environ.get('CLOUDANT_URL', '')
    CLOUDANT_DB_NAME = os.environ.get('CLOUDANT_DB_NAME', 'exampilot_db')
    
    STORAGE_BACKEND = os.environ.get('STORAGE_BACKEND', 'local').lower()
    UPLOAD_FOLDER = os.path.join(BASE_DIR, os.environ.get('UPLOAD_FOLDER', 'uploads'))
    MAX_CONTENT_LENGTH = 32 * 1024 * 1024  # 32 MB max upload limit
    
    AI_BACKEND = os.environ.get('AI_BACKEND', 'local').lower()
    VECTOR_STORE_PATH = os.path.join(BASE_DIR, os.environ.get('VECTOR_STORE_PATH', 'vector_store'))
    
    # Optional External Integrations
    YOUTUBE_API_KEY = os.environ.get('YOUTUBE_API_KEY')
