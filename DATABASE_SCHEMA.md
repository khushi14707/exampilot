# ExamPilot: Database Schema Specification

> **Document Version:** 6.0.0 (Phases 1–6: Completed and Stabilized; Phase 7: Pending – Not Started, Awaiting User Authorization)  
> **Status:** Active Architecture Blueprint  
> **Primary Relational Engine:** SQLite (Local)  
> **Secondary NoSQL Target:** IBM Cloudant (Document Store — Future Target for Phase 7: Pending – Not Started, Awaiting User Authorization)  

---

## 1. Entity-Relationship Overview

```
                      +-------------------+
                      |       users       |
                      +---------+---------+
                                | 1
                                |
                                | N
                      +---------v---------+
                      |     subjects      |
                      +----+---------+----+
                           | 1       | 1
            +--------------+         +--------------+
            | N                                     | N
+-----------v-----------+               +-----------v-----------+
|    syllabus_units     |               |    study_materials    |
+-----------+-----------+               +-----------+-----------+
            | 1                                     | 1
            | N                                     | N
+-----------v-----------+               +-----------v-----------+
|    syllabus_topics    |<--------------+    document_chunks    |
+-----+-----+-----+-----+               +-----------------------+
      | 1   | 1   | 1
      |     |     |
      | N   |     | N
      |     |     +-------------------------------------+
      |     v 1                                         |
      |  +--+---------------+                           |
      |  | topic_importance |                           |
      |  +------------------+                           |
      |                                                 |
      +--------------------+                            |
      | N                  | N                          | N
+-----v-------+      +-----v--------+             +-----v-------+
| user_notes  |      |   quizzes    |             | study_tasks |
+-------------+      +-----+--------+             +-----^-------+
                           | 1                          | N
                           | N                          |
                     +-----v---------+            +-----+-------+
                     |quiz_questions |            | study_plans |
                     +---------------+            +-------------+
```

---

## 2. Table Definitions (SQLite DDL)

### 2.1 Table: `users`
Stores student accounts, supporting both School (Classes 9–12) and College/University students, academic metadata, and personalized learning preferences.
```sql
CREATE TABLE IF NOT EXISTS users (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    email TEXT UNIQUE NOT NULL,
    password_hash TEXT NOT NULL,
    full_name TEXT NOT NULL,
    -- Education Level & Academic Context (School vs College)
    education_level TEXT DEFAULT 'college' CHECK(education_level IN ('school', 'college')),
    -- School-specific fields
    school_class TEXT DEFAULT '' CHECK(school_class IN ('', '9', '10', '11', '12')),
    board TEXT DEFAULT '' CHECK(board IN ('', 'CBSE', 'ICSE', 'State Board', 'Other')),
    stream TEXT DEFAULT '' CHECK(stream IN ('', 'Science', 'Commerce', 'Arts/Humanities', 'Other')),
    -- College-specific fields
    degree_course TEXT DEFAULT '' CHECK(degree_course IN ('', 'B.Tech', 'BCA', 'BBA', 'BA', 'B.Sc', 'B.Com', 'Diploma', 'Other')),
    college TEXT DEFAULT '',
    branch TEXT DEFAULT '',
    semester INTEGER DEFAULT 1,
    target_exam_date DATE,
    -- Personalized Learning Preferences
    learning_level TEXT DEFAULT 'intermediate' CHECK(learning_level IN ('beginner', 'intermediate', 'advanced')),
    notes_style TEXT DEFAULT 'exam_oriented' CHECK(notes_style IN ('short', 'detailed', 'exam_oriented', 'concept_oriented')),
    explanation_format TEXT DEFAULT 'both' CHECK(explanation_format IN ('text', 'diagrams', 'both')),
    -- AI Content Generation Language (Website UI is fixed in English)
    content_language TEXT DEFAULT 'en' CHECK(content_language IN ('en', 'simple_en', 'hi', 'hinglish')),
    preferred_language TEXT DEFAULT 'en' CHECK(preferred_language IN ('en', 'simple_en', 'hi', 'hinglish')),
    study_hours_per_day REAL DEFAULT 3.0,
    theme TEXT DEFAULT 'light' CHECK(theme IN ('light', 'dark', 'system')),
    is_active INTEGER DEFAULT 1 CHECK(is_active IN (0, 1)),
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);
CREATE INDEX IF NOT EXISTS idx_users_email ON users(email);
```

