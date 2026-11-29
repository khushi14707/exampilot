import os
import sys

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..')))

from backend import create_app

def populate_portal():
    app = create_app()
    with app.app_context():
        db = app.db_adapter
        doc_service = app.document_service
        syl_service = app.syllabus_service
        pyq_service = app.pyq_service
        tutor_service = app.tutor_service
        subj_service = app.subject_service

        # Target user: user_id = 1 (khushi.057059@tmu.ac.in)
        user = db.get_user_by_id(1)
        if not user:
            print("User 1 not found!")
            return

        user_id = user['id']
        print(f"Populating portal for user: {user['email']} (ID: {user_id})")

        # 1. Ensure Subject: Database Management Systems (CS-501)
        user_subjects = subj_service.get_user_subjects(user_id)
        dbms_subj = next((s for s in user_subjects if 'Database' in s['name'] or 'DBMS' in s['name']), None)
        
        if not dbms_subj:
            print("Creating subject: Database Management Systems (CS-501)...")
            dbms_subj = subj_service.create_subject(
                user_id=user_id,
                name="Database Management Systems",
                code="CS-501",
                description="Core relational database concepts, SQL, Normalization, Transactions, 2PL, WAL, and Indexing",
                target_score=92
            )
        else:
            print(f"Subject already exists: {dbms_subj['name']} (ID: {dbms_subj['id']})")

        subject_id = dbms_subj['id']

        # Sample data directory
        base_dir = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..'))
        sample_dir = os.path.join(base_dir, 'sample_test_data')

        syl_file = os.path.join(sample_dir, '01_College_DBMS_Syllabus.pdf')
        pyq_2023_file = os.path.join(sample_dir, '02_College_DBMS_PYQ_2023.pdf')
        pyq_2024_file = os.path.join(sample_dir, '03_College_DBMS_PYQ_2024.pdf')
        notes_file = os.path.join(sample_dir, '04_College_DBMS_Lecture_Notes.pdf')

        # 2. Upload Syllabus & Extract Units
        print("\n--- 1. Uploading & Extracting Syllabus ---")
        with open(syl_file, 'rb') as f:
            mat_syl = doc_service.upload_document(
                user_id=user_id,
                subject_id=subject_id,
                file_stream=f,
                filename="01_College_DBMS_Syllabus.pdf",
                title="DBMS Official University Syllabus",
                document_type="syllabus",
                academic_year="2024"
            )
        print(f"Syllabus uploaded: ID {mat_syl['id']}, Status: {mat_syl.get('processed_status')}")

        syl_res = syl_service.extract_syllabus_from_material(mat_syl['id'], user_id)
        print(f"Syllabus extracted: {syl_res.get('total_units')} units, {syl_res.get('total_topics')} topics.")

        # 3. Upload Lecture Notes (for RAG AI Tutor)
        print("\n--- 2. Uploading Lecture Notes for AI Tutor ---")
        with open(notes_file, 'rb') as f:
            mat_notes = doc_service.upload_document(
                user_id=user_id,
                subject_id=subject_id,
                file_stream=f,
                filename="04_College_DBMS_Lecture_Notes.pdf",
                title="DBMS Comprehensive Lecture Notes & Revision Guide",
                document_type="notes",
                academic_year="2024"
            )
        print(f"Notes uploaded: ID {mat_notes['id']}, Chunks: {mat_notes.get('chunk_count')} chunks indexed.")

        # 4. Upload PYQ 2023 & Extract Questions
        print("\n--- 3. Uploading & Extracting PYQ 2023 ---")
        with open(pyq_2023_file, 'rb') as f:
            mat_pyq23 = doc_service.upload_document(
                user_id=user_id,
                subject_id=subject_id,
                file_stream=f,
                filename="02_College_DBMS_PYQ_2023.pdf",
                title="DBMS University Exam Paper 2023",
                document_type="pyq",
                academic_year="2023"
            )
        pyq_res23 = pyq_service.extract_questions_from_pyq(mat_pyq23['id'], user_id)
        print(f"PYQ 2023 processed: {pyq_res23.get('total_questions')} questions extracted.")

        # 5. Upload PYQ 2024 & Extract Questions
        print("\n--- 4. Uploading & Extracting PYQ 2024 ---")
        with open(pyq_2024_file, 'rb') as f:
            mat_pyq24 = doc_service.upload_document(
                user_id=user_id,
                subject_id=subject_id,
                file_stream=f,
                filename="03_College_DBMS_PYQ_2024.pdf",
                title="DBMS University Exam Paper 2024",
                document_type="pyq",
                academic_year="2024"
            )
        pyq_res24 = pyq_service.extract_questions_from_pyq(mat_pyq24['id'], user_id)
        print(f"PYQ 2024 processed: {pyq_res24.get('total_questions')} questions extracted.")

        # 6. Map Questions to Topics & Calculate Topic Importance Scores
        print("\n--- 5. Semantic Mapping & Topic Importance Calculation ---")
        map_res = pyq_service.map_questions_to_topics(subject_id, user_id)
        print(f"Mapping result: {map_res.get('mapped_count')} questions mapped, {map_res.get('unmapped_count')} unmapped.")

        imp_list = pyq_service.calculate_topic_importance(subject_id, user_id)
        print(f"Calculated importance rankings for {len(imp_list)} topics:")
        for r in imp_list[:5]:
            print(f"  - [{r.get('priority_level', '').upper()}] {r.get('topic_title')}: Importance {r.get('importance_score')} (Freq: {r.get('pyq_appearance_count')}, Marks: {r.get('total_marks_allotted')})")

        # 7. Pre-seed Sample AI Tutor Conversations
        print("\n--- 6. Pre-seeding AI Tutor Sample Sessions ---")
        # Conversation 1: In English
        conv1 = tutor_service.create_conversation(user_id, "ACID Properties & Banking Example", subject_id)
        q1 = "Explain the ACID properties of a database transaction in detail with a banking fund transfer example."
        tutor_service.ask_question(user_id, q1, conversation_id=conv1['id'], subject_id=subject_id, language_override="en")
        print(f"AI Tutor session 1 created: '{conv1['title']}' (ID: {conv1['id']})")

        # Conversation 2: In Hinglish
        conv2 = tutor_service.create_conversation(user_id, "BCNF vs 3NF Difference (Hinglish)", subject_id)
        q2 = "Boyce-Codd Normal Form (BCNF) aur 3NF me main difference kya hai simple bhasha me samjhao."
        tutor_service.ask_question(user_id, q2, conversation_id=conv2['id'], subject_id=subject_id, language_override="hinglish")
        print(f"AI Tutor session 2 created: '{conv2['title']}' (ID: {conv2['id']})")

        print("\n=======================================================")
        print(" PORTAL DATA POPULATION COMPLETED SUCCESSFULLY!")
        print("=======================================================")

if __name__ == '__main__':
    populate_portal()
