import os
from reportlab.lib.pagesizes import letter
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, PageBreak
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib import colors

OUT_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..', 'sample_test_data'))
os.makedirs(OUT_DIR, exist_ok=True)

styles = getSampleStyleSheet()
title_style = ParagraphStyle(
    'DocTitle',
    parent=styles['Heading1'],
    fontSize=18,
    leading=22,
    textColor=colors.HexColor('#1E293B'),
    spaceAfter=12
)
h1_style = ParagraphStyle(
    'SectionH1',
    parent=styles['Heading2'],
    fontSize=14,
    leading=18,
    textColor=colors.HexColor('#2563EB'),
    spaceBefore=14,
    spaceAfter=8
)
h2_style = ParagraphStyle(
    'SectionH2',
    parent=styles['Heading3'],
    fontSize=11,
    leading=15,
    textColor=colors.HexColor('#0F172A'),
    spaceBefore=8,
    spaceAfter=4
)
body_style = ParagraphStyle(
    'BodyTextCustom',
    parent=styles['Normal'],
    fontSize=9.5,
    leading=13.5,
    textColor=colors.HexColor('#334155'),
    spaceAfter=6
)

# -----------------------------------------------------------------------------
# 1. College DBMS Syllabus PDF
# -----------------------------------------------------------------------------
def build_dbms_syllabus():
    pdf_path = os.path.join(OUT_DIR, '01_College_DBMS_Syllabus.pdf')
    doc = SimpleDocTemplate(pdf_path, pagesize=letter, leftMargin=54, rightMargin=54, topMargin=54, bottomMargin=54)
    story = []
    story.append(Paragraph("University Curriculum & Syllabus Specification", title_style))
    story.append(Paragraph("Course: B.Tech Computer Science & Engineering | Semester: V<br/>Subject: Database Management Systems (CS-501) | Credits: 4", body_style))
    story.append(Spacer(1, 12))

    story.append(Paragraph("UNIT I: Introduction & Relational Data Model", h1_style))
    story.append(Paragraph("Overview of File Processing vs Database Systems. Three-tier schema architecture, data independence (physical and logical). Entity-Relationship (ER) modeling, enhanced ER diagrams. Relational Data Model concepts, constraints, schema diagrams. Relational Algebra operations: selection, projection, set operations, Cartesian product, join, and division. Tuple relational calculus and domain relational calculus.", body_style))

    story.append(Paragraph("UNIT II: SQL and Relational Query Optimization", h1_style))
    story.append(Paragraph("Structured Query Language (SQL) data definition language (DDL) and data manipulation language (DML). Integrity constraints, primary key, foreign key, unique, check. Complex SQL queries, nested subqueries, correlated subqueries, set comparison operators. Aggregate functions, GROUP BY, HAVING. Joins: inner join, left outer join, right outer join, full outer join. Views, assertions, triggers, and query execution plans.", body_style))

    story.append(Paragraph("UNIT III: Relational Schema Design & Normalization", h1_style))
    story.append(Paragraph("Pitfalls in relational database design, redundancy, update anomalies, deletion anomalies. Functional dependencies, closure of a set of functional dependencies, Armstrong's axioms. Canonical cover of functional dependencies. Normal forms based on primary keys: First Normal Form (1NF), Second Normal Form (2NF), Third Normal Form (3NF). Boyce-Codd Normal Form (BCNF), testing for BCNF, lossless join decomposition, dependency preservation. Multivalued dependencies and Fourth Normal Form (4NF).", body_style))

    story.append(Paragraph("UNIT IV: Transaction Processing & Concurrency Control", h1_style))
    story.append(Paragraph("Transaction concept, state diagram, ACID properties (Atomicity, Consistency, Isolation, Durability). Concurrent executions, serializability: conflict serializability, view serializability, precedence graphs. Concurrency control protocols: Lock-based protocols, Two-Phase Locking (2PL), Strict Two-Phase Locking, Rigorous 2PL. Deadlock handling: prevention, detection, wait-for graphs, recovery from deadlock. Timestamp-based ordering protocol and validation-based protocols.", body_style))

    story.append(Paragraph("UNIT V: Storage Structure & Crash Recovery", h1_style))
    story.append(Paragraph("Physical storage media hierarchy, file organization, organization of records in files. Indexing techniques: dense index, sparse index, clustered index, primary index, secondary index. B-Tree and B+ Tree indexing structures, insertion and deletion algorithms. Failure classification, storage structures, log-based recovery, Write-Ahead Logging (WAL) protocol, deferred database modification, immediate database modification, checkpointing, shadow paging recovery.", body_style))

    doc.build(story)
    print(f"Generated: {pdf_path}")

