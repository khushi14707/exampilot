import secrets
import hmac
from functools import wraps
from flask import session, request, abort

def generate_csrf_token() -> str:
    """Generate or retrieve the session-bound CSRF token."""
    if '_csrf_token' not in session:
        session['_csrf_token'] = secrets.token_hex(32)
    return session['_csrf_token']

def validate_csrf_token(token: str) -> bool:
    """Validate token against current session using constant-time comparison."""
    session_token = session.get('_csrf_token')
    if not token or not session_token:
        return False
    return hmac.compare_digest(str(token).strip(), str(session_token).strip())

def exempt_csrf(view_func):
    """Decorator to exempt specific view functions from CSRF validation."""
    @wraps(view_func)
    def decorated_view(*args, **kwargs):
        return view_func(*args, **kwargs)
    decorated_view._exempt_csrf = True
    return decorated_view

class CSRFProtect:
    """Lightweight, zero-dependency, robust CSRF protection extension for Flask."""
    
    def __init__(self, app=None):
        if app is not None:
            self.init_app(app)

    def init_app(self, app):
        @app.context_processor
        def inject_csrf_token():
            return dict(csrf_token=generate_csrf_token)

        @app.before_request
        def verify_csrf():
            if request.method not in ('POST', 'PUT', 'PATCH', 'DELETE'):
                return
            
            # Allow testing bypass if configured
            if app.config.get('TESTING') and app.config.get('WTF_CSRF_ENABLED') is False:
                return

            # Check view-level exemption
            endpoint = request.endpoint
            if endpoint:
                view_func = app.view_functions.get(endpoint)
                if view_func and getattr(view_func, '_exempt_csrf', False):
                    return

            token = (
                request.form.get('csrf_token') or
                request.headers.get('X-CSRFToken') or
                request.headers.get('X-CSRF-Token')
            )
            
            if not token and request.is_json:
                json_data = request.get_json(silent=True) or {}
                token = json_data.get('csrf_token')

            if not token or not validate_csrf_token(token):
                abort(400, description="CSRF validation failed: Token missing or invalid.")
