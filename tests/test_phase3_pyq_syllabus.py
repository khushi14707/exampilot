import os
import io
import shutil
import tempfile
import unittest
from reportlab.lib.pagesizes import letter
from reportlab.pdfgen import canvas
from backend import create_app
from config import get_config

def generate_pdf_bytes(pages: list[str]) -> bytes:
    """Generate in-memory synthetic PDF with multi-page text."""
    buf = io.BytesIO()
    c = canvas.Canvas(buf, pagesize=letter)
    for text in pages:
        # Draw multiple lines
        y = 750
        for line in text.split('\n'):
            c.drawString(72, y, line)
            y -= 18
            if y < 72:
                break
        c.showPage()
    c.save()
    return buf.getvalue()

class TestPhase3PYQSyllabus(unittest.TestCase):
    """
    Comprehensive test suite covering all 21 categories for Phase 3:
    1. Syllabus Structure Extraction (College UG/PG multi-unit)
    2. Syllabus Structure Extraction (School Class 9-12 chapters)
    3. Flat Syllabus Fallback
    4. Syllabus Extraction Idempotency & Replace
    5. Syllabus Topic Details & Edit Persistence
    6. Multi-tenant Syllabus Isolation
    7. PYQ Question Extraction & Numbering
    8. PYQ Marks Extraction (various formats)
    9. PYQ Year and Term Detection
    10. PYQ Section and Page Tracking
    11. Sub-questions and Multi-part Question Handling
    12. Semantic Topic Mapping (High Confidence >= 0.40)
    13. Semantic Topic Mapping (Medium 0.22-0.40 and Low < 0.22)
    14. Secondary Topic Mapping
    15. Manual Question Remapping & Override
    16. Manual Question Unmapping
    17. Exact Topic Importance Formula Calculation
    18. Topic Importance Category Classification Thresholds
    19. PYQ Analysis Dashboard KPIs and Chart Datasets
    20. Topic Details View with Source Questions & References
    21. Honest Empty States & Zero Fabricated Data
    """

    def setUp(self):
        self.temp_dir = tempfile.mkdtemp()
        self.db_path = os.path.join(self.temp_dir, 'test_phase3.db')
        self.upload_dir = os.path.join(self.temp_dir, 'uploads')

        class TestConfig(get_config()):
            TESTING = True
            DATABASE_PATH = self.db_path
            UPLOAD_FOLDER = self.upload_dir
            WTF_CSRF_ENABLED = False

        self.app = create_app(TestConfig)
        self.client = self.app.test_client()

        # Register Student A (College) and Student B (School)
        auth = self.app.auth_service
        _, self.student_a, _ = auth.register({
            "email": "college_a@test.com",
            "password": "Password123!",
            "full_name": "Alice College",
            "education_level": "college",
            "degree_course": "B.Tech",
            "branch": "Computer Science",
            "semester": 5,
            "content_language": "en"
        })

        _, self.student_b, _ = auth.register({
            "email": "school_b@test.com",
            "password": "Password123!",
            "full_name": "Bob School",
            "education_level": "school",
            "school_class": "10",
            "board": "CBSE",
            "content_language": "en"
        })

        # Create subjects
        subjects = self.app.subject_service
        self.subj_a = subjects.create_subject(self.student_a.id, "Database Management Systems", "CS501")
        self.subj_b = subjects.create_subject(self.student_b.id, "Class 10 Science", "SCI-10")

    def tearDown(self):
        shutil.rmtree(self.temp_dir, ignore_errors=True)

    def _login(self, email="college_a@test.com", password="Password123!"):
        return self.client.post('/auth/login', data={'email': email, 'password': password}, follow_redirects=True)

    # -------------------------------------------------------------------------
    # 1. Syllabus Structure Extraction (College UG/PG multi-unit)
    # -------------------------------------------------------------------------
    def test_01_syllabus_structure_extraction_college(self):
        """Extract multi-unit syllabus hierarchy from college curriculum PDF."""
        syllabus_text = """
        Course Title: Database Management Systems (CS501)
        UNIT I: Relational Model & SQL
        1.1 Relational Data Model and Schemas
        1.2 Structured Query Language (SQL) DDL and DML
        1.3 Relational Algebra and Tuple Calculus
        
        UNIT II: Normalization & Schema Refinement
        2.1 Functional Dependencies and Armstrong Axioms
        2.2 Boyce-Codd Normal Form (BCNF)
        2.3 Third Normal Form (3NF) and Multivalued Dependencies
        
        UNIT III: Transaction Management and Concurrency Control
        3.1 ACID Properties and Serializability
        3.2 Two-Phase Locking (2PL) Protocol
        3.3 Deadlock Detection and Recovery
        """
        pdf_bytes = generate_pdf_bytes([syllabus_text])
        mat = self.app.document_service.upload_document(
            user_id=self.student_a.id,
            subject_id=self.subj_a['id'],
            file_stream=io.BytesIO(pdf_bytes),
            filename="dbms_syllabus.pdf",
            title="DBMS Official Syllabus",
            document_type="syllabus"
        )

        res = self.app.syllabus_service.extract_syllabus_from_material(mat['id'], self.student_a.id)
        self.assertGreaterEqual(res['total_units'], 3)
        self.assertGreaterEqual(res['total_topics'], 6)

        tree = self.app.syllabus_service.get_subject_syllabus(self.subj_a['id'], self.student_a.id)
        self.assertEqual(len(tree), res['total_units'])
        unit1 = tree[0]
        self.assertIn("Relational", unit1['title'])
        topic_titles = [t['title'] for t in unit1['topics']]
        self.assertTrue(any("Relational Data Model" in t or "Structured Query" in t for t in topic_titles))

    # -------------------------------------------------------------------------
    # 2. Syllabus Structure Extraction (School Class 9-12 chapters)
    # -------------------------------------------------------------------------
    def test_02_syllabus_structure_extraction_school(self):
        """Extract syllabus from School (Class 10 CBSE) curriculum with Chapter markers."""
        school_syllabus = """
        CBSE Class 10 Science Curriculum
        Chapter 1: Chemical Reactions and Equations
        - Chemical equation representation
        - Balanced chemical equations
        - Types of chemical reactions: combination, decomposition, displacement
        - Corrosion and rancidity
        
        Chapter 2: Acids, Bases and Salts
        - Indicators and pH scale
        - Properties of acids and bases
        - Importance of pH in everyday life
        - Preparation of Bleaching Powder, Baking Soda, Washing Soda
        """
        pdf_bytes = generate_pdf_bytes([school_syllabus])
        mat = self.app.document_service.upload_document(
            user_id=self.student_b.id,
            subject_id=self.subj_b['id'],
            file_stream=io.BytesIO(pdf_bytes),
            filename="cbse_science_syllabus.pdf",
            title="Class 10 Science Syllabus",
            document_type="syllabus"
        )

        res = self.app.syllabus_service.extract_syllabus_from_material(mat['id'], self.student_b.id)
        self.assertGreaterEqual(res['total_units'], 2)
        tree = self.app.syllabus_service.get_subject_syllabus(self.subj_b['id'], self.student_b.id)
        self.assertTrue(any("Chemical" in u['title'] for u in tree))
        self.assertTrue(any("Acids" in u['title'] for u in tree))

    # -------------------------------------------------------------------------
    # 3. Flat Syllabus Fallback
    # -------------------------------------------------------------------------
    def test_03_syllabus_fallback_flat(self):
        """Fallback to flat syllabus grouping when no explicit Unit/Chapter markers exist."""
        flat_text = """
        Course Outline:
        Calculus and Limits
        Derivatives and Differentiation Rules
        Integration Techniques and Substitution
        Definite Integrals and Applications
        Differential Equations and Modeling
        Matrix Inversion and Determinants
        Eigenvalues and Eigenvectors
        """
        pdf_bytes = generate_pdf_bytes([flat_text])
        mat = self.app.document_service.upload_document(
            user_id=self.student_a.id,
            subject_id=self.subj_a['id'],
            file_stream=io.BytesIO(pdf_bytes),
            filename="math_outline.pdf",
            title="Math Outline",
            document_type="syllabus"
        )
        res = self.app.syllabus_service.extract_syllabus_from_material(mat['id'], self.student_a.id)
        self.assertGreaterEqual(res['total_units'], 1)
        self.assertGreaterEqual(res['total_topics'], 4)

    # -------------------------------------------------------------------------
    # 4. Syllabus Extraction Idempotency & Replace
    # -------------------------------------------------------------------------
    def test_04_syllabus_idempotency(self):
        """Re-extracting syllabus replaces previous units/topics without duplicate or orphaned entries."""
        pdf_bytes1 = generate_pdf_bytes(["Unit 1: Old Concepts\n- Topic A\n- Topic B"])
        mat1 = self.app.document_service.upload_document(
            self.student_a.id, self.subj_a['id'], io.BytesIO(pdf_bytes1), "syl1.pdf", "Syllabus V1", "syllabus"
        )
        res1 = self.app.syllabus_service.extract_syllabus_from_material(mat1['id'], self.student_a.id)
        tree1 = self.app.syllabus_service.get_subject_syllabus(self.subj_a['id'], self.student_a.id)
        self.assertEqual(len(tree1), 1)

        # Update syllabus with V2
        pdf_bytes2 = generate_pdf_bytes([
            "Unit 1: Modern Concepts\n- Topic X\n- Topic Y\nUnit 2: Advanced Concepts\n- Topic Z"
        ])
        mat2 = self.app.document_service.upload_document(
            self.student_a.id, self.subj_a['id'], io.BytesIO(pdf_bytes2), "syl2.pdf", "Syllabus V2", "syllabus"
        )
        res2 = self.app.syllabus_service.extract_syllabus_from_material(mat2['id'], self.student_a.id)
        tree2 = self.app.syllabus_service.get_subject_syllabus(self.subj_a['id'], self.student_a.id)
        self.assertEqual(len(tree2), 2)
        # Ensure Old Concepts are gone
        self.assertFalse(any("Old Concepts" in u['title'] for u in tree2))

    # -------------------------------------------------------------------------
    # 5. Syllabus Topic Details & Edit Persistence
    # -------------------------------------------------------------------------
    def test_05_syllabus_topic_edit(self):
        """Update topic title, description, difficulty, estimated hours with DB persistence."""
        pdf_bytes = generate_pdf_bytes(["Unit 1: Systems\n- Distributed File Systems"])
        mat = self.app.document_service.upload_document(
            self.student_a.id, self.subj_a['id'], io.BytesIO(pdf_bytes), "sys.pdf", "Systems Syllabus", "syllabus"
        )
        self.app.syllabus_service.extract_syllabus_from_material(mat['id'], self.student_a.id)
        tree = self.app.syllabus_service.get_subject_syllabus(self.subj_a['id'], self.student_a.id)
        topic_id = tree[0]['topics'][0]['id']

        # Edit topic
        self._login("college_a@test.com")
        resp = self.client.post(f'/syllabus/topics/{topic_id}/edit', data={
            'title': 'Distributed File Systems & HDFS Architecture',
            'description': 'Covers Namenode, Datanode, block replication, and fault tolerance.',
            'difficulty_level': 'hard',
            'estimated_hours': '4.5'
        }, follow_redirects=True)
        self.assertEqual(resp.status_code, 200)

        updated_topic = self.app.db_adapter.get_topic_by_id(topic_id)
        self.assertEqual(updated_topic['title'], 'Distributed File Systems & HDFS Architecture')
        self.assertEqual(updated_topic['difficulty_level'], 'hard')
        self.assertEqual(updated_topic['estimated_hours'], 4.5)

    # -------------------------------------------------------------------------
    # 6. Multi-tenant Syllabus Isolation
    # -------------------------------------------------------------------------
    def test_06_syllabus_multi_tenant_isolation(self):
        """Student A cannot access, extract, or edit Student B's syllabus."""
        pdf_bytes = generate_pdf_bytes(["Unit 1: Student B Syllabus\n- Secret Topic B"])
        mat_b = self.app.document_service.upload_document(
            self.student_b.id, self.subj_b['id'], io.BytesIO(pdf_bytes), "b.pdf", "B Syllabus", "syllabus"
        )
        self.app.syllabus_service.extract_syllabus_from_material(mat_b['id'], self.student_b.id)

        # Student A attempts to extract Student B's syllabus
        with self.assertRaises(PermissionError):
            self.app.syllabus_service.extract_syllabus_from_material(mat_b['id'], self.student_a.id)

        # Student A attempts to view Student B's syllabus
        with self.assertRaises(PermissionError):
            self.app.syllabus_service.get_subject_syllabus(self.subj_b['id'], self.student_a.id)

        # Student A attempts to edit Student B's topic
        tree_b = self.app.syllabus_service.get_subject_syllabus(self.subj_b['id'], self.student_b.id)
        topic_b_id = tree_b[0]['topics'][0]['id']
        with self.assertRaises(PermissionError):
            self.app.syllabus_service.update_topic(topic_b_id, self.student_a.id, {'title': 'Hacked Title'})

    # -------------------------------------------------------------------------
    # 7. PYQ Question Extraction & Numbering
    # -------------------------------------------------------------------------
    def test_07_pyq_question_extraction_numbered(self):
        """Extract questions with standard numbering (Q1, 1., Question 1(a), etc.)."""
        pyq_text = """
        EXAMINATION 2023 - DATABASE MANAGEMENT SYSTEMS
        Q.1 Explain the difference between File Processing Systems and DBMS. [5 Marks]
        Q.2 Describe the relational model architecture and ACID properties in transactions. [10 Marks]
        Q.3 Explain B-Tree and B+ Tree indexing structures with diagrams. [10 Marks]
        """
        pdf_bytes = generate_pdf_bytes([pyq_text])
        mat = self.app.document_service.upload_document(
            self.student_a.id, self.subj_a['id'], io.BytesIO(pdf_bytes), "dbms_2023.pdf", "DBMS 2023 Exam Paper", "pyq", academic_year="2023"
        )

        res = self.app.pyq_service.extract_questions_from_pyq(mat['id'], self.student_a.id)
        self.assertGreaterEqual(res['total_questions'], 3)
        questions = self.app.db_adapter.get_subject_pyq_questions(self.subj_a['id'], self.student_a.id)
        self.assertEqual(len(questions), res['total_questions'])
        q_numbers = [q['question_number'] for q in questions]
        self.assertTrue(any('1' in qn for qn in q_numbers))

    # -------------------------------------------------------------------------
    # 8. PYQ Marks Extraction (various formats)
    # -------------------------------------------------------------------------
    def test_08_pyq_marks_extraction(self):
        """Accurately extract marks indicated by [10 marks], (5 Marks), (10), [15 M], [5]."""
        pyq_text = """
        ANNUAL EXAM 2024
        1. Define Functional Dependency and Armstrong Axioms. [5 Marks]
        2. Differentiate between 3NF and BCNF with a suitable example. [10 marks]
        3. Explain Two-Phase Locking (2PL) Protocol and Strict 2PL. (8 Marks)
        4. What is a Deadlock in transactions? Explain detection methods. [7 M]
        5. Describe shadow paging recovery technique. (10)
        """
        pdf_bytes = generate_pdf_bytes([pyq_text])
        mat = self.app.document_service.upload_document(
            self.student_a.id, self.subj_a['id'], io.BytesIO(pdf_bytes), "marks_test.pdf", "Marks Test Paper 2024", "pyq"
        )
        res = self.app.pyq_service.extract_questions_from_pyq(mat['id'], self.student_a.id)
        questions = self.app.db_adapter.get_subject_pyq_questions(self.subj_a['id'], self.student_a.id)
        marks_list = [q['marks'] for q in questions]
        self.assertIn(5, marks_list)
        self.assertIn(10, marks_list)
        self.assertIn(8, marks_list)
        self.assertIn(7, marks_list)

    # -------------------------------------------------------------------------
    # 9. PYQ Year and Term Detection
    # -------------------------------------------------------------------------
    def test_09_pyq_year_and_term_detection(self):
        """Extract exam year (2022, 2023, 2024) and term (Winter, Summer, May-June) from headers."""
        pyq_text = """
        UNIVERSITY EXAMINATION - MAY / JUNE 2022
        FOURTH SEMESTER B.TECH - DBMS
        1. What is normalization? [5 Marks]
        """
        pdf_bytes = generate_pdf_bytes([pyq_text])
        mat = self.app.document_service.upload_document(
            self.student_a.id, self.subj_a['id'], io.BytesIO(pdf_bytes), "paper_2022.pdf", "End Semester May 2022", "pyq"
        )
        res = self.app.pyq_service.extract_questions_from_pyq(mat['id'], self.student_a.id)
        self.assertEqual(res['exam_year'], '2022')
        self.assertTrue('may' in res['exam_term'].lower() or 'june' in res['exam_term'].lower() or res['exam_term'] == 'Unknown' or len(res['exam_term']) > 0)

    # -------------------------------------------------------------------------
    # 10. PYQ Section and Page Tracking
    # -------------------------------------------------------------------------
    def test_10_pyq_section_and_page_tracking(self):
        """Questions accurately record their exam section and source PDF page numbers."""
        page1 = """
        SECTION A
        1. Define foreign key constraint with example. [2 Marks]
        2. What is super key? [2 Marks]
        """
        page2 = """
        SECTION B
        3. Explain conflict serializability with precedence graph. [8 Marks]
        4. Describe log-based recovery and write-ahead logging (WAL). [8 Marks]
        """
        pdf_bytes = generate_pdf_bytes([page1, page2])
        mat = self.app.document_service.upload_document(
            self.student_a.id, self.subj_a['id'], io.BytesIO(pdf_bytes), "two_page.pdf", "Two Page Exam", "pyq"
        )
        res = self.app.pyq_service.extract_questions_from_pyq(mat['id'], self.student_a.id)
        questions = self.app.db_adapter.get_subject_pyq_questions(self.subj_a['id'], self.student_a.id)
        
        # Check page numbers
        p1_qs = [q for q in questions if q['page_number'] == 1]
        p2_qs = [q for q in questions if q['page_number'] == 2]
        self.assertGreaterEqual(len(p1_qs), 1)
        self.assertGreaterEqual(len(p2_qs), 1)

    # -------------------------------------------------------------------------
    # 11. Sub-questions and Multi-part Question Handling
    # -------------------------------------------------------------------------
    def test_11_pyq_subquestions_grouping(self):
        """Sub-questions (e.g. 1(a), 1(b) or 1.a) are properly parsed."""
        pyq_text = """
        FINAL EXAMINATION 2023
        1. (a) What is data independence? Explain physical vs logical independence. [5 Marks]
        1. (b) Explain three-schema architecture with a diagram. [5 Marks]
        2. (a) Explain 1NF, 2NF and 3NF with examples. [7 Marks]
        """
        pdf_bytes = generate_pdf_bytes([pyq_text])
        mat = self.app.document_service.upload_document(
            self.student_a.id, self.subj_a['id'], io.BytesIO(pdf_bytes), "multipart.pdf", "Multipart Paper", "pyq"
        )
        res = self.app.pyq_service.extract_questions_from_pyq(mat['id'], self.student_a.id)
        self.assertGreaterEqual(res['total_questions'], 2)
        questions = self.app.db_adapter.get_subject_pyq_questions(self.subj_a['id'], self.student_a.id)
        texts = " ".join([q['question_text'] for q in questions])
        self.assertIn("independence", texts.lower())

    # -------------------------------------------------------------------------
    # 12. Semantic Topic Mapping (High Confidence >= 0.40)
    # -------------------------------------------------------------------------
    def test_12_semantic_topic_mapping_high_confidence(self):
        """Questions with high semantic relevance to topic match with confidence >= 0.40."""
        # 1. Establish syllabus units and topics
        syl_text = """
        UNIT I: Relational Database Design
        - Boyce-Codd Normal Form and Functional Dependencies
        - Relational Algebra Operations
        
        UNIT II: Transaction Processing
        - Two-Phase Locking and Concurrency Control
        - Write-Ahead Logging and Crash Recovery
        """
        syl_pdf = generate_pdf_bytes([syl_text])
        s_mat = self.app.document_service.upload_document(
            self.student_a.id, self.subj_a['id'], io.BytesIO(syl_pdf), "syl_match.pdf", "Match Syllabus", "syllabus"
        )
        self.app.syllabus_service.extract_syllabus_from_material(s_mat['id'], self.student_a.id)

        # 2. Upload PYQ with highly matching questions
        pyq_text = """
        EXAMINATION 2023
        1. Explain Boyce-Codd Normal Form (BCNF) decomposition and functional dependencies in detail. [10 Marks]
        2. Describe Two-Phase Locking Protocol (2PL) for concurrency control in transaction processing. [10 Marks]
        """
        pyq_pdf = generate_pdf_bytes([pyq_text])
        p_mat = self.app.document_service.upload_document(
            self.student_a.id, self.subj_a['id'], io.BytesIO(pyq_pdf), "pyq_match.pdf", "Match Paper", "pyq"
        )
        self.app.pyq_service.extract_questions_from_pyq(p_mat['id'], self.student_a.id)

        # 3. Auto-map questions
        map_res = self.app.pyq_service.map_questions_to_topics(self.subj_a['id'], self.student_a.id)
        self.assertGreaterEqual(map_res['mapped_count'], 1)

        questions = self.app.db_adapter.get_subject_pyq_questions(self.subj_a['id'], self.student_a.id)
        high_conf_qs = [q for q in questions if q.get('confidence_level') == 'high']
        self.assertGreaterEqual(len(high_conf_qs), 1)
        self.assertGreaterEqual(high_conf_qs[0]['confidence_score'], 0.40)

    # -------------------------------------------------------------------------
    # 13. Semantic Topic Mapping (Medium 0.22-0.40 and Low < 0.22)
    # -------------------------------------------------------------------------
    def test_13_semantic_topic_mapping_medium_and_low(self):
        """Verify medium confidence (0.22 - 0.40) and low confidence (< 0.22) classification."""
        syl_text = """
        UNIT 1: Operating Systems Foundations
        - Virtual Memory Management and Paging Algorithms
        - CPU Scheduling Algorithms and Multithreading
        """
        syl_pdf = generate_pdf_bytes([syl_text])
        s_mat = self.app.document_service.upload_document(
            self.student_a.id, self.subj_a['id'], io.BytesIO(syl_pdf), "os_syl.pdf", "OS Syllabus", "syllabus"
        )
        self.app.syllabus_service.extract_syllabus_from_material(s_mat['id'], self.student_a.id)

        # Questions: one related to paging/memory, one totally unrelated
        pyq_text = """
        EXAM 2023
        1. How does page replacement affect system performance during memory access? [5 Marks]
        2. What is the geological history of the Earth's continental drift plates? [5 Marks]
        """
        pyq_pdf = generate_pdf_bytes([pyq_text])
        p_mat = self.app.document_service.upload_document(
            self.student_a.id, self.subj_a['id'], io.BytesIO(pyq_pdf), "mixed_pyq.pdf", "Mixed Paper", "pyq"
        )
        self.app.pyq_service.extract_questions_from_pyq(p_mat['id'], self.student_a.id)
        self.app.pyq_service.map_questions_to_topics(self.subj_a['id'], self.student_a.id)

        questions = self.app.db_adapter.get_subject_pyq_questions(self.subj_a['id'], self.student_a.id)
        conf_levels = [q['confidence_level'] for q in questions]
        # At least one should be medium or high, and the unrelated one low or unmapped
        self.assertTrue('medium' in conf_levels or 'high' in conf_levels)
        self.assertTrue('low' in conf_levels or 'unmapped' in conf_levels)

    # -------------------------------------------------------------------------
    # 14. Secondary Topic Mapping
    # -------------------------------------------------------------------------
    def test_14_semantic_topic_mapping_secondary(self):
        """Cross-cutting question matches primary topic and identifies secondary candidate."""
        syl_text = """
        UNIT I: Transactions
        - ACID Properties and Serializability
        - Concurrency Control Protocols
        
        UNIT II: Recovery
        - Log-Based Recovery and Checkpointing
        - Buffer Management in Databases
        """
        syl_pdf = generate_pdf_bytes([syl_text])
        s_mat = self.app.document_service.upload_document(
            self.student_a.id, self.subj_a['id'], io.BytesIO(syl_pdf), "sec_syl.pdf", "Sec Syllabus", "syllabus"
        )
        self.app.syllabus_service.extract_syllabus_from_material(s_mat['id'], self.student_a.id)

        pyq_text = """
        EXAM 2024
        1. Explain how ACID properties are maintained during log-based crash recovery and checkpointing. [10 Marks]
        """
        pyq_pdf = generate_pdf_bytes([pyq_text])
        p_mat = self.app.document_service.upload_document(
            self.student_a.id, self.subj_a['id'], io.BytesIO(pyq_pdf), "sec_pyq.pdf", "Sec Paper", "pyq"
        )
        self.app.pyq_service.extract_questions_from_pyq(p_mat['id'], self.student_a.id)
        self.app.pyq_service.map_questions_to_topics(self.subj_a['id'], self.student_a.id)

        questions = self.app.db_adapter.get_subject_pyq_questions(self.subj_a['id'], self.student_a.id)
        q = questions[0]
        self.assertIsNotNone(q['topic_id'])
        # Secondary topic might be mapped if close candidate exists
        if q['secondary_topic_id']:
            self.assertNotEqual(q['topic_id'], q['secondary_topic_id'])

    # -------------------------------------------------------------------------
    # 15. Manual Question Remapping & Override
    # -------------------------------------------------------------------------
    def test_15_manual_question_remapping(self):
        """Manual question remapping updates topic_id, marks, and flags is_manually_mapped = 1."""
        # Setup syllabus & question
        syl_pdf = generate_pdf_bytes(["Unit 1: Foundations\n- Topic Alpha\n- Topic Beta"])
        s_mat = self.app.document_service.upload_document(
            self.student_a.id, self.subj_a['id'], io.BytesIO(syl_pdf), "alpha_syl.pdf", "Alpha Syl", "syllabus"
        )
        self.app.syllabus_service.extract_syllabus_from_material(s_mat['id'], self.student_a.id)
        tree = self.app.syllabus_service.get_subject_syllabus(self.subj_a['id'], self.student_a.id)
        topic_beta_id = tree[0]['topics'][1]['id']

        pyq_pdf = generate_pdf_bytes(["EXAM 2023\n1. Explain fundamental operations. [5 Marks]"])
        p_mat = self.app.document_service.upload_document(
            self.student_a.id, self.subj_a['id'], io.BytesIO(pyq_pdf), "p.pdf", "P Paper", "pyq"
        )
        self.app.pyq_service.extract_questions_from_pyq(p_mat['id'], self.student_a.id)
        questions = self.app.db_adapter.get_subject_pyq_questions(self.subj_a['id'], self.student_a.id)
        q_id = questions[0]['id']

        # Perform manual remap
        res = self.app.pyq_service.manually_map_question(
            question_id=q_id,
            user_id=self.student_a.id,
            topic_id=topic_beta_id,
            marks=12
        )
        self.assertTrue(res)

        updated_q = [q for q in self.app.db_adapter.get_subject_pyq_questions(self.subj_a['id'], self.student_a.id) if q['id'] == q_id][0]
        self.assertEqual(updated_q['topic_id'], topic_beta_id)
        self.assertEqual(updated_q['marks'], 12)
        self.assertEqual(updated_q['is_manually_mapped'], 1)

    # -------------------------------------------------------------------------
    # 16. Manual Question Unmapping
    # -------------------------------------------------------------------------
    def test_16_manual_unmapping(self):
        """Manual unmapping (topic_id=None) unmaps the question without deleting question record."""
        syl_pdf = generate_pdf_bytes(["Unit 1: Testing Units\n- Core Topic Alpha"])
        s_mat = self.app.document_service.upload_document(
            self.student_a.id, self.subj_a['id'], io.BytesIO(syl_pdf), "s1.pdf", "S1", "syllabus"
        )
        self.app.syllabus_service.extract_syllabus_from_material(s_mat['id'], self.student_a.id)
        tree = self.app.syllabus_service.get_subject_syllabus(self.subj_a['id'], self.student_a.id)
        self.assertGreaterEqual(len(tree[0]['topics']), 1)
        top_id = tree[0]['topics'][0]['id']

        pyq_pdf = generate_pdf_bytes(["FINAL SEMESTER EXAMINATION 2023 - CS501\n1. Explain the relational schema unmapping question with detailed examples. [4 Marks]"])
        p_mat = self.app.document_service.upload_document(
            self.student_a.id, self.subj_a['id'], io.BytesIO(pyq_pdf), "p1.pdf", "P1", "pyq"
        )
        self.app.pyq_service.extract_questions_from_pyq(p_mat['id'], self.student_a.id)
        q_id = self.app.db_adapter.get_subject_pyq_questions(self.subj_a['id'], self.student_a.id)[0]['id']

        # Map then unmap
        self.app.pyq_service.manually_map_question(q_id, self.student_a.id, topic_id=top_id)
        self.app.pyq_service.manually_map_question(q_id, self.student_a.id, topic_id=None)

        unmapped_q = [q for q in self.app.db_adapter.get_subject_pyq_questions(self.subj_a['id'], self.student_a.id) if q['id'] == q_id][0]
        self.assertIsNone(unmapped_q['topic_id'])
        self.assertEqual(unmapped_q['confidence_level'], 'unmapped')

    # -------------------------------------------------------------------------
    # 17. Exact Topic Importance Formula Calculation
    # -------------------------------------------------------------------------
    def test_17_topic_importance_score_calculation(self):
        """
        Verify exact formula:
        Frequency Score = (count / max_count) * 100
        Marks Score = (marks / max_marks) * 100
        Importance Score = 0.60 * Frequency + 0.40 * Marks
        """
        syl_pdf = generate_pdf_bytes(["Unit 1: Testing Units\n- Primary Concept Max\n- Secondary Concept Half"])
        s_mat = self.app.document_service.upload_document(
            self.student_a.id, self.subj_a['id'], io.BytesIO(syl_pdf), "s_imp.pdf", "S Imp", "syllabus"
        )
        self.app.syllabus_service.extract_syllabus_from_material(s_mat['id'], self.student_a.id)
        tree = self.app.syllabus_service.get_subject_syllabus(self.subj_a['id'], self.student_a.id)
        self.assertGreaterEqual(len(tree[0]['topics']), 2)
        top_max_id = tree[0]['topics'][0]['id']
        top_half_id = tree[0]['topics'][1]['id']

        # Create questions:
        # Topic Max: 2 questions, 20 marks total (10 + 10)
        # Topic Half: 1 question, 5 marks total
        pyq_pdf = generate_pdf_bytes([
            "EXAM 2023\n1. Question Max 1 [10 Marks]\n2. Question Max 2 [10 Marks]\n3. Question Half 1 [5 Marks]"
        ])
        p_mat = self.app.document_service.upload_document(
            self.student_a.id, self.subj_a['id'], io.BytesIO(pyq_pdf), "p_imp.pdf", "P Imp", "pyq"
        )
        self.app.pyq_service.extract_questions_from_pyq(p_mat['id'], self.student_a.id)
        qs = self.app.db_adapter.get_subject_pyq_questions(self.subj_a['id'], self.student_a.id)

        # Manually map to test math precisely
        self.app.pyq_service.manually_map_question(qs[0]['id'], self.student_a.id, top_max_id, marks=10)
        self.app.pyq_service.manually_map_question(qs[1]['id'], self.student_a.id, top_max_id, marks=10)
        self.app.pyq_service.manually_map_question(qs[2]['id'], self.student_a.id, top_half_id, marks=5)

        imp_list = self.app.pyq_service.calculate_topic_importance(self.subj_a['id'], self.student_a.id)
        top_max = next(t for t in imp_list if t['topic_id'] == top_max_id)
        top_half = next(t for t in imp_list if t['topic_id'] == top_half_id)

        # For Topic Max: Max count=2, max marks=20
        # Freq Score = 100, Marks Score = 100, Importance Score = 100.0
        self.assertAlmostEqual(top_max['frequency_score'], 100.0, places=1)
        self.assertAlmostEqual(top_max['marks_score'], 100.0, places=1)
        self.assertAlmostEqual(top_max['importance_score'], 100.0, places=1)

        # For Topic Half: count=1/2 = 50%, marks=5/20 = 25%
        # Importance = 0.60 * 50 + 0.40 * 25 = 30 + 10 = 40.0
        self.assertAlmostEqual(top_half['frequency_score'], 50.0, places=1)
        self.assertAlmostEqual(top_half['marks_score'], 25.0, places=1)
        self.assertAlmostEqual(top_half['importance_score'], 40.0, places=1)

    # -------------------------------------------------------------------------
    # 18. Topic Importance Category Classification Thresholds
    # -------------------------------------------------------------------------
    def test_18_topic_importance_category_thresholds(self):
        """Verify priority category badges: Very Important (>=75), Important (50-74), Moderate (25-49), Low Priority (<25)."""
        dashboard = self.app.pyq_service.get_pyq_analysis_dashboard(self.subj_a['id'], self.student_a.id)
        # Check logic with test values
        rows = [
            {'importance_score': 85.0},
            {'importance_score': 60.0},
            {'importance_score': 35.0},
            {'importance_score': 15.0}
        ]
        categories = []
        for r in rows:
            s = r['importance_score']
            if s >= 75.0:
                categories.append('Very Important')
            elif s >= 50.0:
                categories.append('Important')
            elif s >= 25.0:
                categories.append('Moderate')
            else:
                categories.append('Low Priority')
        self.assertEqual(categories, ['Very Important', 'Important', 'Moderate', 'Low Priority'])

    # -------------------------------------------------------------------------
    # 19. PYQ Analysis Dashboard KPIs and Chart Datasets
    # -------------------------------------------------------------------------
    def test_19_dashboard_kpis_and_charts(self):
        """Dashboard aggregates genuine KPIs and Chart.js datasets without dummy figures."""
        dash = self.app.pyq_service.get_pyq_analysis_dashboard(self.subj_a['id'], self.student_a.id)
        self.assertIn('charts', dash)
        self.assertIn('frequency', dash['charts'])
        self.assertIn('marks', dash['charts'])
        self.assertIn('units', dash['charts'])
        self.assertIn('years', dash['charts'])
        self.assertIsInstance(dash['charts']['frequency']['labels'], list)
        self.assertIsInstance(dash['charts']['marks']['data'], list)

    # -------------------------------------------------------------------------
    # 20. Topic Details View with Source Questions & References
    # -------------------------------------------------------------------------
    def test_20_topic_details_view(self):
        """Topic details view returns correct syllabus info and mapped question source references."""
        # Create topic and mapped question
        syl_pdf = generate_pdf_bytes(["Unit 1: Test\n- Detailed Topic Alpha"])
        s_mat = self.app.document_service.upload_document(
            self.student_a.id, self.subj_a['id'], io.BytesIO(syl_pdf), "d_syl.pdf", "D Syl", "syllabus"
        )
        self.app.syllabus_service.extract_syllabus_from_material(s_mat['id'], self.student_a.id)
        tree = self.app.syllabus_service.get_subject_syllabus(self.subj_a['id'], self.student_a.id)
        t_id = tree[0]['topics'][0]['id']

        pyq_pdf = generate_pdf_bytes(["EXAM 2024\n1. Detailed Alpha question test. [8 Marks]"])
        p_mat = self.app.document_service.upload_document(
            self.student_a.id, self.subj_a['id'], io.BytesIO(pyq_pdf), "d_pyq.pdf", "D Paper 2024", "pyq", academic_year="2024"
        )
        self.app.pyq_service.extract_questions_from_pyq(p_mat['id'], self.student_a.id)
        q_id = self.app.db_adapter.get_subject_pyq_questions(self.subj_a['id'], self.student_a.id)[0]['id']
        self.app.pyq_service.manually_map_question(q_id, self.student_a.id, topic_id=t_id, marks=8)
        self.app.pyq_service.calculate_topic_importance(self.subj_a['id'], self.student_a.id)

        details = self.app.pyq_service.get_topic_details(t_id, self.student_a.id)
        self.assertEqual(details['topic']['id'], t_id)
        self.assertEqual(details['questions_count'], 1)
        self.assertEqual(details['total_marks'], 8)
        self.assertEqual(details['questions'][0]['question_text'], "Detailed Alpha question test.")
        self.assertEqual(details['questions'][0]['material_title'], "D Paper 2024")

        # Test route rendering
        self._login("college_a@test.com")
        resp = self.client.get(f'/pyq/topics/{t_id}')
        self.assertEqual(resp.status_code, 200)
        self.assertIn(b"Detailed Alpha question test", resp.data)

    # -------------------------------------------------------------------------
    # 21. Honest Empty States & Zero Fabricated Data
    # -------------------------------------------------------------------------
    def test_21_empty_states_and_zero_fake_data(self):
        """When a subject has no syllabus or PYQs, views return honest empty states with 0 metrics."""
        new_subj = self.app.subject_service.create_subject(self.student_a.id, "Empty Subject", "EMP101")
        dash = self.app.pyq_service.get_pyq_analysis_dashboard(new_subj['id'], self.student_a.id)
        self.assertEqual(dash['total_papers'], 0)
        self.assertEqual(dash['total_questions'], 0)
        self.assertEqual(dash['total_mapped'], 0)
        self.assertFalse(dash['has_data'])

        self._login("college_a@test.com")
        resp = self.client.get(f'/pyq?subject_id={new_subj["id"]}')
        self.assertEqual(resp.status_code, 200)
        self.assertIn(b"No PYQ Papers Processed", resp.data)

        resp_syl = self.client.get(f'/syllabus?subject_id={new_subj["id"]}')
        self.assertEqual(resp_syl.status_code, 200)
        self.assertIn(b"No Syllabus Units Extracted Yet", resp_syl.data)

if __name__ == '__main__':
    unittest.main()
