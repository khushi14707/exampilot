# ExamPilot 🚀

> **"Don't just study harder. Study smarter with ExamPilot."**

ExamPilot is an advanced, AI-powered personalized exam preparation platform engineered specifically for college and university students. Unlike generic chatbots, ExamPilot grounds its intelligence directly in the student's actual syllabus, uploaded lecture notes, reference PDFs, and Previous Year Question Papers (PYQs).

---

## 🌟 Key Capabilities (16 Architectural Pillars)

1. **Student Authentication & Profile:** Secure authentication, academic profile, target exam dates, and study capacity goals.
2. **Subject & Syllabus Management:** Structured 4-tier knowledge hierarchy (Subject $\to$ Units $\to$ Chapters $\to$ Topics).
3. **PDF Ingestion & Document Processing:** Robust extraction via `pdfplumber` and windowed chunking with contextual overlap.
4. **Intelligent Topic Mapping:** Semantic alignment connecting study materials directly to syllabus topics with coverage scores.
5. **PYQ Analysis & Topic Importance Scoring:** Mathematical ranking of exam topics based on multi-year question frequency and mark allocation.
6. **RAG-Based AI Tutor:** Contextually grounded, hallucination-resistant academic assistant with verified page citations.
7. **Personalised Notes Generator:** Automated synthesis of summaries, formula sheets, mnemonics, and revision cards.
8. **Multilingual Learning:** Native explanations in **English**, **Simple English**, **Hindi**, and **Hinglish**.
9. **Visual Learning:** Dynamic interactive flowcharts, mind maps, and concept diagrams powered by Mermaid.js.
10. **Educational Video Recommendations:** Curated topic-wise academic lecture and video recommendations.
11. **Quiz & Self-Assessment:** Diagnostic and practice quizzes with immediate feedback and distractor explanations.
12. **Topic-wise Mastery Tracking:** 4-tier Bloom's mastery tracking (Novice, Developing, Proficient, Mastered) with retention decay.
13. **Weak Topic Detection:** Automatic algorithmic flagging of high-yield exam vulnerabilities requiring urgent intervention.
14. **Personalised Study Planner:** Adaptive exam countdown schedule with built-in spaced repetition ($1\text{d}, 3\text{d}, 7\text{d}, 14\text{d}$).
15. **Student Dashboard & Analytics:** SaaS-grade dashboard with mastery radars, daily study streaks, and study velocity metrics.
16. **Learning Preferences & Personalisation:** Theme preferences (Light/Dark), pedagogical modes, and daily study budgets.

---

## 🏗️ Architecture & Technology Stack

ExamPilot implements a **Hexagonal (Ports & Adapters)** architecture, ensuring that core learning logic is completely decoupled from cloud and storage providers:

* **Frontend:** HTML5, Modern Responsive CSS3, Vanilla ES6+ JavaScript, Bootstrap 5 utilities, Chart.js, Mermaid.js.
* **Backend:** Python 3.10+, Flask, Flask-Login, Werkzeug, RESTful API architecture.
* **Database Layer:** Pluggable adapter (`BaseDatabaseAdapter`):
  * **Local:** SQLite with WAL mode and foreign key constraints.
  * **Cloud (Future):** IBM Cloudant NoSQL document store.
* **File Storage Layer:** Pluggable adapter (`BaseStorageAdapter`):
  * **Local:** Local filesystem with path traversal protection.
  * **Cloud (Future):** IBM Cloud Object Storage (COS).
* **AI & RAG Layer:** Pluggable adapter (`BaseAIAdapter`):
  * **Local:** Sentence Transformers, TF-IDF / Cosine Vector Index, Grounded Extractive Synthesizer (100% free & local).
  * **Cloud (Future):** IBM watsonx.ai foundation models (Granite / Llama-3).

---

## 📁 Directory Structure

