"""
Safe Data Reset Utility for ExamPilot.
Resets database and user uploads without touching any code, configurations, or git files.
Usage:
    python scripts/reset_data.py
"""
import os
import shutil
import sys

BASE_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), '..'))
if BASE_DIR not in sys.path:
    sys.path.insert(0, BASE_DIR)

def reset_project_data():
    print("=" * 60)
    print("  ExamPilot - Safe Data Reset Utility")
    print("=" * 60)

    # 1. Reset exampilot.db
    db_file = os.path.join(BASE_DIR, 'exampilot.db')
    if os.path.exists(db_file):
        try:
            os.remove(db_file)
            print("[+] Removed old local database: exampilot.db")
        except Exception as e:
            print(f"[!] Warning: Could not remove exampilot.db ({e})")
    else:
        print("[*] exampilot.db already clean.")

    # 2. Reset uploads directories while preserving .gitkeep
    uploads_dir = os.path.join(BASE_DIR, 'uploads')
    if os.path.exists(uploads_dir):
        for root, dirs, files in os.walk(uploads_dir):
            for d in list(dirs):
                target_dir = os.path.join(root, d)
                # Keep top-level category folders (materials, pyqs, syllabus)
                if os.path.dirname(target_dir) == uploads_dir:
                    continue
                try:
                    shutil.rmtree(target_dir)
                    print(f"[+] Cleaned old uploads directory: {os.path.relpath(target_dir, BASE_DIR)}")
                except Exception as e:
                    print(f"[!] Could not remove {target_dir}: {e}")
            for f in files:
                if f != '.gitkeep':
                    file_path = os.path.join(root, f)
                    try:
                        os.remove(file_path)
                        print(f"[+] Removed uploaded file: {os.path.relpath(file_path, BASE_DIR)}")
                    except Exception as e:
                        pass
        print("[+] Upload folders refreshed.")

    # 3. Re-bootstrap fresh database schema
    print("[*] Re-initializing fresh database schema...")
    try:
        from backend import create_app
        app = create_app()
        print("[SUCCESS] Fresh database schema bootstrapped successfully!")
    except Exception as e:
        print(f"[!] Error initializing schema: {e}")

    print("\n[DONE] Project data is completely fresh and ready!")
    print("       You can now start the application with: python app.py")
    print("=" * 60)

if __name__ == '__main__':
    reset_project_data()