### 2.2 Table: `subjects`
Stores academic courses created by or assigned to students (supports school subjects like Class 10 Math/Science or college courses like Data Structures).
```sql
CREATE TABLE IF NOT EXISTS subjects (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id INTEGER NOT NULL,
    name TEXT NOT NULL,
    code TEXT DEFAULT '',
    description TEXT DEFAULT '',
    target_score INTEGER DEFAULT 85,
    color_code TEXT DEFAULT '#4F46E5',
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE
);
CREATE INDEX IF NOT EXISTS idx_subjects_user_id ON subjects(user_id);
```

### 2.3 Table: `syllabus_units`
Stores the top-level units or chapters belonging to a subject curriculum.
```sql
CREATE TABLE IF NOT EXISTS syllabus_units (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    subject_id INTEGER NOT NULL,
    unit_number INTEGER NOT NULL,
    title TEXT NOT NULL,
    weightage_percent REAL DEFAULT 0.0,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (subject_id) REFERENCES subjects(id) ON DELETE CASCADE
);
CREATE INDEX IF NOT EXISTS idx_syllabus_units_subject_id ON syllabus_units(subject_id);
```

### 2.4 Table: `syllabus_topics`
Individual topics and subtopics classified under a specific syllabus unit.
```sql
CREATE TABLE IF NOT EXISTS syllabus_topics (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    unit_id INTEGER NOT NULL,
    title TEXT NOT NULL,
    description TEXT DEFAULT '',
    estimated_hours REAL DEFAULT 2.0,
    difficulty_level TEXT DEFAULT 'medium' CHECK(difficulty_level IN ('easy', 'medium', 'hard')),
    importance_score REAL DEFAULT 0.0,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (unit_id) REFERENCES syllabus_units(id) ON DELETE CASCADE
);
CREATE INDEX IF NOT EXISTS idx_syllabus_topics_unit_id ON syllabus_topics(unit_id);
```

### 2.5 Table: `study_materials`
Metadata for uploaded textbooks, syllabus guides, class notes, PYQs, and reference PDFs. Supports both school and college curriculums.
```sql
CREATE TABLE IF NOT EXISTS study_materials (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id INTEGER NOT NULL,
    subject_id INTEGER NOT NULL,
    title TEXT NOT NULL DEFAULT '',
    document_type TEXT DEFAULT 'notes' CHECK(document_type IN ('syllabus', 'notes', 'pyq', 'reference', 'other')),
    academic_year TEXT DEFAULT '',
    filename TEXT NOT NULL,
    original_name TEXT NOT NULL,
    file_type TEXT DEFAULT 'pdf',
    file_size INTEGER DEFAULT 0,
    storage_path TEXT NOT NULL,
    processed_status TEXT DEFAULT 'pending' CHECK(processed_status IN ('pending', 'processing', 'completed', 'failed')),
    ocr_needed INTEGER DEFAULT 0 CHECK(ocr_needed IN (0, 1)),
    error_message TEXT DEFAULT '',
    page_count INTEGER DEFAULT 0,
    chunk_count INTEGER DEFAULT 0,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE,
    FOREIGN KEY (subject_id) REFERENCES subjects(id) ON DELETE CASCADE
);
CREATE INDEX IF NOT EXISTS idx_materials_user_subject ON study_materials(user_id, subject_id);
```

