# ExamPilot: System Architecture Specification

> **Document Version:** 6.0.0 (Phases 1–6: Completed and Stabilized; Phase 7: Pending – Not Started, Awaiting User Authorization)  
> **Status:** Architecture Blueprint  
> **Pattern:** Modular Hexagonal / Ports & Adapters Architecture  

---

## 1. High-Level Architectural Overview

ExamPilot follows a clean **Modular Layered Architecture** augmented with the **Ports & Adapters (Hexagonal)** design pattern. This decouples core business logic, syllabus management, and diagnostic algorithms from infrastructural dependencies such as specific database engines, file storage systems, and AI inference backends.

```
                      +---------------------------------------+
                      |         PRESENTATION LAYER            |
                      |   HTML5 / Modern CSS / Vanilla JS     |
                      |     Bootstrap 5 + Chart.js + Mermaid  |
                      +-------------------+-------------------+
                                          | HTTP / JSON REST
                                          v
                      +---------------------------------------+
                      |          APPLICATION LAYER            |
                      |         Flask Blueprint Routes        |
                      |   (Auth, Subjects, PYQ, Tutor, etc.)  |
                      +-------------------+-------------------+
                                          |
                                          v
                      +---------------------------------------+
                      |            SERVICE LAYER              |
                      |  AuthService, DocumentService,        |
                      |  PYQService, RAGService, QuizService  |
                      +---+---------------+---------------+---+
                          |               |               |
           +--------------+               |               +--------------+
           |                              |                              |
           v                              v                              v
+---------------------+        +---------------------+        +---------------------+
|   DATABASE PORT     |        |    STORAGE PORT     |        |       AI PORT       |
| BaseDatabaseAdapter |        | BaseStorageAdapter  |        |    BaseAIAdapter    |
+----------+----------+        +----------+----------+        +----------+----------+
           |                              |                              |
     +-----+-----+                  +-----+-----+                  +-----+-----+
     |           |                  |           |                  |           |
     v           v                  v           v                  v           v
+---------+ +----------+      +-----------+ +-------+       +-----------+ +---------+
| SQLite  | | Cloudant |      | Local Disk| |  IBM  |       |   Local   | |   IBM   |
| Adapter | | Adapter  |      |  Adapter  | |  COS  |       | RAG / NLP | | watsonx |
+---------+ +----------+      +-----------+ +-------+       +-----------+ +---------+
```

---

## 2. Pluggable Adapter Subsystems (Ports & Adapters)

### 2.1 Database Adapter Subsystem
The persistence layer defines an abstract contract `BaseDatabaseAdapter`. Business logic interacts exclusively with this interface.
* **`BaseDatabaseAdapter` Contract:**
  * `initialize_schema()`: Bootstraps tables/collections and indexes.
  * `create_user(user_data)` / `get_user_by_email(email)` / `get_user_by_id(user_id)`.
  * `create_subject(...)` / `get_user_subjects(user_id)` / `get_subject_details(subject_id)`.
  * `save_syllabus_tree(subject_id, units, topics)`.
  * `save_document_chunks(material_id, chunks)`.
  * `record_pyq_analysis(subject_id, analysis_results)`.
  * `get_topic_importance_rankings(subject_id)`.
  * `save_quiz_attempt(attempt_data)` / `get_mastery_matrix(user_id, subject_id)`.
* **Implementations:**
  1. **`SQLiteDatabaseAdapter` (Local Default):** High-performance relational implementation utilizing SQLite with Foreign Key support and WAL (Write-Ahead Logging) mode.
  2. **`CloudantDatabaseAdapter` (IBM Cloud Future Target):** JSON document store adapter leveraging `ibmcloudant` SDK with Cloudant Query and Mango indexes.
* **Switching Mechanism:** Driven by `DATABASE_BACKEND` environment variable (`sqlite` vs `cloudant`). The application factory performs strict startup validation; unconfigured or unsupported backends raise explicit `ValueError` exceptions immediately rather than silently failing or falling back.

### 2.2 File Storage Adapter Subsystem
All physical documents (textbooks, lecture slides, notes, PYQ papers) are managed via `BaseStorageAdapter`.
* **`BaseStorageAdapter` Contract:**
  * `save_file(file_stream, destination_path, metadata)`: Persists byte streams and returns unique storage identifiers.
  * `retrieve_file(storage_id)`: Fetches binary stream for processing.
  * `delete_file(storage_id)`: Removes file upon material deletion.
  * `get_public_or_signed_url(storage_id)`: Generates localized download URL or signed CDN link.