# -----------------------------------------------------------------------------
# 2. College DBMS PYQ 2023 PDF
# -----------------------------------------------------------------------------
def build_dbms_pyq_2023():
    pdf_path = os.path.join(OUT_DIR, '02_College_DBMS_PYQ_2023.pdf')
    doc = SimpleDocTemplate(pdf_path, pagesize=letter, leftMargin=54, rightMargin=54, topMargin=54, bottomMargin=54)
    story = []
    story.append(Paragraph("UNIVERSITY END SEMESTER EXAMINATION - MAY / JUNE 2023", title_style))
    story.append(Paragraph("Branch: Computer Science & Engineering | Semester: V<br/>Subject: Database Management Systems (CS-501) | Time: 3 Hours | Max Marks: 100", body_style))
    story.append(Spacer(1, 10))

    story.append(Paragraph("SECTION A (Attempt all questions - 5 Marks each)", h1_style))
    story.append(Paragraph("Q.1 Explain the difference between physical data independence and logical data independence with architecture diagrams. [5 Marks]", body_style))
    story.append(Paragraph("Q.2 Define Boyce-Codd Normal Form (BCNF). How does it differ from Third Normal Form (3NF)? [5 Marks]", body_style))
    story.append(Paragraph("Q.3 Describe the ACID properties of a database transaction. Explain Atomicity with a banking fund transfer example. [5 Marks]", body_style))
    story.append(Paragraph("Q.4 Explain the Two-Phase Locking (2PL) protocol. How does it ensure conflict serializability? [5 Marks]", body_style))
    story.append(Paragraph("Q.5 What is a functional dependency? State and explain Armstrong's Axioms for functional dependencies. [5 Marks]", body_style))

    story.append(PageBreak())
    story.append(Paragraph("SECTION B (Long Answer Questions - 10 Marks each)", h1_style))
    story.append(Paragraph("Q.6 Consider a relation schema R(A, B, C, D, E) with functional dependencies F = {A -> B, BC -> D, E -> C}. Determine the candidate keys and decompose R into Boyce-Codd Normal Form (BCNF) ensuring lossless join. [10 Marks]", body_style))
    story.append(Paragraph("Q.7 Explain the Write-Ahead Logging (WAL) protocol and describe the checkpointing mechanism used during system crash recovery. [10 Marks]", body_style))
    story.append(Paragraph("Q.8 Differentiate between B-Tree and B+ Tree indexing structures. Illustrate search and insertion operations in a B+ Tree of order 3. [10 Marks]", body_style))
    story.append(Paragraph("Q.9 Describe Deadlock Prevention techniques in transaction processing. How does a Wait-For Graph (WFG) help in deadlock detection? [10 Marks]", body_style))
    story.append(Paragraph("Q.10 Explain Relational Algebra operations: Selection, Projection, Natural Join, and Division with formal definitions and example queries. [10 Marks]", body_style))

    doc.build(story)
    print(f"Generated: {pdf_path}")