### 2.6 Table: `document_chunks`
Granular text segments (300–500 words with sliding window overlap) extracted from study materials, with direct page numbering and multi-tenant isolation.
```sql
CREATE TABLE IF NOT EXISTS document_chunks (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    material_id INTEGER NOT NULL,
    user_id INTEGER NOT NULL,
    subject_id INTEGER NOT NULL,
    topic_id INTEGER,
    page_number INTEGER NOT NULL,
    chunk_index INTEGER NOT NULL,
    content TEXT NOT NULL,
    embedding_id TEXT DEFAULT '',
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (material_id) REFERENCES study_materials(id) ON DELETE CASCADE,
    FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE,
    FOREIGN KEY (subject_id) REFERENCES subjects(id) ON DELETE CASCADE,
    FOREIGN KEY (topic_id) REFERENCES syllabus_topics(id) ON DELETE SET NULL
);
CREATE INDEX IF NOT EXISTS idx_chunks_material ON document_chunks(material_id);
CREATE INDEX IF NOT EXISTS idx_chunks_user_subject ON document_chunks(user_id, subject_id);
```
CREATE INDEX IF NOT EXISTS idx_chunks_material_id ON document_chunks(material_id);
CREATE INDEX IF NOT EXISTS idx_chunks_topic_id ON document_chunks(topic_id);
```

### 2.7 Table: `pyqs` (Previous Year Question Papers)
Metadata for uploaded board or university examination question papers linked with study materials.
```sql
CREATE TABLE IF NOT EXISTS pyqs (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id INTEGER NOT NULL,
    subject_id INTEGER NOT NULL,
    material_id INTEGER DEFAULT 0,
    title TEXT DEFAULT '',
    question_count INTEGER DEFAULT 0,
    year INTEGER NOT NULL,
    exam_term TEXT DEFAULT 'Final' CHECK(exam_term IN ('Midterm', 'Final', 'Supplementary', 'Unit Test')),
    filename TEXT NOT NULL,
    storage_path TEXT NOT NULL,
    processed_status TEXT DEFAULT 'pending' CHECK(processed_status IN ('pending', 'processing', 'completed', 'failed')),
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE,
    FOREIGN KEY (subject_id) REFERENCES subjects(id) ON DELETE CASCADE,
    FOREIGN KEY (material_id) REFERENCES study_materials(id) ON DELETE CASCADE
);
CREATE INDEX IF NOT EXISTS idx_pyqs_user_subject ON pyqs(user_id, subject_id);
CREATE INDEX IF NOT EXISTS idx_pyqs_material ON pyqs(material_id);
```

### 2.8 Table: `pyq_questions`
Individual parsed questions extracted from PYQ documents with question numbers, page tracking, marks, and semantic topic mappings.
```sql
CREATE TABLE IF NOT EXISTS pyq_questions (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    pyq_id INTEGER NOT NULL,
    material_id INTEGER DEFAULT 0,
    topic_id INTEGER,
    secondary_topic_id INTEGER,
    question_number TEXT DEFAULT '',
    academic_year TEXT DEFAULT '',
    section TEXT DEFAULT '',
    page_number INTEGER DEFAULT 1,
    question_text TEXT NOT NULL,
    marks INTEGER DEFAULT 5,
    question_type TEXT DEFAULT 'theory' CHECK(question_type IN ('theory', 'numerical', 'derivation', 'mcq')),
    confidence_score REAL DEFAULT 0.0,
    confidence_level TEXT DEFAULT 'unmapped' CHECK(confidence_level IN ('high', 'medium', 'low', 'unmapped')),
    is_manually_mapped INTEGER DEFAULT 0,
    frequency_count INTEGER DEFAULT 1,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (pyq_id) REFERENCES pyqs(id) ON DELETE CASCADE,
    FOREIGN KEY (topic_id) REFERENCES syllabus_topics(id) ON DELETE SET NULL,
    FOREIGN KEY (secondary_topic_id) REFERENCES syllabus_topics(id) ON DELETE SET NULL,
    FOREIGN KEY (material_id) REFERENCES study_materials(id) ON DELETE CASCADE
);
CREATE INDEX IF NOT EXISTS idx_pyq_questions_topic_id ON pyq_questions(topic_id);
CREATE INDEX IF NOT EXISTS idx_pyq_questions_material ON pyq_questions(material_id);
```

### 2.9 Table: `topic_importance`
Empirical priority rankings calculated from PYQ recurrence and weightage using an exact explainable formula:
$$\text{Importance Score} = 0.60 \times \text{Frequency Score} + 0.40 \times \text{Marks Score}$$
Categories: *Very Important* ($\ge 75$), *Important* ($50-74$), *Moderate* ($25-49$), *Low Priority* ($< 25$).
```sql
CREATE TABLE IF NOT EXISTS topic_importance (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    subject_id INTEGER NOT NULL,
    topic_id INTEGER UNIQUE NOT NULL,
    pyq_appearance_count INTEGER DEFAULT 0,
    total_marks_allotted INTEGER DEFAULT 0,
    years_appeared_count INTEGER DEFAULT 0,
    frequency_score REAL DEFAULT 0.0,
    marks_score REAL DEFAULT 0.0,
    importance_score REAL DEFAULT 0.0,
    years_list TEXT DEFAULT '',
    priority_level TEXT DEFAULT 'medium' CHECK(priority_level IN ('high', 'medium', 'low')),
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (subject_id) REFERENCES subjects(id) ON DELETE CASCADE,
    FOREIGN KEY (topic_id) REFERENCES syllabus_topics(id) ON DELETE CASCADE
);
CREATE INDEX IF NOT EXISTS idx_topic_importance_score ON topic_importance(importance_score DESC);
CREATE INDEX IF NOT EXISTS idx_topic_importance_subj ON topic_importance(subject_id);
```

### 2.10 Table: `user_notes`
Synthesized revision summaries, formula sheets, and custom notes in the student's chosen content language.
```sql
CREATE TABLE IF NOT EXISTS user_notes (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id INTEGER NOT NULL,
    subject_id INTEGER NOT NULL,
    topic_id INTEGER,
    title TEXT NOT NULL,
    content_markdown TEXT NOT NULL,
    format_type TEXT DEFAULT 'summary' CHECK(format_type IN ('summary', 'formula_sheet', 'mnemonic', 'qa_sheet')),
    language TEXT DEFAULT 'en',
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE,
    FOREIGN KEY (subject_id) REFERENCES subjects(id) ON DELETE CASCADE,
    FOREIGN KEY (topic_id) REFERENCES syllabus_topics(id) ON DELETE SET NULL
);
CREATE INDEX IF NOT EXISTS idx_notes_user_subject ON user_notes(user_id, subject_id);
```

### 2.11 Tables: `quizzes` and `quiz_questions`
Flexible assessment engine supporting MCQs, True/False, Short Answer, Descriptive, and PYQ Self-Assessments.
```sql
CREATE TABLE IF NOT EXISTS quizzes (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id INTEGER NOT NULL,
    subject_id INTEGER NOT NULL,
    topic_id INTEGER,
    title TEXT NOT NULL,
    quiz_type TEXT DEFAULT 'mcq' CHECK(quiz_type IN ('mcq', 'true_false', 'short_answer', 'descriptive', 'pyq_self_assessment', 'mixed')),
    total_questions INTEGER DEFAULT 5,
    time_limit_minutes INTEGER DEFAULT 10,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE,
    FOREIGN KEY (subject_id) REFERENCES subjects(id) ON DELETE CASCADE,
    FOREIGN KEY (topic_id) REFERENCES syllabus_topics(id) ON DELETE SET NULL
);
CREATE INDEX IF NOT EXISTS idx_quizzes_user_subject ON quizzes(user_id, subject_id);