* **Implementations:**
  1. **`LocalStorageAdapter` (Local Default):** Secure local filesystem storage with path sanitization to prevent path traversal attacks.
  2. **`COSStorageAdapter` (IBM Cloud Future Target):** S3-compatible IBM Cloud Object Storage integration with bucket partitioning.
* **Switching Mechanism:** Driven by `STORAGE_BACKEND` environment variable (`local` vs `ibm_cos`) with strict adapter validation on initialization.

### 2.3 AI & Answer Generation Subsystem
The cognitive learning pipeline is isolated behind `BaseAIAdapter`.
* **`BaseAIAdapter` Contract:**
  * `generate_embeddings(text_chunks)`: Produces vector representations.
  * `retrieve_context(query, subject_id, top_k)`: Performs semantic vector / BM25 search.
  * `generate_answer(query, retrieved_chunks, language_mode)`: Constructs grounded academic responses.
  * `generate_notes(topic_id, chunks, note_format, language_mode)`: Generates structured revision summaries.
  * `generate_quiz(topic_id, chunks, question_count)`: Synthesizes MCQs and short questions.
* **Implementations:**
  1. **`LocalRAGAdapter` (Local Default):** Uses local sentence-transformers, scikit-learn TF-IDF/cosine similarity, and an extractive/template-driven grounded synthesis engine that requires **zero external API keys or cloud tokens**.
  2. **`WatsonxAIAdapter` (IBM Cloud Future Target):** Connects to IBM watsonx.ai foundation models (Granite / Llama-3) via the IBM Watson Machine Learning SDK.
* **Switching Mechanism:** Driven by `AI_BACKEND` environment variable (`local` vs `watsonx`) with strict validation.

### 2.4 Security & Routing Safety
* **Open Redirect Defense:** The authentication subsystem utilizes `is_safe_redirect_url` to inspect redirect targets (`next` parameter). It rejects protocol-relative targets (e.g., `//evil.com`), backslash escapes (e.g., `/\\evil.com`), and non-local schemes.
* **Non-Destructive Plan Regeneration & Capacity Enforcement:** The adaptive planner enforces strict daily minute capacity limits ($60\text{ min}$, $120\text{ min}$, etc.) without overflowing into full days. Plan regeneration utilizes `delete_uncompleted_plan_tasks` to preserve existing completed task history and study streaks. Completed tasks are strictly immutable and cannot be rescheduled or rebalanced.

---

## 3. Directory Layout Specification

