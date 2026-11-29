# ExamPilot: Phased Development Roadmap

> **Project:** ExamPilot – Advanced AI-Powered Personalized Exam Preparation Platform  
> **Development Methodology:** Phased Modular Engineering with Zero-Regression Gates  
> **Current Phase:** Phase 6 (Completed and Stabilized; Phase 7: Pending – Not Started, Awaiting User Authorization)  

---

## Roadmap Overview

```
+-----------------------------------------------------------------------------------+
| Phase 1: Foundation, App Factory, Database Adapter, Auth & Dashboard Shell (DONE) |
+-----------------------------------------+-----------------------------------------+
                                          |
                                          v
+-----------------------------------------------------------------------------------+
| Phase 2: Subject & Syllabus Manager + Document Ingestion Engine (pdfplumber) (DONE)|
+-----------------------------------------+-----------------------------------------+
                                          |
                                          v
+-----------------------------------------------------------------------------------+
| Phase 3: Intelligent Topic Mapping + PYQ Recurrence & Importance Scoring (DONE)   |
+-----------------------------------------+-----------------------------------------+
                                          |
                                          v
+-----------------------------------------------------------------------------------+
| Phase 4: Grounded Local RAG AI Tutor + Multilingual Notes & Visual Diagrams (DONE)|
+-----------------------------------------+-----------------------------------------+
                                          |
                                          v
+-----------------------------------------------------------------------------------+
| Phase 5: Interactive Quiz Engine, Bloom's Mastery Tracking & Weak Topics (DONE)   |
+-----------------------------------------+-----------------------------------------+
                                          |
                                          v
+-----------------------------------------------------------------------------------+
| Phase 6: Adaptive Study Planner (Spaced Repetition) + Video Learning (DONE/STABILIZED)|
+-----------------------------------------+-----------------------------------------+
                                          |
                                          v
+-----------------------------------------------------------------------------------+
| Phase 7: IBM Cloud Adapters (Pending – Not Started, Awaiting User Authorization)  |
+-----------------------------------------------------------------------------------+
```

---

## Detailed Phase Breakdown

### Phase 1: Project Foundation & Core Architecture
* **Status:** Completed
* **Focus:** Laying the solid, enterprise-grade foundation for the entire platform without external cloud dependencies.
* **Key Deliverables:**
  1. **Clean Directory Layout:** Complete modular folder hierarchy created.
  2. **Configuration & Environment Layer:** `.env.example`, `.gitignore`, and hierarchical config classes (`default.py`, `development.py`, `production.py`).
  3. **Pluggable Adapter Interfaces:**
     * `BaseDatabaseAdapter` interface + concrete `SQLiteDatabaseAdapter` (with WAL mode & foreign keys enabled).
     * `BaseStorageAdapter` interface + concrete `LocalStorageAdapter` (with path sanitization).
     * `BaseAIAdapter` interface + placeholder `LocalRAGAdapter`.
  4. **Database Schema Bootstrap:** Automatic initialization of all core tables on startup.
  5. **Authentication Subsystem:** Registration, login, logout, password hashing, and user profile management via Flask-Login and Werkzeug.
  6. **Responsive SaaS Interface Shell:**
     * Clean, modern dashboard shell with light & dark theme toggles.
     * Full sidebar navigation covering all 12 platform sections:
       * *Dashboard, My Subjects, Study Materials, PYQ Analysis, AI Tutor, My Notes, Video Learning, Practice & Quiz, Weak Topics, Study Planner, Progress & Analytics, Settings*.
     * Active state management and responsive mobile drawer.
  7. **Automated Test Suite:** Pytest tests verifying app factory, database adapter, and authentication workflows.

---

### Phase 2: Subject & Syllabus Manager + Document Ingestion Engine
* **Status:** Completed
* **Focus:** Curriculum structuring and high-fidelity PDF ingestion.
* **Key Deliverables:**
  1. Subject CRUD interfaces with customizable color coding and course codes.
  2. 4-level syllabus tree creator (Subject $\to$ Units $\to$ Chapters $\to$ Topics).
  3. PDF upload handler with MIME validation and disk storage.
  4. `pdfplumber` text extractor with page layout metadata preservation.
  5. Sliding window text chunking algorithm ($800\text{ chars}$ with $150\text{ char}$ overlap).
  6. Document processing status tracking and chunk storage.

---

