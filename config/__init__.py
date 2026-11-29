import os
from dotenv import load_dotenv

# Load .env file automatically
load_dotenv(os.path.join(os.path.abspath(os.path.join(os.path.dirname(__file__), '..')), '.env'))

from config.development import DevelopmentConfig
from config.production import ProductionConfig

def validate_production_secret_key(secret):
    """Validate that production SECRET_KEY is set and does not contain weak keywords."""
    if not secret or len(str(secret)) < 16 or any(bad in str(secret).lower() for bad in ('dev', 'default', 'change')):
        raise ValueError(
            "Production SECRET_KEY must be a cryptographically secure value "
            "and must not contain 'dev', 'default', or 'change'."
        )
    return True

def get_config():
    """Retrieve active configuration class based on FLASK_ENV."""
    env = os.environ.get('FLASK_ENV', 'development').lower()
    if env == 'production':
        validate_production_secret_key(os.environ.get('SECRET_KEY'))
        return ProductionConfig
    return DevelopmentConfig
