# ExamPilot: System Requirements Specification (SRS)

> **Tagline:** *"Don't just study harder. Study smarter with ExamPilot."*  
> **Document Version:** 1.2.0 (Dual School & College Student Profiles + Fixed English UI with Multilingual AI Content)  
> **Status:** Active Architecture Blueprint  
> **Target Audience:** School Students (Classes 9–12) and College/University Students

---

## 1. Executive Summary & Product Vision

**ExamPilot** is an advanced, AI-powered personalized exam preparation platform engineered for both **School Students (Classes 9 to 12)** and **College/University Students** across any course or branch. Traditional study tools and generic conversational chatbots fail to deliver context-aware, syllabus-aligned academic preparation. They lack awareness of board or institution-specific syllabi, grading rubrics, and previous year question (PYQ) trends.

ExamPilot bridges this gap by transforming static course materials (board/university syllabi, lecture notes, textbooks, and PYQs) into an active, intelligent learning ecosystem. The platform ingests student-supplied documents, maps them into structured knowledge trees, scores topic importance based on empirical exam history, detects weak areas through diagnostic assessment, and generates personalized study schedules and multilingual revision materials.

---

## 2. Core Functional Modules (16 Pillars)

### Module 1: Student Authentication and Profile Management (School & College Support)
* **Purpose:** Multi-tenant student access with specialized profile fields tailored to both school and college curriculum frameworks.
* **School Student Profiles:**
  * **Education Level:** `School`
  * **Class / Grade:** Class 9, 10, 11, or 12
  * **Board:** CBSE, ICSE / ISC, State Board, Other
  * **Stream (Classes 11 & 12 only):** Science (PCM/PCB), Commerce, Arts/Humanities, Other *(strictly hidden for Classes 9 & 10)*
  * **School Name:** Freeform text
* **College / University Student Profiles:**
  * **Education Level:** `College / University`
  * **Degree / Course:** B.Tech, BCA, BBA, B.Sc, B.Com, BA, Diploma, Other
  * **Branch / Specialization:** e.g., Computer Science, Mechanical, Finance, Literature
  * **Year / Semester:** Semesters 1 to 8
  * **College / University Name:** Freeform text
* **Security & Session Management:**
  * Secure registration and login using email/password with PBKDF2 password hashing.
  * Session management with secure cookie storage (`HttpOnly`, `SameSite=Lax`), CSRF protection, and tenant data isolation.

### Module 2: Subject and Syllabus Management (Universal Curriculum Modeling)
* **Purpose:** Hierarchical organization of school or college academic curricula.
* **Capabilities:**
  * Multi-subject enrollment with custom color coding and course codes (e.g., `Class 10 - Mathematics`, `Class 12 - Physics`, `CS301 - Data Structures`).
  * Syllabus decomposition into a 4-level knowledge hierarchy:
    $$\text{Subject} \longrightarrow \text{Units} \longrightarrow \text{Chapters} \longrightarrow \text{Topics/Subtopics}$$
  * Weightage allocation per unit (e.g., Unit 1 = 20%, Unit 2 = 25%).
  * Learning objectives and expected outcomes tagging per topic.

### Module 3: PDF Upload and Document Processing
* **Purpose:** Ingestion of NCERT textbooks, university lecture notes, PPT slides, and teacher handouts.
* **Capabilities:**
  * Multi-format PDF ingestion using `pdfplumber` and `pypdf`.
  * Text extraction with layout preservation, header/footer stripping, and page-number metadata tagging.
  * Intelligent text chunking with configurable window size (500–1000 characters) and sliding overlap (100–150 characters) to preserve contextual boundaries.
  * Sandboxed local filesystem storage with path traversal protection.

### Module 4: Intelligent Topic Mapping
* **Purpose:** Connecting uploaded documents to official syllabus topics.
* **Capabilities:**
  * Semantic alignment between extracted document chunks and syllabus topics using vector similarity and TF-IDF keyword matching.
  * Automatic coverage scoring: Computes how thoroughly the uploaded notes cover the designated syllabus topics ($0\%\text{ to }100\%$).
  * Orphan chunk detection: Identifies content that does not align with the syllabus (out-of-syllabus filtering).