# -----------------------------------------------------------------------------
# 3. College DBMS PYQ 2024 PDF
# -----------------------------------------------------------------------------
def build_dbms_pyq_2024():
    pdf_path = os.path.join(OUT_DIR, '03_College_DBMS_PYQ_2024.pdf')
    doc = SimpleDocTemplate(pdf_path, pagesize=letter, leftMargin=54, rightMargin=54, topMargin=54, bottomMargin=54)
    story = []
    story.append(Paragraph("UNIVERSITY END SEMESTER EXAMINATION - MAY / JUNE 2024", title_style))
    story.append(Paragraph("Branch: Computer Science & Engineering | Semester: V<br/>Subject: Database Management Systems (CS-501) | Time: 3 Hours | Max Marks: 100", body_style))
    story.append(Spacer(1, 10))

    story.append(Paragraph("SECTION A (Short Answer Questions - 5 Marks each)", h1_style))
    story.append(Paragraph("Q.1 State the Boyce-Codd Normal Form (BCNF) conditions and explain why BCNF is stricter than 3NF. [5 Marks]", body_style))
    story.append(Paragraph("Q.2 What is a deadlock? Explain deadlock detection using a Wait-For Graph with an illustrative cycle. [5 Marks]", body_style))
    story.append(Paragraph("Q.3 Differentiate between Conflict Serializability and View Serializability with precedence testing. [5 Marks]", body_style))
    story.append(Paragraph("Q.4 Explain the significance of the Write-Ahead Logging (WAL) protocol in maintaining database durability. [5 Marks]", body_style))

    story.append(PageBreak())
    story.append(Paragraph("SECTION B (Comprehensive Questions - 10 Marks each)", h1_style))
    story.append(Paragraph("Q.5 Explain the Two-Phase Locking (2PL) protocol in detail. Differentiate between Growing Phase and Shrinking Phase. What is Strict 2PL and how does it prevent cascading rollbacks? [10 Marks]", body_style))
    story.append(Paragraph("Q.6 Describe the ACID properties of a database transaction in detail. How does the database recovery manager ensure Atomicity and Durability after a sudden power loss? [10 Marks]", body_style))
    story.append(Paragraph("Q.7 Given relation R(P, Q, R, S, T) with functional dependencies {P -> QR, RS -> T, Q -> S}. Find the closure of attribute set (P, Q) and test whether the decomposition is in 3NF and BCNF. [10 Marks]", body_style))
    story.append(Paragraph("Q.8 Explain the structure of B+ Tree index files. Compare search performance of B+ Trees against traditional binary search trees for disk-based databases. [10 Marks]", body_style))

    doc.build(story)
    print(f"Generated: {pdf_path}")