### Phase 3: Intelligent Topic Mapping + PYQ Importance Scoring Engine
* **Status:** Completed
* **Focus:** Connecting study materials to syllabus and computing empirical exam weightage.
* **Key Deliverables:**
  1. Syllabus Structure Extractor (`SyllabusService`) supporting College (Units I-V) and School (Class 9-12 chapters).
  2. PYQ PDF parser (`PYQService`) extracting questions, question numbers, marks, exam year/term, sections, and page references.
  3. Semantic alignment between questions and syllabus topics via `LocalRAGAdapter` cosine similarity with High, Medium, Low, and Unmapped confidence grading.
  4. Manual question remapping panel for student review and corrections with instant importance recalculation.
  5. Empirical Topic Importance Scoring algorithm implementing:
     $$\text{Importance Score} = 0.60 \times \text{Frequency Score} + 0.40 \times \text{Marks Score}$$
     Priority classification: Very Important ($\ge 75$), Important ($50-74$), Moderate ($25-49$), Low Priority ($< 25$).
  6. PYQ Analysis Dashboard (`/pyq`) with Chart.js visualizations (frequency, marks, unit distribution, year trends).
  7. Detailed Topic View (`/pyq/topics/<id>`) displaying mapped exam questions with source paper references.
  8. Syllabus Units Viewer (`/syllabus`) with hierarchy breakdown and topic metadata editing.
  9. Comprehensive automated test suite (77 tests total, 21 Phase 3 tests covering all validation categories).

---

### Phase 4: Grounded Local RAG AI Tutor + Multilingual Notes & Visual Diagrams
* **Status:** Completed
* **Focus:** Contextually grounded AI academic assistant and automated study synthesis.
* **Key Deliverables:**
  1. Local vector retriever utilizing TF-IDF and cosine ranking.
  2. Source attribution generator linking answers to exact document page citations.
  3. Multilingual generation engine (English, Simple English, Hindi, Hinglish) with strict language instruction adherence.
  4. Automated Notes Synthesizer (Executive Summaries, Formula Cheat Sheets, Mnemonics).
  5. Visual diagram generator producing Mermaid.js flowcharts and mind maps with structured conceptual card fallbacks.

---

### Phase 5: Interactive Quiz Engine, Mastery Tracking & Weak Topic Detection
* **Status:** Completed
* **Focus:** Diagnostic testing, Bloom's mastery tracking, and vulnerability detection.
* **Key Deliverables:**
  1. Diagnostic and practice quiz generator supporting MCQ, True/False, Short Answer, Descriptive, and Numerical questions.
  2. Interactive quiz taker interface with timer, immediate scoring, question-level point weighting, and answer review leakage protection.
  3. Bloom-inspired mastery tracking engine (Novice $\to$ Developing $\to$ Proficient $\to$ Mastered) with exponential moving average update.
  4. Multi-factor Weak Topic Detection algorithm combining quiz error rates, authentic PYQ importance, and study time without synthetic bias.
  5. "Urgent Intervention Needed" dashboard alerts and weak topic radar analytics.

---

### Phase 6: Adaptive Study Planner & Educational Video Recommendations
* **Status:** Completed and Stabilized
* **Focus:** Time optimization, spaced repetition, capacity enforcement, and supplementary learning.
* **Key Deliverables:**
  1. Exam countdown schedule generator allocating daily topic slots supporting both single-subject and all-enrolled-subjects comprehensive plans.
  2. Spaced repetition engine ($1\text{d}, 3\text{d}, 7\text{d}, 14\text{d}$ review intervals) and Exam Crunch mode.
  3. Strict daily capacity limit enforcement ($60\text{ min}$, $120\text{ min}$, etc.) with zero daily quota overflow.
  4. Dynamic catch-up rescheduling for missed study days respecting daily capacity caps and immutable completed task history.
  5. Safe atomic plan regeneration preserving completed study tasks with complete input pre-validation and transactional rollback protection.
  6. Topic-wise educational video recommender formulation.
  7. In-depth study analytics and progress visualization.
  8. Security hardening: open redirect validation (`is_safe_redirect_url`) and strict backend adapter validation.

---

### Phase 7: IBM Cloud Adapters & Production Hardening
* **Status:** Pending – Not Started, Awaiting User Authorization
* **Focus:** Cloud portability, enterprise scalability, and deployment readiness.
* **Key Deliverables:**
  1. Concrete `CloudantDatabaseAdapter` using the `ibmcloudant` SDK.
  2. Concrete `COSStorageAdapter` using IBM Cloud Object Storage.
  3. Concrete `WatsonxAIAdapter` connecting to IBM Granite/watsonx foundation models.
  4. Containerization via Dockerfile and IBM Code Engine deployment manifests.
  5. End-to-end integration and load testing.

---

## Phase-by-Phase Quality Gates

| Phase | Entry Condition | Exit Gate Criteria |
| :--- | :--- | :--- |
| **Phase 1** | Approved Architecture & Schema | App runs locally, DB creates tables, auth flows pass tests, dashboard renders in light/dark mode |
| **Phase 2** | Phase 1 Passed | PDF uploads extract clean text chunks, syllabus units persist correctly |
| **Phase 3** | Phase 2 Passed | PYQs parse accurately, topics receive mathematical importance scores |
| **Phase 4** | Phase 3 Passed | RAG answers cite exact page numbers, notes export in all 4 language modes |
| **Phase 5** | Phase 4 Passed | Quizzes calculate real mastery scores, weak topics appear on dashboard |
| **Phase 6** | Phase 5 Passed | Adaptive study timetable updates dynamically when tasks are marked complete |
| **Phase 7** | Phase 6 Passed | Seamless switching via `.env` to IBM Cloudant, COS, and watsonx.ai |