```
exampilot/
├── config/
│   ├── __init__.py
│   ├── default.py             # Base configuration defaults
│   ├── development.py         # Local development settings
│   └── production.py          # Production & Cloud deployment settings
├── backend/
│   ├── __init__.py            # Flask App Factory (create_app)
│   ├── adapters/
│   │   ├── database/
│   │   │   ├── __init__.py
│   │   │   ├── base.py        # Abstract BaseDatabaseAdapter
│   │   │   ├── sqlite_adapter.py
│   │   │   └── cloudant_adapter.py
│   │   ├── storage/
│   │   │   ├── __init__.py
│   │   │   ├── base.py        # Abstract BaseStorageAdapter
│   │   │   ├── local_storage_adapter.py
│   │   │   └── cos_adapter.py
│   │   └── ai/
│   │       ├── __init__.py
│   │       ├── base.py        # Abstract BaseAIAdapter
│   │       ├── local_rag_adapter.py
│   │       └── watsonx_adapter.py
│   ├── models/
│   │   ├── __init__.py
│   │   ├── user.py
│   │   ├── subject.py
│   │   ├── material.py
│   │   ├── pyq.py
│   │   ├── quiz.py
│   │   └── study_plan.py
│   ├── services/
│   │   ├── __init__.py
│   │   ├── auth_service.py
│   │   ├── subject_service.py
│   │   ├── document_service.py
│   │   ├── pyq_service.py
│   │   ├── rag_service.py
│   │   ├── notes_service.py
│   │   ├── quiz_service.py
│   │   ├── planner_service.py
│   │   └── analytics_service.py
│   ├── routes/
│   │   ├── __init__.py
│   │   ├── auth_routes.py
│   │   ├── dashboard_routes.py
│   │   ├── subject_routes.py
│   │   ├── material_routes.py
│   │   ├── pyq_routes.py
│   │   ├── tutor_routes.py
│   │   ├── notes_routes.py
│   │   ├── video_routes.py
│   │   ├── quiz_routes.py
│   │   ├── weak_topic_routes.py
│   │   ├── planner_routes.py
│   │   ├── analytics_routes.py
│   │   └── settings_routes.py
│   ├── document_processing/
│   │   ├── __init__.py
│   │   ├── pdf_parser.py      # pdfplumber / pypdf text extraction
│   │   ├── chunker.py         # Windowed text chunking with overlap
│   │   └── cleaner.py         # Header, footer, formatting sanitizer
│   ├── topic_mapping/
│   │   ├── __init__.py
│   │   ├── extractor.py       # Syllabus unit & topic hierarchy parser
│   │   ├── matcher.py         # Document chunk-to-topic semantic matcher
│   │   └── importance_scorer.py # PYQ recurrence & mark weighting engine
│   ├── ai/
│   │   ├── __init__.py
│   │   ├── embeddings.py      # Local vector representations
│   │   ├── vector_index.py    # Local FAISS / Cosine index
│   │   └── prompt_templates.py # Multilingual & grounded academic templates
│   ├── planner/
│   │   ├── __init__.py
│   │   ├── scheduler.py       # Exam countdown & allocation scheduler
│   │   └── spaced_repetition.py # SuperMemo-2 / Leitner-based decay intervals
│   └── utils/
│       ├── __init__.py
│       ├── security.py        # Password hashing, token generators
│       ├── validators.py      # Input sanitation & schema validators
│       └── helpers.py         # Formatting, datetime, JSON response helpers
├── frontend/
│   ├── templates/
│   │   ├── base.html          # Master layout with responsive sidebar & theme toggle
│   │   ├── auth/
│   │   │   ├── login.html
│   │   │   └── register.html
│   │   ├── dashboard.html     # Modern SaaS KPI & Analytics Dashboard
│   │   ├── subjects.html      # Subject & Syllabus Manager
│   │   ├── materials.html     # PDF Ingestion & Study Material Hub
│   │   ├── pyq.html           # PYQ Analysis & Weightage Breakdown
│   │   ├── tutor.html         # Grounded RAG AI Tutor Chat View
│   │   ├── notes.html         # Personalised Notes & Cheat Sheets
│   │   ├── videos.html        # Curated Video Explanations
│   │   ├── quiz.html          # Interactive Diagnostic & Practice Quizzes
│   │   ├── weak_topics.html   # Vulnerability Radar & Intervention Hub
│   │   ├── planner.html       # Adaptive Timetable & Spaced Repetition
│   │   ├── analytics.html     # In-depth Progress, Mastery & Time Metrics
│   │   └── settings.html      # Preferences, Themes, Languages & Goals
│   └── static/
│       ├── css/
│       │   ├── main.css       # Core SaaS design system styling
│       │   ├── themes.css     # CSS variable tokens for Light/Dark themes
│       │   └── dashboard.css  # Layout grid, sidebar, cards & responsive styles
│       └── js/
│           ├── main.js        # Theme toggle, sidebar toggle, toast system
│           ├── dashboard.js   # Chart.js initialization & metric updates
│           └── api.js         # Frontend fetch wrapper with CSRF handling
├── uploads/
│   ├── materials/
│   ├── pyqs/
│   └── syllabus/
├── vector_store/              # Serialized local indexes
├── tests/
│   ├── __init__.py
│   ├── test_auth.py           # User registration, login, session tests
│   ├── test_adapters.py       # SQLite and Local Storage adapter tests
│   ├── test_app.py            # App factory and health check verification
│   └── conftest.py            # Pytest fixtures and mock contexts
├── app.py                     # Entry point for local WSGI server
├── requirements.txt           # Python dependency declarations
├── .env.example               # Environment configuration template
├── .gitignore                 # Exclusion rules (env, cache, uploads, db)
├── SPEC.md                    # System Requirements Specification
├── ARCHITECTURE.md            # System Architecture Specification
├── DATABASE_SCHEMA.md         # Database Schema & Entity Relationships
├── DEVELOPMENT_ROADMAP.md     # Phase-by-phase implementation schedule
└── README.md                  # Project overview, setup guide & documentation
```

---

## 4. Key Data & Control Pipelines