# -----------------------------------------------------------------------------
# 4. College DBMS Lecture Notes PDF (for RAG AI Tutor)
# -----------------------------------------------------------------------------
def build_dbms_notes():
    pdf_path = os.path.join(OUT_DIR, '04_College_DBMS_Lecture_Notes.pdf')
    doc = SimpleDocTemplate(pdf_path, pagesize=letter, leftMargin=54, rightMargin=54, topMargin=54, bottomMargin=54)
    story = []
    story.append(Paragraph("Academic Lecture Notes: Database Systems & Theory", title_style))
    story.append(Paragraph("Prepared by Dept of Computer Science & Engineering | Exam Revision Companion", body_style))
    story.append(Spacer(1, 10))

    story.append(Paragraph("Chapter 1: Normalization & Schema Refinement", h1_style))
    story.append(Paragraph("Normalization is a systematic database design approach that minimizes data redundancy and avoids update, insertion, and deletion anomalies. Functional dependencies represent constraints between sets of attributes in a relation.", body_style))
    story.append(Paragraph("First Normal Form (1NF) requires all attribute values to be atomic, meaning domains contain only indivisible values without multi-valued or composite attributes.", body_style))
    story.append(Paragraph("Second Normal Form (2NF) requires the relation to be in 1NF and have no partial dependency, meaning every non-prime attribute must be fully functionally dependent on the entire primary key, not a proper subset.", body_style))
    story.append(Paragraph("Third Normal Form (3NF) requires 2NF compliance and no transitive dependencies. Formally, for every non-trivial dependency X -> A, either X is a superkey or A is a prime attribute.", body_style))
    story.append(Paragraph("Boyce-Codd Normal Form (BCNF) is a stricter variant of 3NF. A relation schema R is in BCNF with respect to a set of functional dependencies F if, for every non-trivial functional dependency X -> A, X is strictly a superkey of R. BCNF eliminates all redundancy based on functional dependencies, although some decompositions may not preserve all functional dependencies.", body_style))

    story.append(PageBreak())
    story.append(Paragraph("Chapter 2: Transaction Management & ACID Properties", h1_style))
    story.append(Paragraph("A transaction is a logical unit of database processing that includes one or more database access operations. To preserve integrity, transactions must satisfy four fundamental ACID properties:", body_style))
    story.append(Paragraph("1. Atomicity: The all-or-nothing property. Either all operations of the transaction are executed and committed to the database, or none are. If a transaction fails midway, all partial updates are completely rolled back using undo log records.", body_style))
    story.append(Paragraph("2. Consistency: Execution of a transaction in isolation preserves database integrity constraints. If the database starts in a valid consistent state, upon successful completion it must transition to another valid consistent state.", body_style))
    story.append(Paragraph("3. Isolation: The execution of a transaction should not be interfered with by any other concurrent transactions. Intermediate transaction states must remain invisible to other concurrent operations to prevent dirty reads and unrepeatable reads.", body_style))
    story.append(Paragraph("4. Durability: Once a transaction commits successfully, its updates become permanent in the database and will survive any subsequent system crash, server restart, or media failure.", body_style))

    story.append(PageBreak())
    story.append(Paragraph("Chapter 3: Concurrency Control & Two-Phase Locking", h1_style))
    story.append(Paragraph("When multiple transactions run concurrently, their operations must be scheduled to preserve conflict serializability. The Two-Phase Locking (2PL) protocol is the standard mechanism ensuring serializability:", body_style))
    story.append(Paragraph("Under 2PL, each transaction must execute in two distinct sequential phases:<br/>1. Growing Phase: The transaction may acquire shared locks (S) for reading and exclusive locks (X) for writing, but cannot release any lock.<br/>2. Shrinking Phase: The transaction may release locks, but cannot acquire any new lock once the first lock is released.", body_style))
    story.append(Paragraph("Strict Two-Phase Locking (Strict 2PL) is an important enhancement where a transaction holds all its exclusive locks until the transaction commits or aborts. Strict 2PL guarantees that executions are not only conflict serializable, but also strict and recoverable, completely preventing cascading rollbacks.", body_style))
    story.append(Paragraph("Deadlock Handling: A deadlock occurs when two or more transactions are in a simultaneous wait state, each waiting for a lock held by the other. Deadlocks can be prevented using timestamp ordering (Wait-Die and Wound-Wait schemes) or detected periodically by building a Wait-For Graph (WFG). If a directed cycle exists in the WFG, a deadlock has occurred and the system aborts a victim transaction.", body_style))

    story.append(PageBreak())
    story.append(Paragraph("Chapter 4: Crash Recovery & Write-Ahead Logging", h1_style))
    story.append(Paragraph("The recovery manager ensures atomicity and durability in the presence of failures using log-based recovery techniques. The system maintains an append-only transaction log on stable storage recording every modification: start, write (old value, new value), commit, or abort.", body_style))
    story.append(Paragraph("The Write-Ahead Logging (WAL) protocol dictates two critical invariants:<br/>1. The log record corresponding to a database modification must be flushed to stable storage before the modified database buffer page is written to disk.<br/>2. All log records for a transaction must be flushed to stable storage before the transaction commit record is written.", body_style))
    story.append(Paragraph("Checkpointing: To prevent scanning the entire historical log during crash recovery, the database periodically issues a checkpoint. It flushes dirty buffer pages to disk and writes a checkpoint record containing active transactions. During recovery, the system only needs to process log records from the latest checkpoint forward, drastically speeding up recovery time.", body_style))

    doc.build(story)
    print(f"Generated: {pdf_path}")

