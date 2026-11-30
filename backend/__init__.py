import os
from flask import Flask, render_template, request, jsonify
from flask_login import LoginManager

from config import get_config
from backend.utils.csrf import CSRFProtect
from backend.adapters.database.sqlite_adapter import SQLiteDatabaseAdapter
from backend.adapters.database.cloudant_adapter import CloudantDatabaseAdapter
from backend.adapters.storage.local_storage_adapter import LocalStorageAdapter
from backend.adapters.ai.local_rag_adapter import LocalRAGAdapter
from backend.services.auth_service import AuthService
from backend.services.subject_service import SubjectService
from backend.services.document_service import DocumentService
from backend.services.tutor_service import TutorService
from backend.services.syllabus_service import SyllabusService
from backend.services.pyq_service import PYQService
from backend.services.notes_service import NotesService
from backend.services.video_service import VideoService
from backend.services.mastery_service import MasteryService
from backend.services.quiz_service import QuizService
from backend.services.planner_service import PlannerService
from backend.routes.auth_routes import auth_bp
from backend.routes.main_routes import main_bp

def create_app(config_class=None) -> Flask:
    """Application factory for ExamPilot."""
    base_dir = os.path.abspath(os.path.join(os.path.dirname(__file__), '..'))
    template_dir = os.path.join(base_dir, 'frontend', 'templates')
    static_dir = os.path.join(base_dir, 'frontend', 'static')

    app = Flask(
        __name__,
        template_folder=template_dir,
        static_folder=static_dir
    )

    # Load configuration
    if config_class is None:
        config_class = get_config()
    app.config.from_object(config_class)

    # Validate production SECRET_KEY on startup
    flask_env = os.environ.get('FLASK_ENV', 'development').lower()
    is_prod = flask_env == 'production' or (
        isinstance(config_class, type) and config_class.__name__ == 'ProductionConfig'
    )
    if is_prod:
        secret = app.config.get('SECRET_KEY')
        if not secret or any(bad in str(secret).lower() for bad in ('dev', 'default', 'change')):
            raise ValueError(
                "Production SECRET_KEY must be a cryptographically secure value "
                "and must not contain 'dev', 'default', or 'change'."
            )

    # Initialize CSRF Protection
    csrf = CSRFProtect()
    csrf.init_app(app)

    # Initialize Adapters with strict validation
    db_backend = str(app.config.get('DATABASE_BACKEND') or 'sqlite').strip().lower()
    cloudant_key = app.config.get('CLOUDANT_API_KEY')
    cloudant_url = app.config.get('CLOUDANT_URL')

    if db_backend == 'cloudant' or (cloudant_key and cloudant_url):
        db_adapter = CloudantDatabaseAdapter(
            api_key=cloudant_key,
            url=cloudant_url,
            db_name=app.config.get('CLOUDANT_DB_NAME', 'exampilot_db'),
            sqlite_path=app.config['DATABASE_PATH']
        )
    elif db_backend == 'sqlite':
        db_adapter = SQLiteDatabaseAdapter(app.config['DATABASE_PATH'])
    else:
        raise ValueError(
            f"Unsupported DATABASE_BACKEND '{db_backend}'. "
            f"ExamPilot currently supports 'sqlite' and 'cloudant' backends."
        )
    
    # Bootstrap schema non-destructively
    db_adapter.initialize_schema()

    storage_backend = str(app.config.get('STORAGE_BACKEND') or 'local').strip().lower()
    if storage_backend == 'local':
        storage_adapter = LocalStorageAdapter(app.config['UPLOAD_FOLDER'])
    else:
        raise ValueError(
            f"Unsupported STORAGE_BACKEND '{storage_backend}'. "
            f"ExamPilot currently supports 'local' storage in this development phase."
        )

    ai_backend = str(app.config.get('AI_BACKEND') or 'local_rag').strip().lower()
    if ai_backend in ('local_rag', 'local'):
        ai_adapter = LocalRAGAdapter(app.config['VECTOR_STORE_PATH'])
    else:
        raise ValueError(
            f"Unsupported AI_BACKEND '{ai_backend}'. "
            f"ExamPilot currently supports 'local_rag' in this development phase."
        )
    auth_service = AuthService(db_adapter)
    subject_service = SubjectService(db_adapter)
    document_service = DocumentService(db_adapter, storage_adapter, ai_adapter)
    tutor_service = TutorService(db_adapter, ai_adapter)
    syllabus_service = SyllabusService(db_adapter, storage_adapter)
    pyq_service = PYQService(db_adapter, ai_adapter, storage_adapter)
    notes_service = NotesService(db_adapter, ai_adapter)
    video_service = VideoService(db_adapter, app.config.get('YOUTUBE_API_KEY'))
    mastery_service = MasteryService(db_adapter)
    quiz_service = QuizService(db_adapter, ai_adapter, mastery_service)
    planner_service = PlannerService(db_adapter, mastery_service)

    # Attach instances to application context
    app.db_adapter = db_adapter
    app.storage_adapter = storage_adapter
    app.ai_adapter = ai_adapter
    app.auth_service = auth_service
    app.subject_service = subject_service
    app.document_service = document_service
    app.tutor_service = tutor_service
    app.syllabus_service = syllabus_service
    app.pyq_service = pyq_service
    app.notes_service = notes_service
    app.video_service = video_service
    app.mastery_service = mastery_service
    app.quiz_service = quiz_service
    app.planner_service = planner_service

    # Initialize Flask-Login
    login_manager = LoginManager()
    login_manager.login_view = 'auth.login'
    login_manager.login_message = "Please sign in to access your ExamPilot dashboard."
    login_manager.login_message_category = "info"
    login_manager.init_app(app)

    @login_manager.user_loader
    def load_user(user_id: str):
        try:
            return auth_service.get_user_by_id(int(user_id))
        except (ValueError, TypeError):
            return None

    # Register Blueprints
    app.register_blueprint(auth_bp)
    app.register_blueprint(main_bp)

    @app.template_filter('format_views')
    def format_views(val):
        try:
            views = int(val or 0)
            if views >= 1_000_000:
                return f"{views / 1_000_000:.1f}M views"
            elif views >= 1_000:
                return f"{views / 1_000:.1f}K views"
            elif views > 0:
                return f"{views} views"
            return "Verified lecture"
        except (ValueError, TypeError):
            return str(val)

    # Security Headers
    @app.after_request
    def set_security_headers(response):
        response.headers['X-Content-Type-Options'] = 'nosniff'
        response.headers['X-Frame-Options'] = 'SAMEORIGIN'
        response.headers['X-XSS-Protection'] = '1; mode=block'
        response.headers['Referrer-Policy'] = 'strict-origin-when-cross-origin'
        return response

    # Error Handlers
    @app.errorhandler(400)
    def bad_request_error(e):
        if request.path.startswith('/api/') or request.is_json:
            return jsonify({
                "success": False,
                "error": getattr(e, 'description', 'Bad Request: Invalid request parameters or CSRF mismatch.'),
                "status_code": 400
            }), 400
        return render_template(
            'section_view.html',
            active_nav='',
            section_title='400 Bad Request',
            section_subtitle='The server could not understand the request.',
            empty_title='Request Validation Failed',
            empty_desc=getattr(e, 'description', 'Invalid request parameters or CSRF token mismatch.')
        ), 400

    @app.errorhandler(403)
    def forbidden_error(e):
        if request.path.startswith('/api/') or request.is_json:
            return jsonify({
                "success": False,
                "error": getattr(e, 'description', 'Forbidden: Access denied to this academic resource.'),
                "status_code": 403
            }), 403
        return render_template(
            'section_view.html',
            active_nav='',
            section_title='403 Access Denied',
            section_subtitle='You do not have permission to access this resource.',
            empty_title='Permission Denied',
            empty_desc='Multi-tenant security policy restricts access to your own academic data only.'
        ), 403

    @app.errorhandler(404)
    def not_found_error(e):
        if request.path.startswith('/api/') or request.is_json:
            return jsonify({
                "success": False,
                "error": getattr(e, 'description', 'Resource not found.'),
                "status_code": 404
            }), 404
        return render_template(
            'section_view.html',
            active_nav='',
            section_title='404 Not Found',
            section_subtitle='The requested page could not be located.',
            empty_title='Page Not Found',
            empty_desc='The link you followed may be broken or the resource has been moved.'
        ), 404

    @app.errorhandler(500)
    def internal_server_error(e):
        if request.path.startswith('/api/') or request.is_json:
            return jsonify({
                "success": False,
                "error": 'Internal server error occurred while processing your request.',
                "status_code": 500
            }), 500
        return render_template(
            'section_view.html',
            active_nav='',
            section_title='500 Internal Error',
            section_subtitle='An unexpected condition was encountered.',
            empty_title='Internal Server Error',
            empty_desc='Our system encountered an error processing your request. Please try again.'
        ), 500

    return app