CREATE TABLE IF NOT EXISTS quiz_questions (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    quiz_id INTEGER NOT NULL,
    topic_id INTEGER,
    question_type TEXT DEFAULT 'mcq' CHECK(question_type IN ('mcq', 'true_false', 'short_answer', 'descriptive', 'pyq_self_assessment')),
    question_text TEXT NOT NULL,
    option_a TEXT NULL,
    option_b TEXT NULL,
    option_c TEXT NULL,
    option_d TEXT NULL,
    options_json TEXT NULL,
    correct_answer TEXT NULL,
    model_answer TEXT DEFAULT '',
    evaluation_rubric TEXT DEFAULT '',
    explanation TEXT DEFAULT '',
    difficulty TEXT DEFAULT 'medium' CHECK(difficulty IN ('easy', 'medium', 'hard')),
    FOREIGN KEY (quiz_id) REFERENCES quizzes(id) ON DELETE CASCADE,
    FOREIGN KEY (topic_id) REFERENCES syllabus_topics(id) ON DELETE SET NULL
);
CREATE INDEX IF NOT EXISTS idx_quiz_questions_quiz_id ON quiz_questions(quiz_id);
```

### 2.12 Tables: `quiz_attempts` and `quiz_responses`
Student test attempts, diagnostic scoring, and multi-format student answers (including self-ratings).
```sql
CREATE TABLE IF NOT EXISTS quiz_attempts (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    quiz_id INTEGER NOT NULL,
    user_id INTEGER NOT NULL,
    score REAL NOT NULL,
    total_possible REAL NOT NULL,
    percentage REAL NOT NULL,
    time_taken_seconds INTEGER DEFAULT 0,
    attempted_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (quiz_id) REFERENCES quizzes(id) ON DELETE CASCADE,
    FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE
);
CREATE INDEX IF NOT EXISTS idx_quiz_attempts_user ON quiz_attempts(user_id);