### 4.1 Document Ingestion & Chunking Pipeline
```
[Uploaded PDF]
      |
      v
[PDF Header & MIME Validation] ---> Validates %PDF magic bytes and 25MB max size
      |
      v
[pdfplumber Multi-page Parser] ---> Extracts page-by-page text & layout metadata
      |
      v
[Scanned PDF / OCR Detector] ---> If <50 chars extracted, flags ocr_needed=1 without hallucinating
      |
      v
[Text Sanitizer & Normalizer] ---> Removes headers, footers, duplicate whitespace
      |
      v
[Sliding Window Chunker] ---> Chunks into 300–500 words with 50-word sliding overlap
      |
      +---> [Storage Adapter] ---> Saves physical PDF to uploads/materials/
      |
      +---> [Database Adapter] ---> Stores chunk records with exact page_number, user_id, subject_id
      |
      +---> [Vector Index / AI Port] ---> TF-IDF / sentence-transformers vector retrieval ready
```

### 4.2 PYQ Topic Importance Scoring Pipeline
```
[Historical PYQ PDFs]
      |
      v
[Question Parser] ---> Extracts question text, sub-parts, year, and mark weightage
      |
      v
[Topic Matcher] ---> Classifies each question into syllabus topic via semantic similarity
      |
      v
[Recency & Frequency Engine] ---> Computes weighted appearance and mark tallies
      |
      v
[Importance Scorer] ---> Calculates composite priority score (High/Medium/Low Yield)
      |
      v
[Database Adapter] ---> Updates topic_importance records used by Tutor and Planner
```

### 4.3 Grounded RAG AI Tutor Pipeline
```
[Student Query]
      |
      v
[Embedder / Retriever] ---> Vector similarity + BM25 search against indexed chunks
      |
      v
[Context Ranker & Filter] ---> Selects top 3-5 most relevant chunks (with page numbers)
      |
      v
[Prompt Synthesizer] ---> Injects context + selected language (Hinglish/Hindi/English)
      |
      v
[AI Adapter (Local / Cloud)] ---> Generates grounded response with verified citations
      |
      v
[Response + Sources Rendered in Chat]
```

---

## 5. Security & Authentication Architecture

1. **Authentication:** Session-based authentication powered by Flask secure session cookies with `HttpOnly`, `SameSite=Lax`, and `Secure` attributes enabled for production.
2. **Password Storage:** Industry-standard password hashing using `werkzeug.security` (PBKDF2-HMAC-SHA256 with 260,000+ iterations).
3. **Input Sanitization:** Multi-layered validation:
   * Filename sanitization via `werkzeug.utils.secure_filename`.
   * MIME-type inspection ensuring only valid application/pdf files are accepted.
   * Path traversal guards preventing absolute and relative path escapes.
4. **Isolated Secrets:** No secret keys or database credentials committed to version control. Configuration dynamically loads from `.env`.

---

## 6. Phase 2 Implemented Services & Capabilities

### 6.1 `SubjectService` (`backend/services/subject_service.py`)
- Provides curriculum-aware subject management for School (Classes 9–12) and College (UG/PG/Diploma).
- Auto-seeds curriculum subjects upon student account creation (e.g. Class 10 Math/Science or B.Tech Operating Systems, DBMS, Algorithms).
- Strict multi-tenant verification ensuring students can only view or manage their own subjects.

### 6.2 `DocumentService` (`backend/services/document_service.py`)
- File integrity checking: rejects empty files, non-PDF extensions, and files lacking `%PDF` magic bytes.
- Size limit enforcement: enforces maximum 25MB limit.
- Multi-page extraction via `pdfplumber` with exact page number tracking.
- Scanned PDF detection: flags documents with < 50 total extracted characters as `ocr_needed=1` and `processed_status='failed'` without pretending text was extracted.
- Sliding window text chunking: slices text into 300–500 words with 50-word overlap per page.
- Cascade deletion: safely deletes physical file, database record, and all associated document chunks upon removal.

### 6.3 `LocalRAGAdapter` (`backend/adapters/ai/local_rag_adapter.py`)
- Dual-mode semantic search: supports offline TF-IDF vectorization with cosine similarity and local `sentence-transformers` (`all-MiniLM-L6-v2`) when cached.
- Grounded synthesis: generates responses strictly citing uploaded documents with exact page numbers.
- Handles missing information gracefully: if context similarity is insufficient, answers honestly that the uploaded material does not contain enough information.
- Multilingual content support: English, Simple English, Hindi, and Hinglish without altering the fixed English website UI.

### 6.4 `TutorService` (`backend/services/tutor_service.py`)
- Session management: persists conversational sessions in `chat_conversations` and messages in `chat_messages`.
- Multi-turn conversational memory: loads recent history for context continuity.
- Source citation serialization: stores document title, page number, and similarity score as structured JSON.
- Multi-tenant chat isolation: prevents students from reading, posting to, or clearing other students' sessions.