### Module 5: PYQ (Previous Year Questions) Analysis and Topic Importance Scoring
* **Purpose:** Data-driven prioritization of exam topics based on historical question paper trends.
* **Capabilities:**
  * Parsing of uploaded PYQ documents with question boundary detection and marks extraction.
  * Question-to-topic classification: Maps historical questions to syllabus topics.
  * **Empirical Importance Scoring Algorithm:**
    $$\text{Importance Score} = w_f \cdot \left(\frac{F_{\text{topic}}}{F_{\text{max}}}\right) + w_m \cdot \left(\frac{M_{\text{topic}}}{M_{\text{max}}}\right) + w_r \cdot R_{\text{recency}}$$
  * Priority classification: **High Yield (Must-Study)**, **Medium Yield (Standard)**, and **Low Yield (Supplementary)**.

### Module 6: RAG-Based AI Tutor
* **Purpose:** Contextually grounded, hallucination-free interactive academic assistant.
* **Capabilities:**
  * Grounded strictly in the student's uploaded notes, NCERT textbooks, or syllabus.
  * Source attribution: Every response provides exact citations (Document Name, Page Number, and Section).
  * Generates answers in the student's chosen AI content language while leaving the website interface in English.

### Module 7: Personalised Notes Generator
* **Purpose:** Automated synthesis of concise, exam-targeted study notes tailored to student preferences.
* **Capabilities:**
  * Synthesizes notes based on user's active **Notes Style** preference:
    * **Short Notes:** Bullet-point core concepts for quick recap.
    * **Detailed Notes:** In-depth explanations, proofs, and comprehensive derivations.
    * **Exam-Oriented Notes:** High-yield expected questions, marking schemes, and standard textbook answers.
    * **Concept-Oriented Notes:** First-principles intuitions, real-world analogies, and architectural deep dives.
  * Export options: Viewable inline, printable, and downloadable as Markdown/PDF.

### Module 8: Multilingual Learning Content vs. Fixed English Website Interface
* **Crucial Architectural Rule:**
  * **Website Interface Language:** 100% **Fixed in English**. The navigation menu, buttons, dashboard labels, form controls, flash alerts, and error messages remain in English at all times regardless of what content language is selected.
  * **AI-Generated Learning Content Language:** Fully multilingual:
    * **English**
    * **Simple English** (simplified vocabulary and sentence structures)
    * **Hindi** (हिंदी)
    * **Hinglish** (natural Indian college/school vernacular blending technical English terminology with conversational Hindi)
  * Supports saving a default preference in profile and overriding it per notes generation request.

### Module 9: Visual Learning
* **Purpose:** Accelerated conceptual retention through visual structures.
* **Capabilities:**
  * Automated generation of interactive diagrams based on student's **Explanation Format** (`text`, `diagrams`, `both`):
    * Flowcharts for algorithms, chemical pathways, and lifecycle processes.
    * Mind maps for hierarchical subject overviews.
    * Entity-relationship / concept relationship graphs.
  * Powered by client-side Mermaid.js and clean vector SVGs.

### Module 10: Topic-wise Educational Video Recommendations
* **Purpose:** Providing curated, high-clarity video explanations for challenging concepts.
* **Capabilities:**
  * **Shared Curated Catalog:** Academic video resources curated per syllabus topic with language and target difficulty metadata.
  * **Personalized Dynamic Filtering:** Recommends videos matching the student's `content_language` and `learning_level` (`beginner`, `intermediate`, `advanced`).
  * **User-Specific Progress Tracking:** Private student watch history, bookmarks, and ratings via `user_video_progress`.