CREATE TABLE IF NOT EXISTS quiz_responses (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    attempt_id INTEGER NOT NULL,
    question_id INTEGER NOT NULL,
    response_type TEXT DEFAULT 'selection' CHECK(response_type IN ('selection', 'text', 'self_rating')),
    selected_option TEXT NULL,
    text_response TEXT NULL,
    self_rating TEXT NULL CHECK(self_rating IS NULL OR self_rating IN ('know_it', 'partially_know_it', 'dont_know_it')),
    score_awarded REAL DEFAULT 0.0,
    is_correct INTEGER DEFAULT 0 CHECK(is_correct IN (0, 1)),
    feedback TEXT DEFAULT '',
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (attempt_id) REFERENCES quiz_attempts(id) ON DELETE CASCADE,
    FOREIGN KEY (question_id) REFERENCES quiz_questions(id) ON DELETE CASCADE
);
CREATE INDEX IF NOT EXISTS idx_quiz_responses_attempt ON quiz_responses(attempt_id);
```

### 2.13 Table: `topic_mastery`
Current mastery rating per student per topic, supporting dynamic exponential moving average update and weak-topic priority scoring.
```sql
CREATE TABLE IF NOT EXISTS topic_mastery (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id INTEGER NOT NULL,
    subject_id INTEGER NOT NULL,
    topic_id INTEGER NOT NULL,
    mastery_score REAL DEFAULT 0.0 CHECK(mastery_score BETWEEN 0.0 AND 100.0),
    mastery_level TEXT DEFAULT 'novice' CHECK(mastery_level IN ('novice', 'developing', 'proficient', 'mastered')),
    accuracy_rate REAL DEFAULT 0.0,
    total_attempts INTEGER DEFAULT 0,
    last_studied_at TIMESTAMP NULL,
    confidence_rating INTEGER DEFAULT 3 CHECK(confidence_rating BETWEEN 1 AND 5),
    is_weak_topic INTEGER DEFAULT 0 CHECK(is_weak_topic IN (0, 1)),
    weak_priority_score REAL DEFAULT 0.0,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    UNIQUE(user_id, topic_id),
    FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE,
    FOREIGN KEY (subject_id) REFERENCES subjects(id) ON DELETE CASCADE,
    FOREIGN KEY (topic_id) REFERENCES syllabus_topics(id) ON DELETE CASCADE
);
CREATE INDEX IF NOT EXISTS idx_mastery_user_subject ON topic_mastery(user_id, subject_id);
CREATE INDEX IF NOT EXISTS idx_mastery_user_topic ON topic_mastery(user_id, topic_id);
CREATE INDEX IF NOT EXISTS idx_mastery_weak_priority ON topic_mastery(user_id, is_weak_topic, weak_priority_score DESC);
```

### 2.14 Tables: `study_plans` and `study_tasks`
Personalized revision timetable entries generated by the adaptive scheduler. Supports single-subject and all-enrolled-subjects comprehensive plans with capacity-constrained daily task limits.
```sql
CREATE TABLE IF NOT EXISTS study_plans (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id INTEGER NOT NULL,
    subject_id INTEGER NULL,
    start_date DATE NOT NULL,
    end_date DATE NOT NULL,
    daily_target_hours REAL DEFAULT 3.0,
    status TEXT DEFAULT 'active' CHECK(status IN ('active', 'completed', 'archived')),
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    title TEXT DEFAULT 'Study Plan',
    exam_date DATE NULL,
    study_days_json TEXT DEFAULT '[]',
    scope_type TEXT DEFAULT 'single_subject' CHECK(scope_type IN ('single_subject', 'all_subjects')),
    plan_strategy TEXT DEFAULT 'balanced' CHECK(plan_strategy IN ('balanced', 'spaced_repetition', 'exam_crunch')),
    FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE,
    FOREIGN KEY (subject_id) REFERENCES subjects(id) ON DELETE CASCADE
);
CREATE INDEX IF NOT EXISTS idx_study_plans_user_subject ON study_plans(user_id, subject_id);

