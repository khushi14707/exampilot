import time
from typing import Optional
from urllib.parse import urlsplit
from flask import Blueprint, render_template, request, redirect, url_for, flash, current_app
from flask_login import login_user, logout_user, login_required, current_user

auth_bp = Blueprint('auth', __name__, url_prefix='/auth')

# In-memory rate limiting dictionary: key -> {"count": int, "lockout_until": float}
_login_failed_attempts = {}

def _check_rate_limit(key: str) -> Optional[int]:
    """Return remaining lockout seconds if locked, else None."""
    now = time.time()
    record = _login_failed_attempts.get(key)
    if not record:
        return None
    if record.get("lockout_until", 0) > now:
        return int(record["lockout_until"] - now)
    if record.get("lockout_until", 0) <= now and record.get("count", 0) >= 5:
        _login_failed_attempts.pop(key, None)
    return None

def _record_failed_attempt(key: str):
    """Record a failed login attempt and set 5-minute lockout on 5th failure."""
    now = time.time()
    record = _login_failed_attempts.get(key, {"count": 0, "lockout_until": 0})
    record["count"] += 1
    if record["count"] >= 5:
        record["lockout_until"] = now + 300  # 5 minutes
    _login_failed_attempts[key] = record

def _clear_failed_attempts(key: str):
    """Clear failed attempts on successful login."""
    _login_failed_attempts.pop(key, None)

def is_safe_redirect_url(target: Optional[str]) -> bool:
    """
    Ensure the target URL is a safe local relative path.
    Prevents open redirect vulnerabilities via protocol-relative URLs (e.g. '//evil.com'),
    backslashes (e.g. '/\\evil.com'), and external schemes.
    """
    if not target or not isinstance(target, str):
        return False
    target = target.strip()
    if not target.startswith('/') or target.startswith('//') or target.startswith('/\\'):
        return False
    try:
        parsed = urlsplit(target)
        return not parsed.scheme and not parsed.netloc
    except Exception:
        return False

@auth_bp.route('/register', methods=['GET', 'POST'])
def register():
    if current_user.is_authenticated:
        return redirect(url_for('main.dashboard'))

    if request.method == 'POST':
        auth_service = current_app.auth_service
        success, user, message = auth_service.register(request.form)
        if success and user:
            login_user(user)
            flash("Welcome to ExamPilot! Your account has been created.", "success")
            return redirect(url_for('main.dashboard'))
        else:
            flash(message, "danger")

    return render_template('auth/register.html')

@auth_bp.route('/login', methods=['GET', 'POST'])
def login():
    if current_user.is_authenticated:
        return redirect(url_for('main.dashboard'))

    if request.method == 'POST':
        email = request.form.get('email', '').strip()
        password = request.form.get('password', '')
        client_ip = request.remote_addr or 'unknown'
        rate_key = f"{email.lower()}:{client_ip}"

        remaining = _check_rate_limit(rate_key)
        if remaining:
            minutes = (remaining // 60) + (1 if remaining % 60 else 0)
            flash(f"Too many failed login attempts. Please try again in {minutes} minute(s).", "danger")
            return render_template('auth/login.html'), 429

        auth_service = current_app.auth_service
        success, user, message = auth_service.authenticate(email, password)
        if success and user:
            _clear_failed_attempts(rate_key)
            remember = request.form.get('remember_me') in ('1', 'true', 'on', 'yes')
            login_user(user, remember=remember)
            flash("Logged in successfully.", "success")
            next_url = request.args.get('next')
            if is_safe_redirect_url(next_url):
                return redirect(next_url)
            return redirect(url_for('main.dashboard'))
        else:
            _record_failed_attempt(rate_key)
            remaining_now = _check_rate_limit(rate_key)
            if remaining_now:
                flash("Too many failed login attempts. Account temporarily locked for 5 minutes.", "danger")
                return render_template('auth/login.html'), 429
            flash(message, "danger")

    return render_template('auth/login.html')

@auth_bp.route('/logout', methods=['POST'])
@login_required
def logout():
    logout_user()
    flash("You have been signed out.", "info")
    return redirect(url_for('auth.login'))

@auth_bp.route('/profile', methods=['GET', 'POST'])
@login_required
def profile():
    auth_service = current_app.auth_service
    if request.method == 'POST':
        success, message = auth_service.update_profile(current_user.id, request.form)
        if success:
            flash(message, "success")
        else:
            flash(message, "danger")
        return redirect(url_for('auth.profile'))

    user_data = current_app.db_adapter.get_user_by_id(current_user.id)
    return render_template('profile.html', user=user_data)