# -----------------------------------------------------------------------------
# 5. School Class 10 Science Syllabus PDF
# -----------------------------------------------------------------------------
def build_school_science_syllabus():
    pdf_path = os.path.join(OUT_DIR, '05_School_Class10_Science_Syllabus.pdf')
    doc = SimpleDocTemplate(pdf_path, pagesize=letter, leftMargin=54, rightMargin=54, topMargin=54, bottomMargin=54)
    story = []
    story.append(Paragraph("Central Board of Secondary Education (CBSE)", title_style))
    story.append(Paragraph("Class 10 Science Curriculum (Subject Code: 086) | Academic Session 2024-25", body_style))
    story.append(Spacer(1, 10))

    story.append(Paragraph("Chapter 1: Chemical Reactions and Equations", h1_style))
    story.append(Paragraph("Chemical equation, balanced chemical equation, implications of a balanced chemical equation. Types of chemical reactions: combination reaction, decomposition reaction, displacement reaction, double displacement reaction, precipitation reaction, neutralization, oxidation and reduction. Effects of oxidation reactions in everyday life: corrosion and rancidity.", body_style))

    story.append(Paragraph("Chapter 2: Acids, Bases and Salts", h1_style))
    story.append(Paragraph("Their definitions in terms of furnishing of H+ and OH- ions, general properties, examples and uses. Neutralization reaction, concept of pH scale (definition relating to logarithm not required), importance of pH in everyday life. Preparation and uses of Sodium Hydroxide, Bleaching powder, Baking soda, Washing soda and Plaster of Paris.", body_style))

    story.append(Paragraph("Chapter 6: Life Processes", h1_style))
    story.append(Paragraph("Basic concept of nutrition, respiration, transport and excretion in plants and animals. Autotrophic and heterotrophic nutrition in humans and green plants. Aerobic and anaerobic respiration. Circulatory system in humans: heart structure, double circulation. Transportation of water and food in plants: xylem and phloem. Human excretory system and nephron functioning.", body_style))

    doc.build(story)
    print(f"Generated: {pdf_path}")

# -----------------------------------------------------------------------------
# 6. School Class 10 Science PYQ 2024 PDF
# -----------------------------------------------------------------------------
def build_school_science_pyq():
    pdf_path = os.path.join(OUT_DIR, '06_School_Class10_Science_PYQ_2024.pdf')
    doc = SimpleDocTemplate(pdf_path, pagesize=letter, leftMargin=54, rightMargin=54, topMargin=54, bottomMargin=54)
    story = []
    story.append(Paragraph("CBSE ALL INDIA SECONDARY SCHOOL EXAMINATION 2024", title_style))
    story.append(Paragraph("Class: 10 | Subject: Science (086) | Time: 3 Hours | Max Marks: 80", body_style))
    story.append(Spacer(1, 10))

    story.append(Paragraph("SECTION A (Objective & Short Questions)", h1_style))
    story.append(Paragraph("1. Write the balanced chemical equation when iron reacts with steam to form iron oxide and hydrogen gas. [2 Marks]", body_style))
    story.append(Paragraph("2. A solution turns red litmus blue; what is its likely pH range? Explain why tooth decay occurs when mouth pH falls below 5.5. [3 Marks]", body_style))
    story.append(Paragraph("3. Differentiate between autotrophic nutrition in plants and heterotrophic nutrition in animals with chemical reactions. [3 Marks]", body_style))

    story.append(Paragraph("SECTION B (Long Answer Questions)", h1_style))
    story.append(Paragraph("4. Describe the human excretory system. Draw a neat diagram of a nephron and explain how urine is filtered and collected. [5 Marks]", body_style))
    story.append(Paragraph("5. Define oxidation and reduction in terms of gain or loss of oxygen. Explain corrosion of iron and rancidity in food with prevention methods. [5 Marks]", body_style))
    story.append(Paragraph("6. Explain the preparation, chemical formula, and two practical uses of Bleaching Powder and Baking Soda. [5 Marks]", body_style))

    doc.build(story)
    print(f"Generated: {pdf_path}")

if __name__ == '__main__':
    build_dbms_syllabus()
    build_dbms_pyq_2023()
    build_dbms_pyq_2024()
    build_dbms_notes()
    build_school_science_syllabus()
    build_school_science_pyq()
    print("All sample test PDFs generated successfully in sample_test_data/!")
