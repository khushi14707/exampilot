import os
from backend import create_app

app = create_app()

if __name__ == '__main__':
    port = int(os.environ.get('PORT', 5000))
    host = os.environ.get('HOST', '127.0.0.1')
    print("\n=======================================================")
    print("  ExamPilot - AI-Powered Personalized Exam Platform")
    print("  Tagline: Don't just study harder. Study smarter.")
    print(f"  Server running on http://{host}:{port}")
    print("=======================================================\n")
    app.run(host=host, port=port, debug=app.config.get('DEBUG', False))