CREATE TABLE IF NOT EXISTS study_tasks (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    plan_id INTEGER NOT NULL,
    topic_id INTEGER NOT NULL,
    subject_id INTEGER NULL,
    scheduled_date DATE NOT NULL,
    task_type TEXT DEFAULT 'learn' CHECK(task_type IN ('learn', 'revise', 'practice_quiz', 'pyq_solve', 'watch_video')),
    allocated_minutes INTEGER DEFAULT 45,
    is_completed INTEGER DEFAULT 0 CHECK(is_completed IN (0, 1)),
    completed_at TIMESTAMP NULL,
    title TEXT DEFAULT '',
    notes TEXT DEFAULT '',
    interval_day INTEGER NULL,
    FOREIGN KEY (plan_id) REFERENCES study_plans(id) ON DELETE CASCADE,
    FOREIGN KEY (topic_id) REFERENCES syllabus_topics(id) ON DELETE CASCADE,
    FOREIGN KEY (subject_id) REFERENCES subjects(id) ON DELETE CASCADE
);
CREATE INDEX IF NOT EXISTS idx_tasks_plan_date ON study_tasks(plan_id, scheduled_date);
```

### 2.15 Tables: `video_recommendations` and `user_video_progress`
Curated academic video pointers and user-specific watch progress.
```sql
CREATE TABLE IF NOT EXISTS video_recommendations (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    topic_id INTEGER NOT NULL,
    video_title TEXT NOT NULL,
    video_url TEXT NOT NULL,
    channel_name TEXT DEFAULT '',
    duration TEXT DEFAULT '',
    language TEXT DEFAULT 'en' CHECK(language IN ('en', 'simple_en', 'hi', 'hinglish')),
    difficulty_level TEXT DEFAULT 'intermediate' CHECK(difficulty_level IN ('beginner', 'intermediate', 'advanced')),
    thumbnail_url TEXT DEFAULT '',
    relevance_score REAL DEFAULT 0.0,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (topic_id) REFERENCES syllabus_topics(id) ON DELETE CASCADE
);
CREATE INDEX IF NOT EXISTS idx_video_topic_lang ON video_recommendations(topic_id, language);

CREATE TABLE IF NOT EXISTS user_video_progress (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id INTEGER NOT NULL,
    video_id INTEGER NOT NULL,
    is_watched INTEGER DEFAULT 0 CHECK(is_watched IN (0, 1)),
    is_bookmarked INTEGER DEFAULT 0 CHECK(is_bookmarked IN (0, 1)),
    user_rating INTEGER DEFAULT NULL CHECK(user_rating BETWEEN 1 AND 5),
    watched_at TIMESTAMP NULL,
    UNIQUE(user_id, video_id),
    FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE,
    FOREIGN KEY (video_id) REFERENCES video_recommendations(id) ON DELETE CASCADE
);
CREATE INDEX IF NOT EXISTS idx_video_progress_user ON user_video_progress(user_id);
```

### 2.16 Table: `chat_conversations`
RAG AI Tutor conversational sessions organized per student and optionally scoped to a specific academic subject.
```sql
CREATE TABLE IF NOT EXISTS chat_conversations (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id INTEGER NOT NULL,
    subject_id INTEGER,
    title TEXT NOT NULL,
    language TEXT DEFAULT 'en' CHECK(language IN ('en', 'simple_en', 'hi', 'hinglish')),
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE,
    FOREIGN KEY (subject_id) REFERENCES subjects(id) ON DELETE SET NULL
);
CREATE INDEX IF NOT EXISTS idx_chat_conv_user ON chat_conversations(user_id);
```

### 2.17 Table: `chat_messages`
Multi-turn conversational messages between student and grounded AI Tutor, storing exact source citations as structured JSON.
```sql
CREATE TABLE IF NOT EXISTS chat_messages (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    conversation_id INTEGER NOT NULL,
    sender TEXT NOT NULL CHECK(sender IN ('user', 'assistant', 'system')),
    message TEXT NOT NULL,
    sources_json TEXT DEFAULT '[]',
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (conversation_id) REFERENCES chat_conversations(id) ON DELETE CASCADE
);
CREATE INDEX IF NOT EXISTS idx_chat_msg_conv ON chat_messages(conversation_id);
```
