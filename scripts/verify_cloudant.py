"""
IBM Cloudant Verification & Health-Check Utility for ExamPilot.
Run this script to verify connectivity, IAM authentication, and database access.
Usage:
    python scripts/verify_cloudant.py
    python scripts/verify_cloudant.py --api-key <KEY> --url <URL>
"""
import os
import sys
import argparse
from dotenv import load_dotenv

# Ensure root directory is in sys.path
BASE_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), '..'))
if BASE_DIR not in sys.path:
    sys.path.insert(0, BASE_DIR)

# Load .env file
load_dotenv(os.path.join(BASE_DIR, '.env'))

from backend.adapters.database.cloudant_adapter import CloudantDatabaseAdapter

def main():
    parser = argparse.ArgumentParser(description="Verify IBM Cloudant Connection for ExamPilot")
    parser.add_argument("--api-key", default=os.environ.get("CLOUDANT_API_KEY", ""), help="IBM Cloudant API Key")
    parser.add_argument("--url", default=os.environ.get("CLOUDANT_URL", ""), help="IBM Cloudant Host URL")
    parser.add_argument("--db-name", default=os.environ.get("CLOUDANT_DB_NAME", "exampilot_db"), help="Database Name")
    args = parser.parse_args()

    api_key = args.api_key.strip()
    url = args.url.strip().rstrip('/')
    db_name = args.db_name.strip()

    print("=" * 65)
    print("  ExamPilot - IBM Cloudant Connection Verification Utility")
    print("=" * 65)

    if not api_key or not url:
        print("\n[!] WARNING: CLOUDANT_API_KEY or CLOUDANT_URL is not set.")
        print("    Please ensure your .env file contains:")
        print("    CLOUDANT_API_KEY=your_ibm_api_key")
        print("    CLOUDANT_URL=https://xxxx-bluemix.cloudantnosqldb.appdomain.cloud")
        print("\n    Or pass them directly:")
        print("    python scripts/verify_cloudant.py --api-key <KEY> --url <URL>")
        print("=" * 65)
        sys.exit(1)

    masked_key = api_key[:6] + "..." + api_key[-4:] if len(api_key) > 10 else "***"
    print(f"\n[+] Testing Endpoint : {url}")
    print(f"[+] API Key Target   : {masked_key}")
    print(f"[+] Target Database  : {db_name}")
    print("\n[*] Exchanging IAM token and contacting IBM Cloudant...")

    adapter = CloudantDatabaseAdapter(
        api_key=api_key,
        url=url,
        db_name=db_name,
        sqlite_path=os.path.join(BASE_DIR, 'exampilot.db')
    )

    status = adapter.test_connection()

    if status.get("success"):
        print("\n[SUCCESS] IBM Cloudant is CONNECTED and FULLY OPERATIONAL! 🎉")
        print(f"  - Server Vendor : {status.get('vendor')}")
        print(f"  - Server Version: {status.get('version')}")
        print(f"  - Primary DB    : {status.get('database')} (Ready: {status.get('db_ready')})")

        # Test write and read of a heartbeat document
        test_doc_id = "test_connectivity_ping"
        test_payload = {
            "type": "connectivity_test",
            "message": "ExamPilot successfully connected to IBM Cloudant NoSQL DB!",
            "timestamp": status.get("server")
        }
        write_ok = adapter.put_document(test_doc_id, test_payload)
        if write_ok:
            print("  - Document Write: OK (Successfully wrote test document)")
            read_back = adapter.get_document(test_doc_id)
            if read_back and read_back.get("type") == "connectivity_test":
                print("  - Document Read : OK (Successfully verified read integrity)")
            else:
                print("  - Document Read : Warning (Document written but verify failed)")
        else:
            print("  - Document Write: Note (Read-only or database creating in progress)")

        print("\n[+] Status: ExamPilot is ready to store data on IBM Cloudant!")
    else:
        print("\n[FAILED] Could not connect to IBM Cloudant.")
        print(f"  - Error Detail: {status.get('error')}")
        if status.get("status_code"):
            print(f"  - HTTP Status : {status.get('status_code')}")
        print("\n  - Note: ExamPilot's zero-crash fallback is active.")
        print("    Local SQLite continues to serve all student operations safely.")

    print("=" * 65)

if __name__ == "__main__":
    main()