```
exampilot/
├── backend/                  # Modular backend architecture
│   ├── adapters/             # Decoupled adapters for Database (SQLite), Storage (Local), and AI (Local RAG)
│   ├── models/               # Domain models and entity definitions
│   ├── routes/               # Modular Flask Blueprints (auth, main, etc.)
│   ├── services/             # Domain services (auth, document, subject, syllabus, pyq, notes, quiz, mastery, video, planner)
│   └── utils/                # Security, validation, rate limiting & formatting helpers
├── frontend/                 # Client assets
│   ├── static/               # CSS styling (themes, layout, responsive charts) & client JS scripts
│   └── templates/            # Jinja2 templates (dashboard, auth, tutor, materials, etc.)
├── uploads/                  # Managed document storage (materials, pyqs, syllabus)
├── vector_store/             # Local serialized vector embeddings
├── tests/                    # Pytest test suite
├── config/                   # Configuration classes (default, development, production, testing)
├── app.py                    # Application entry point
├── requirements.txt          # Python dependencies
├── ARCHITECTURE.md           # Modular Architecture Blueprint
├── DATABASE_SCHEMA.md        # Relational & NoSQL Schema Design
├── DEVELOPMENT_ROADMAP.md    # 7-Phase Implementation Schedule
└── README.md                 # Project Overview & Setup Guide
```

---

## 🚀 Quickstart & Local Setup

### 1. Prerequisites
* Python 3.10 or higher
* `pip` package manager

### 2. Installation
```bash
# Clone or navigate to the repository
cd d:/exampilot

# Create and activate a virtual environment (optional but recommended)
python -m venv venv
# On Windows:
venv\Scripts\activate
# On Linux/macOS:
source venv/bin/activate

# Install dependencies
pip install -r requirements.txt
```

### 3. Environment Configuration
Copy the provided environment template:
```bash
cp .env.example .env
```
Default local settings in `.env`:
```ini
FLASK_ENV=development
SECRET_KEY=exampilot-dev-secret-key-change-in-production
DATABASE_BACKEND=sqlite
DATABASE_PATH=exampilot.db
STORAGE_BACKEND=local
UPLOAD_FOLDER=uploads
AI_BACKEND=local
```

### 4. Running the Application
```bash
python app.py
```
Open your browser and navigate to:
```
http://127.0.0.1:5000
```

### 5. Running Automated Tests
```bash
# Run entire test suite (170 tests across Phase 1 through Phase 6)
python -m pytest -q

# Run with unittest runner
python -m unittest discover tests -v

# Run Phase 3 PYQ & Syllabus test suite specifically (21 tests)
python -m unittest tests/test_phase3_pyq_syllabus.py -v
```

---

## 🧭 Current Status & Roadmap

* [x] **Phase 1: Project Foundation & Architecture Blueprint** (Completed)
  * Hexagonal modular architecture, pluggable SQLite/Local adapters
  * Student authentication for School (Classes 9–12) and College (UG/PG/Diploma)
  * Dual-card human-centric registration UI
  * Multi-tenant data isolation and CSRF protection
  * Fixed English website UI with multilingual content preferences (English, Simple English, Hindi, Hinglish)
* [x] **Phase 2: PDF Upload, Smart Document Processing & RAG AI Tutor** (Completed)
  * Full Study Materials library (`/materials`) with document type classification (Syllabus, Notes, PYQ, Reference, Other)
  * Multi-page text extraction with `pdfplumber` and page-number retention
  * 300–500 word chunking with 50-word sliding window overlap
  * Scanned image/PDF detection flagging `ocr_needed` without hallucinating extracted text
  * Dual-mode semantic search: TF-IDF + Cosine similarity vector search with `sentence-transformers` compatibility
  * Grounded multi-turn RAG AI Tutor (`/tutor`) citing exact document titles, page numbers, and similarity scores
  * Document viewer / download links with multi-tenant file security and cascade deletion
