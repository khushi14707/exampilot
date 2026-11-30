"""
Configure IBM Cloudant in .env and Sync Existing Data.
Usage:
    python scripts/configure_cloudant.py --api-key "YOUR_KEY" --url "YOUR_URL"
"""
import os
import sys
import argparse
from dotenv import load_dotenv

BASE_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), '..'))
if BASE_DIR not in sys.path:
    sys.path.insert(0, BASE_DIR)

ENV_PATH = os.path.join(BASE_DIR, '.env')

def main():
    parser = argparse.ArgumentParser(description="Configure IBM Cloudant in .env and Sync")
    parser.add_argument("--api-key", required=True, help="IBM Cloudant API Key")
    parser.add_argument("--url", required=True, help="IBM Cloudant Host URL")
    parser.add_argument("--db-name", default="exampilot_db", help="Database name")
    args = parser.parse_args()

    api_key = args.api_key.strip()
    url = args.url.strip().rstrip('/')
    db_name = args.db_name.strip()

    print("=" * 65)
    print("  ExamPilot - IBM Cloudant Configuration & Sync Utility")
    print("=" * 65)

    # 1. Read existing .env
    lines = []
    if os.path.exists(ENV_PATH):
        with open(ENV_PATH, 'r', encoding='utf-8') as f:
            lines = f.readlines()

    # Filter out existing Cloudant keys and DATABASE_BACKEND
    filtered = []
    for line in lines:
        stripped = line.strip()
        if stripped.startswith("CLOUDANT_") or stripped.startswith("DATABASE_BACKEND="):
            continue
        filtered.append(line.rstrip('\r\n'))

    # Append new Cloudant settings
    filtered.append("DATABASE_BACKEND=cloudant")
    filtered.append(f"CLOUDANT_API_KEY={api_key}")
    filtered.append(f"CLOUDANT_URL={url}")
    filtered.append(f"CLOUDANT_DB_NAME={db_name}")

    with open(ENV_PATH, 'w', encoding='utf-8') as f:
        f.write('\n'.join(filtered) + '\n')

    print("[+] Successfully saved IBM Cloudant credentials to .env!")

    # 2. Test Cloudant connection and sync existing users
    from backend.adapters.database.cloudant_adapter import CloudantDatabaseAdapter
    adapter = CloudantDatabaseAdapter(
        api_key=api_key,
        url=url,
        db_name=db_name,
        sqlite_path=os.path.join(BASE_DIR, 'exampilot.db')
    )

    status = adapter.test_connection()
    if not status.get("success"):
        print(f"[!] Connection failed: {status.get('error')}")
        return

    print(f"[SUCCESS] Connected to IBM Cloudant ({status.get('vendor')})!")

    # 3. Replicate any existing users in sqlite to Cloudant
    import sqlite3
    db_file = os.path.join(BASE_DIR, 'exampilot.db')
    if os.path.exists(db_file):
        con = sqlite3.connect(db_file)
        cur = con.cursor()
        users = cur.execute("SELECT id, email, password_hash, full_name, education_level, degree_course, created_at FROM users").fetchall()
        con.close()

        if users:
            print(f"[*] Found {len(users)} registered user(s) in local database. Syncing to Cloudant...")
            for u in users:
                u_id, email, pwd_hash, full_name, edu_level, deg_course, cr_at = u
                doc_id = f"user_{u_id}"
                doc = {
                    "type": "user",
                    "user_id": u_id,
                    "email": email,
                    "password_hash": pwd_hash,
                    "full_name": full_name,
                    "education_level": edu_level,
                    "degree_course": deg_course,
                    "created_at": cr_at
                }
                ok = adapter.put_document(doc_id, doc)
                if ok:
                    print(f"  -> Synced user to Cloudant: {doc_id} ({email})")
                else:
                    print(f"  -> Could not sync user {doc_id}")

    print("\n[DONE] .env is configured and data is synced to IBM Cloudant!")
    print("       Ab aap PyCharm mein 'python app.py' restart kar lijiye.")
    print("=" * 65)

if __name__ == '__main__':
    main()