### Module 11: Quiz and Self-Assessment
* **Purpose:** Formative self-testing and rapid self-rating to reinforce memory consolidation.
* **Capabilities:**
  * Multi-format assessment engine:
    * **Multiple Choice Questions (MCQs)** with plausible distractors.
    * **True / False** assertions.
    * **Short Answer** conceptual checks.
    * **Descriptive Questions** with model answer rubrics.
    * **PYQ Self-Assessment:** Allows immediate confidence ratings (*"I know it"*, *"Partially know it"*, *"Don't know it"*).
  * Anti-cheat guarantee: Correct answers, model answers, and evaluation rubrics are never sent to the client before test submission.

### Module 12: Topic-wise Mastery Tracking
* **Purpose:** Quantitative, dynamic measurement of student competence across all curriculum units.
* **Capabilities:**
  * **Exponential Moving Average Recalibration:**
    $$\text{new\_mastery} = 0.7 \times \text{old\_mastery} + 0.3 \times \text{result}$$
  * **4-Tier Bloom's Classification:** Novice, Developing, Proficient, Mastered.

### Module 13: Weak Topic Detection
* **Purpose:** Automated identification of academic vulnerabilities before exams.
* **Capabilities:**
  * **Dynamic Weak-Topic Priority Calculation:**
    $$\text{Priority} = \text{Importance Score} \times \left(1.0 - \frac{\text{Mastery Score}}{100.0}\right)$$
  * Topics with low mastery and high exam importance are prioritized at the top of the student's dashboard and revision planner.

### Module 14: Personalised Study Planner
* **Purpose:** Adaptive schedule generation tailored to individual deadlines, pace, and weak areas.
* **Capabilities:**
  * Exam countdown timeline allocating daily topic slots, prioritizing high-yield weak topics.
  * Spaced repetition intervals ($1\text{ day}, 3\text{ days}, 7\text{ days}, 14\text{ days}$) embedded into daily study slots.
  * Dynamic catch-up rescheduling for missed study days.

### Module 15: Student Dashboard and Analytics
* **Purpose:** Centralized command center visualizing progress, trends, and action items.
* **Capabilities:**
  * High-level KPI widgets: Overall Syllabus Completion %, Current Preparedness Score, Daily Study Streak, and Days Until Exam.
  * Visual analytics via Chart.js:
    * Subject Mastery Radar chart.
    * Daily Study Hours logged vs target bar chart.
  * Displays academic summary dynamically (e.g. `Class 11 (Science) • CBSE Board` or `B.Tech (Computer Science) • Semester 4`).

### Module 16: Learning Preferences and Personalisation
* **Purpose:** Customizing interface and pedagogical parameters (editable anytime).
* **Capabilities:**
  * **Learning Level:** Beginner, Intermediate, Advanced.
  * **Notes Style:** Short, Detailed, Exam-oriented, Concept-oriented.
  * **Explanation Format:** Text, Diagrams/Images, Both.
  * **AI Content Language:** English, Simple English, Hindi, Hinglish.
  * **Visual Theme:** Light mode, Dark mode, System default.
  * **Study Budget:** Configurable daily target study hours.

---

## 3. Non-Functional Requirements (NFRs)

| Dimension | Specification | Verification Method |
| :--- | :--- | :--- |
| **Response Latency** | Web dashboard page render $< 150\text{ ms}$; Local RAG retrieval $< 1.5\text{ s}$ | Automated performance profiling |
| **Interface Language** | 100% fixed in English; Content generation multilingual | Automated view regression tests |
| **Modularity** | Decoupling of Database, Storage, and AI via abstract adapter interfaces | Unit test mocks and pluggable adapter tests |
| **Offline Independence** | Zero mandatory external paid API dependencies during local execution | Air-gapped test suite execution |
| **Security & Privacy** | Multi-tenant user isolation, OWASP Top 10 compliance, CSRF protection, secure cookies | Static security analysis & penetration test cases |
| **Data Integrity** | Foreign key constraints enforced, database transactions on all state-altering operations | Relational integrity tests |