* [x] **Phase 3: Topic Mapping, PYQ Intelligence & Important Topic Analysis** (Completed)
  * Syllabus Structure Extractor (`SyllabusService`): hierarchical parsing of Units, Chapters, Topics, and Subtopics for College and School
  * Syllabus Units Viewer & Editor (`/syllabus`): tree view, weightage percentages, estimated study hours, and topic editor
  * PYQ Question Extractor (`PYQService`): question boundaries, numbers, marks, exam year/term, sections, and page references
  * Semantic Topic Mapping: cosine similarity alignment linking questions to topics with High, Medium, Low, and Unmapped confidence grading
  * Manual Mapping & Review Panel: student verification, topic reassignments, and marks overrides
  * Empirical Topic Importance Scoring: $\text{Importance} = 0.60 \times \text{Frequency} + 0.40 \times \text{Marks}$ with Very Important, Important, Moderate, and Low Priority classifications
  * PYQ Analysis Dashboard (`/pyq`): genuine KPIs, Chart.js visualizations (frequency, marks, unit distribution, year trends), and ranked high-yield topics table
  * Topic Details View (`/pyq/topics/<id>`): syllabus context, empirical scores, and mapped questions with source PDF references
  * 21 dedicated Phase 3 automated tests (77 tests overall passing with 100% success rate)
* [x] **Phase 4: Advanced Notes Generator, Visual Diagrams & Video Recommendations** (Completed)
  * Grounded Multilingual Notes Generator (English, Simple English, Hindi, natural Hinglish)
  * Notes styles: Summary, Detailed, Formula Sheets, Mnemonics
  * Interactive Visual Learning with Mermaid diagrams (flowcharts, mind maps, entity relationships) and graceful structured conceptual card fallbacks
  * Curated educational video recommendations mapped directly to syllabus topics
* [x] **Phase 5: Practice & Quiz Engine, Mastery Tracking & Weak Topic Detection** (Completed)
  * Diagnostic and practice quizzes supporting Multiple Choice, True/False, Short Answer, Descriptive, and Numerical questions
  * Immediate scoring, question-level point weights, distractor explanations, and answer leakage protection
  * 4-tier Bloom's mastery tracking (Novice, Developing, Proficient, Mastered) with retention decay
  * Multi-factor Weak Topic Detection combining quiz error rates, authentic PYQ importance, and study effort
* [x] **Phase 6: Personalised Study Planner & Stabilization** (Completed and Stabilized)
  * Adaptive timetable generation supporting both single-subject and multidisciplinary all-enrolled-subjects plans
  * Spaced Repetition ($1\text{d}, 3\text{d}, 7\text{d}, 14\text{d}$) and Exam Crunch scheduling modes
  * Strict daily study capacity enforcement ($60\text{ min}$, $120\text{ min}$, etc.) with zero daily quota overflow
  * Missed task catch-up rebalancing respecting daily capacity limits and uncompleted task isolation
  * Safe atomic plan regeneration preserving completed study tasks with complete input pre-validation and transactional rollback protection
  * Security hardening: open redirect validation (`is_safe_redirect_url`) and strict backend adapter validation
* [ ] **Phase 7: IBM Cloud Adapters & Production Deployment Hardening** (Pending – Not Started, Awaiting User Authorization)

---

## 🔒 SECURITY_NOTES

* **Secrets & Production Credentials**: Never commit `.env` or sensitive API tokens to git. When `FLASK_ENV=production`, `SECRET_KEY` is strictly validated upon application initialization; using default or insecure secret keys triggers an immediate startup failure (`ValueError`).
* **Database & File Storage Isolation**: The SQLite database (`exampilot.db`) and uploaded student materials (`uploads/`) contain private academic progress and copyrighted syllabus/PYQ files. These directories are explicitly excluded in `.gitignore` and must never be committed or served via public endpoints.
* **Authentication Hardening**:
  * User logouts are strictly restricted to `POST` requests with CSRF tokens.
  * In-memory brute-force protection locks out accounts after 5 consecutive failed login attempts for 5 minutes (returning `HTTP 429 Too Many Requests`).
  * Session cookies support persistent "Remember Me" expiration with secure defaults.
* **Content Sanitization**: Notes and markdown rendered client-side are sanitized via DOMPurify, with strict `textContent` escaping fallbacks to prevent XSS injection.

---

## 📄 License
This project is licensed under the MIT License.
