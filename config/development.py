from config.default import BaseConfig

class DevelopmentConfig(BaseConfig):
    """Configuration for local development."""
    DEBUG = True
    TESTING = False
    SESSION_COOKIE_SECURE = False
