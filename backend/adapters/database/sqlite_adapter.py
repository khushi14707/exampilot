import sqlite3
import os
import json
import hashlib
import datetime
import re
from contextlib import contextmanager
from typing import Optional, Dict, Any, List
from backend.adapters.database.base import BaseDatabaseAdapter

SCHEMA_DDL = """
-- Core Tables
CREATE TABLE IF NOT EXISTS schema_migrations (
    version TEXT PRIMARY KEY,
    applied_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS users (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    email TEXT UNIQUE NOT NULL,
    password_hash TEXT NOT NULL,
    full_name TEXT NOT NULL,
    education_level TEXT DEFAULT 'college' CHECK(education_level IN ('school', 'college')),
    school_class TEXT DEFAULT '' CHECK(school_class IN ('', '9', '10', '11', '12')),
    board TEXT DEFAULT '' CHECK(board IN ('', 'CBSE', 'ICSE', 'State Board', 'Other')),
    stream TEXT DEFAULT '' CHECK(stream IN ('', 'Science', 'Commerce', 'Arts/Humanities', 'Other')),
    degree_course TEXT DEFAULT '' CHECK(degree_course IN ('', 'B.Tech', 'BCA', 'BBA', 'BA', 'B.Sc', 'B.Com', 'Diploma', 'Other')),
    college TEXT DEFAULT '',
    branch TEXT DEFAULT '',
    semester INTEGER DEFAULT 1,
    target_exam_date DATE,
    learning_level TEXT DEFAULT 'intermediate' CHECK(learning_level IN ('beginner', 'intermediate', 'advanced')),
    notes_style TEXT DEFAULT 'exam_oriented' CHECK(notes_style IN ('short', 'detailed', 'exam_oriented', 'concept_oriented')),
    explanation_format TEXT DEFAULT 'both' CHECK(explanation_format IN ('text', 'diagrams', 'both')),
    content_language TEXT DEFAULT 'en' CHECK(content_language IN ('en', 'simple_en', 'hi', 'hinglish')),
    preferred_language TEXT DEFAULT 'en' CHECK(preferred_language IN ('en', 'simple_en', 'hi', 'hinglish')),
    study_hours_per_day REAL DEFAULT 3.0,
    theme TEXT DEFAULT 'light' CHECK(theme IN ('light', 'dark', 'system')),
    is_active INTEGER DEFAULT 1 CHECK(is_active IN (0, 1)),
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);
CREATE INDEX IF NOT EXISTS idx_users_email ON users(email);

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

CREATE TABLE IF NOT EXISTS study_materials (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id INTEGER NOT NULL,
    subject_id INTEGER NOT NULL,
    filename TEXT NOT NULL,
    original_name TEXT NOT NULL,
    file_type TEXT DEFAULT 'pdf',
    file_size INTEGER DEFAULT 0,
    storage_path TEXT NOT NULL,
    file_hash TEXT DEFAULT '',
    processed_status TEXT DEFAULT 'pending' CHECK(processed_status IN ('pending', 'processing', 'completed', 'failed')),
    page_count INTEGER DEFAULT 0,
    chunk_count INTEGER DEFAULT 0,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE,
    FOREIGN KEY (subject_id) REFERENCES subjects(id) ON DELETE CASCADE
);
CREATE INDEX IF NOT EXISTS idx_materials_user_subject ON study_materials(user_id, subject_id);

CREATE TABLE IF NOT EXISTS document_chunks (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    material_id INTEGER NOT NULL,
    topic_id INTEGER,
    page_number INTEGER NOT NULL,
    chunk_index INTEGER NOT NULL,
    content TEXT NOT NULL,
    embedding_id TEXT DEFAULT '',
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (material_id) REFERENCES study_materials(id) ON DELETE CASCADE,
    FOREIGN KEY (topic_id) REFERENCES syllabus_topics(id) ON DELETE SET NULL
);
CREATE INDEX IF NOT EXISTS idx_chunks_material_id ON document_chunks(material_id);
CREATE INDEX IF NOT EXISTS idx_chunks_topic_id ON document_chunks(topic_id);

CREATE TABLE IF NOT EXISTS pyqs (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id INTEGER NOT NULL,
    subject_id INTEGER NOT NULL,
    year INTEGER NOT NULL,
    exam_term TEXT DEFAULT 'Final' CHECK(exam_term IN ('Midterm', 'Final', 'Supplementary', 'Unit Test')),
    filename TEXT NOT NULL,
    storage_path TEXT NOT NULL,
    processed_status TEXT DEFAULT 'pending' CHECK(processed_status IN ('pending', 'processing', 'completed', 'failed')),
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE,
    FOREIGN KEY (subject_id) REFERENCES subjects(id) ON DELETE CASCADE
);
CREATE INDEX IF NOT EXISTS idx_pyqs_user_subject ON pyqs(user_id, subject_id);

CREATE TABLE IF NOT EXISTS pyq_questions (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    pyq_id INTEGER NOT NULL,
    topic_id INTEGER,
    question_text TEXT NOT NULL,
    marks INTEGER DEFAULT 5,
    question_type TEXT DEFAULT 'theory' CHECK(question_type IN ('theory', 'numerical', 'derivation', 'mcq')),
    frequency_count INTEGER DEFAULT 1,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (pyq_id) REFERENCES pyqs(id) ON DELETE CASCADE,
    FOREIGN KEY (topic_id) REFERENCES syllabus_topics(id) ON DELETE SET NULL
);
CREATE INDEX IF NOT EXISTS idx_pyq_questions_topic_id ON pyq_questions(topic_id);

CREATE TABLE IF NOT EXISTS topic_importance (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    subject_id INTEGER NOT NULL,
    topic_id INTEGER UNIQUE NOT NULL,
    pyq_appearance_count INTEGER DEFAULT 0,
    total_marks_allotted INTEGER DEFAULT 0,
    importance_score REAL DEFAULT 0.0,
    priority_level TEXT DEFAULT 'medium' CHECK(priority_level IN ('high', 'medium', 'low')),
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (subject_id) REFERENCES subjects(id) ON DELETE CASCADE,
    FOREIGN KEY (topic_id) REFERENCES syllabus_topics(id) ON DELETE CASCADE
);
CREATE INDEX IF NOT EXISTS idx_topic_importance_score ON topic_importance(importance_score DESC);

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

-- Phase 2: AI Tutor Chat Conversations & Messages
CREATE TABLE IF NOT EXISTS chat_conversations (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id INTEGER NOT NULL,
    subject_id INTEGER NULL,
    title TEXT NOT NULL,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE,
    FOREIGN KEY (subject_id) REFERENCES subjects(id) ON DELETE SET NULL
);
CREATE INDEX IF NOT EXISTS idx_chat_conversations_user ON chat_conversations(user_id);

CREATE TABLE IF NOT EXISTS chat_messages (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    conversation_id INTEGER NOT NULL,
    user_id INTEGER NOT NULL,
    role TEXT NOT NULL CHECK(role IN ('user', 'assistant', 'system')),
    content TEXT NOT NULL,
    sources_json TEXT DEFAULT '[]',
    content_language TEXT DEFAULT 'en',
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (conversation_id) REFERENCES chat_conversations(id) ON DELETE CASCADE,
    FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE
);
CREATE INDEX IF NOT EXISTS idx_chat_messages_conv ON chat_messages(conversation_id);
CREATE INDEX IF NOT EXISTS idx_chat_messages_user ON chat_messages(user_id);
"""

class SQLiteDatabaseAdapter(BaseDatabaseAdapter):
    """Production-grade SQLite adapter with foreign keys and WAL mode enabled."""

    def __init__(self, db_path: str):
        self.db_path = db_path
        os.makedirs(os.path.dirname(os.path.abspath(self.db_path)), exist_ok=True)

    @contextmanager
    def _connection(self):
        """Context manager guaranteeing connection cleanup and foreign key enforcement."""
        conn = sqlite3.connect(self.db_path, timeout=30.0)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA foreign_keys = ON;")
        conn.execute("PRAGMA journal_mode = WAL;")
        try:
            yield conn
        finally:
            conn.close()

    def initialize_schema(self) -> None:
        """Create all tables non-destructively and apply incremental column migrations safely."""
        with self._connection() as conn:
            conn.executescript(SCHEMA_DDL)
            
            # Safe Non-Destructive Column Migration for existing databases
            cursor = conn.cursor()
            
            # 1. Users table migrations
            cursor.execute("PRAGMA table_info(users)")
            existing_user_cols = {row['name'] for row in cursor.fetchall()}
            user_migrations = [
                ('education_level', "TEXT DEFAULT 'college'"),
                ('school_class', "TEXT DEFAULT ''"),
                ('board', "TEXT DEFAULT ''"),
                ('stream', "TEXT DEFAULT ''"),
                ('degree_course', "TEXT DEFAULT ''"),
                ('content_language', "TEXT DEFAULT 'en'")
            ]
            for col_name, col_type in user_migrations:
                if col_name not in existing_user_cols:
                    cursor.execute(f"ALTER TABLE users ADD COLUMN {col_name} {col_type};")

            # 2. Study materials migrations
            cursor.execute("PRAGMA table_info(study_materials)")
            existing_mat_cols = {row['name'] for row in cursor.fetchall()}
            mat_migrations = [
                ('title', "TEXT DEFAULT ''"),
                ('document_type', "TEXT DEFAULT 'notes'"),
                ('academic_year', "TEXT DEFAULT ''"),
                ('ocr_needed', "INTEGER DEFAULT 0"),
                ('error_message', "TEXT DEFAULT ''"),
                ('file_hash', "TEXT DEFAULT ''")
            ]
            for col_name, col_type in mat_migrations:
                if col_name not in existing_mat_cols:
                    cursor.execute(f"ALTER TABLE study_materials ADD COLUMN {col_name} {col_type};")

            cursor.execute("CREATE INDEX IF NOT EXISTS idx_materials_user_subj_hash ON study_materials(user_id, subject_id, file_hash);")

            # 3. Document chunks migrations
            cursor.execute("PRAGMA table_info(document_chunks)")
            existing_chunk_cols = {row['name'] for row in cursor.fetchall()}
            chunk_migrations = [
                ('user_id', "INTEGER DEFAULT 0"),
                ('subject_id', "INTEGER DEFAULT 0")
            ]
            for col_name, col_type in chunk_migrations:
                if col_name not in existing_chunk_cols:
                    cursor.execute(f"ALTER TABLE document_chunks ADD COLUMN {col_name} {col_type};")

            # 4. Safe legacy cleanup for negative subject code strings
            cursor.execute("UPDATE subjects SET code = 'ENG-101' WHERE code = '-101' AND name LIKE '%Engineering%'")
            cursor.execute("UPDATE subjects SET code = 'MATH-102' WHERE code = '-102' AND name LIKE '%Math%'")
            cursor.execute("UPDATE subjects SET code = 'CS-103' WHERE code = '-103' AND name LIKE '%Computing%'")
            cursor.execute("UPDATE subjects SET code = '' WHERE code LIKE '-%'")

            # 5. Safe backfill of file_hash for existing study materials
            cursor.execute("SELECT id, storage_path FROM study_materials WHERE file_hash IS NULL OR file_hash = ''")
            rows_to_hash = cursor.fetchall()
            for r in rows_to_hash:
                mat_id, rel_path = r['id'], r['storage_path']
                if rel_path:
                    for base_folder in ['uploads', os.path.join(os.path.dirname(self.db_path), 'uploads')]:
                        fpath = os.path.join(base_folder, rel_path)
                        if os.path.exists(fpath):
                            try:
                                with open(fpath, 'rb') as f:
                                    h = hashlib.sha256(f.read()).hexdigest()
                                cursor.execute("UPDATE study_materials SET file_hash = ? WHERE id = ?", (h, mat_id))
                                break
                            except Exception:
                                pass

            # 6. Phase 3: PYQ and Topic Importance incremental migrations
            cursor.execute("PRAGMA table_info(pyqs)")
            existing_pyq_cols = {row['name'] for row in cursor.fetchall()}
            pyq_migrations = [
                ('material_id', "INTEGER DEFAULT 0"),
                ('title', "TEXT DEFAULT ''"),
                ('question_count', "INTEGER DEFAULT 0")
            ]
            for col_name, col_type in pyq_migrations:
                if col_name not in existing_pyq_cols:
                    cursor.execute(f"ALTER TABLE pyqs ADD COLUMN {col_name} {col_type};")

            cursor.execute("PRAGMA table_info(pyq_questions)")
            existing_pyq_q_cols = {row['name'] for row in cursor.fetchall()}
            pyq_q_migrations = [
                ('material_id', "INTEGER DEFAULT 0"),
                ('question_number', "TEXT DEFAULT ''"),
                ('academic_year', "TEXT DEFAULT ''"),
                ('section', "TEXT DEFAULT ''"),
                ('page_number', "INTEGER DEFAULT 1"),
                ('confidence_score', "REAL DEFAULT 0.0"),
                ('confidence_level', "TEXT DEFAULT 'unmapped'"),
                ('secondary_topic_id', "INTEGER DEFAULT NULL"),
                ('is_manually_mapped', "INTEGER DEFAULT 0")
            ]
            for col_name, col_type in pyq_q_migrations:
                if col_name not in existing_pyq_q_cols:
                    cursor.execute(f"ALTER TABLE pyq_questions ADD COLUMN {col_name} {col_type};")

            cursor.execute("PRAGMA table_info(topic_importance)")
            existing_ti_cols = {row['name'] for row in cursor.fetchall()}
            ti_migrations = [
                ('years_appeared_count', "INTEGER DEFAULT 0"),
                ('frequency_score', "REAL DEFAULT 0.0"),
                ('marks_score', "REAL DEFAULT 0.0"),
                ('years_list', "TEXT DEFAULT ''")
            ]
            for col_name, col_type in ti_migrations:
                if col_name not in existing_ti_cols:
                    cursor.execute(f"ALTER TABLE topic_importance ADD COLUMN {col_name} {col_type};")

            cursor.execute("CREATE INDEX IF NOT EXISTS idx_pyq_questions_material ON pyq_questions(material_id);")
            cursor.execute("CREATE INDEX IF NOT EXISTS idx_pyq_questions_topic ON pyq_questions(topic_id);")
            cursor.execute("CREATE INDEX IF NOT EXISTS idx_topic_importance_subj ON topic_importance(subject_id);")

            # 7. Phase 4: Personalised Notes & Video Learning incremental migrations
            cursor.execute("PRAGMA table_info(user_notes)")
            existing_notes_cols = {row['name'] for row in cursor.fetchall()}
            notes_migrations = [
                ('unit_id', "INTEGER DEFAULT NULL"),
                ('scope', "TEXT DEFAULT 'topic'"),
                ('notes_style', "TEXT DEFAULT 'exam_oriented'"),
                ('learning_level', "TEXT DEFAULT 'intermediate'"),
                ('sources_json', "TEXT DEFAULT '[]'"),
                ('diagram_code', "TEXT DEFAULT ''"),
                ('version', "INTEGER DEFAULT 1")
            ]
            for col_name, col_type in notes_migrations:
                if col_name not in existing_notes_cols:
                    cursor.execute(f"ALTER TABLE user_notes ADD COLUMN {col_name} {col_type};")

            cursor.execute("CREATE INDEX IF NOT EXISTS idx_notes_user_topic ON user_notes(user_id, topic_id);")
            cursor.execute("CREATE INDEX IF NOT EXISTS idx_notes_user_unit ON user_notes(user_id, unit_id);")

            cursor.execute("PRAGMA table_info(video_recommendations)")
            existing_video_cols = {row['name'] for row in cursor.fetchall()}
            video_migrations = [
                ('subject_id', "INTEGER DEFAULT NULL"),
                ('unit_id', "INTEGER DEFAULT NULL"),
                ('video_id_code', "TEXT DEFAULT ''"),
                ('description', "TEXT DEFAULT ''"),
                ('published_at', "TEXT DEFAULT ''"),
                ('view_count', "INTEGER DEFAULT 0"),
                ('like_count', "INTEGER DEFAULT 0"),
                ('recommendation_reason', "TEXT DEFAULT ''"),
                ('duration_seconds', "INTEGER DEFAULT 0")
            ]
            for col_name, col_type in video_migrations:
                if col_name not in existing_video_cols:
                    cursor.execute(f"ALTER TABLE video_recommendations ADD COLUMN {col_name} {col_type};")

            cursor.execute("CREATE INDEX IF NOT EXISTS idx_video_subject ON video_recommendations(subject_id);")
            cursor.execute("CREATE INDEX IF NOT EXISTS idx_video_code ON video_recommendations(video_id_code);")

            # 8. Phase 5: Smart Quiz, Topic Mastery & Study Planner migrations
            cursor.execute("PRAGMA table_info(quizzes)")
            existing_quiz_cols = {row['name'] for row in cursor.fetchall()}
            quiz_migrations = [
                ('difficulty', "TEXT DEFAULT 'medium'"),
                ('language', "TEXT DEFAULT 'en'"),
                ('unit_id', "INTEGER DEFAULT NULL")
            ]
            for col_name, col_type in quiz_migrations:
                if col_name not in existing_quiz_cols:
                    cursor.execute(f"ALTER TABLE quizzes ADD COLUMN {col_name} {col_type};")

            cursor.execute("PRAGMA table_info(quiz_questions)")
            existing_qq_cols = {row['name'] for row in cursor.fetchall()}
            if 'points' not in existing_qq_cols:
                cursor.execute("ALTER TABLE quiz_questions ADD COLUMN points REAL DEFAULT 1.0;")

            # 8. Phase 5 & 5.1: Smart Quiz, Topic Mastery & Study Planner (Single-Subject + All-Subjects Scope)
            cursor.execute("PRAGMA table_info(study_plans)")
            plan_col_records = cursor.fetchall()
            existing_plan_cols = {row['name'] for row in plan_col_records}
            subject_id_col = next((row for row in plan_col_records if row['name'] == 'subject_id'), None)

            # Recreate study_plans if subject_id is NOT NULL or scope_type is missing
            if (subject_id_col and subject_id_col['notnull'] == 1) or ('scope_type' not in existing_plan_cols):
                cursor.execute("PRAGMA foreign_keys = OFF;")
                cursor.execute("""
                    CREATE TABLE study_plans_v51 (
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
                        FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE,
                        FOREIGN KEY (subject_id) REFERENCES subjects(id) ON DELETE CASCADE
                    );
                """)
                cursor.execute("""
                    INSERT INTO study_plans_v51 (
                        id, user_id, subject_id, start_date, end_date, daily_target_hours,
                        status, created_at, title, exam_date, study_days_json, scope_type
                    )
                    SELECT
                        id, user_id,
                        CASE WHEN subject_id = 0 THEN NULL ELSE subject_id END,
                        start_date, end_date, daily_target_hours, status, created_at,
                        COALESCE(title, 'Study Plan'),
                        exam_date,
                        COALESCE(study_days_json, '[]'),
                        CASE WHEN subject_id IS NULL OR subject_id = 0 THEN 'all_subjects' ELSE 'single_subject' END
                    FROM study_plans;
                """)
                cursor.execute("DROP TABLE study_plans;")
                cursor.execute("ALTER TABLE study_plans_v51 RENAME TO study_plans;")
                cursor.execute("CREATE INDEX IF NOT EXISTS idx_study_plans_user_subject ON study_plans(user_id, subject_id);")
                cursor.execute("CREATE INDEX IF NOT EXISTS idx_study_plans_scope ON study_plans(user_id, scope_type, status);")
                cursor.execute("PRAGMA foreign_keys = ON;")
            else:
                plan_migrations = [
                    ('title', "TEXT DEFAULT 'Study Plan'"),
                    ('exam_date', "DATE NULL"),
                    ('study_days_json', "TEXT DEFAULT '[]'"),
                    ('scope_type', "TEXT DEFAULT 'single_subject'")
                ]
                for col_name, col_type in plan_migrations:
                    if col_name not in existing_plan_cols:
                        cursor.execute(f"ALTER TABLE study_plans ADD COLUMN {col_name} {col_type};")

            # Check study_tasks: ensure subject_id exists and task_type allows watch_video
            cursor.execute("PRAGMA table_info(study_tasks)")
            task_col_records = cursor.fetchall()
            existing_task_cols = {row['name'] for row in task_col_records}
            cursor.execute("SELECT sql FROM sqlite_master WHERE type='table' AND name='study_tasks'")
            task_sql_row = cursor.fetchone()
            task_sql = task_sql_row['sql'] if task_sql_row else ''

            if ('subject_id' not in existing_task_cols) or ('watch_video' not in task_sql):
                cursor.execute("PRAGMA foreign_keys = OFF;")
                cursor.execute("""
                    CREATE TABLE study_tasks_v51 (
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
                        FOREIGN KEY (plan_id) REFERENCES study_plans(id) ON DELETE CASCADE,
                        FOREIGN KEY (topic_id) REFERENCES syllabus_topics(id) ON DELETE CASCADE,
                        FOREIGN KEY (subject_id) REFERENCES subjects(id) ON DELETE CASCADE
                    );
                """)
                cursor.execute("""
                    INSERT INTO study_tasks_v51 (
                        id, plan_id, topic_id, subject_id, scheduled_date, task_type,
                        allocated_minutes, is_completed, completed_at, title, notes
                    )
                    SELECT
                        st.id, st.plan_id, st.topic_id,
                        COALESCE(
                            (SELECT u.subject_id FROM syllabus_topics t JOIN syllabus_units u ON t.unit_id = u.id WHERE t.id = st.topic_id),
                            (SELECT sp.subject_id FROM study_plans sp WHERE sp.id = st.plan_id)
                        ) as subject_id,
                        st.scheduled_date, st.task_type, st.allocated_minutes, st.is_completed, st.completed_at,
                        COALESCE(st.title, ''), COALESCE(st.notes, '')
                    FROM study_tasks st;
                """)
                cursor.execute("DROP TABLE study_tasks;")
                cursor.execute("ALTER TABLE study_tasks_v51 RENAME TO study_tasks;")
                cursor.execute("CREATE INDEX IF NOT EXISTS idx_tasks_plan_date ON study_tasks(plan_id, scheduled_date);")
                cursor.execute("CREATE INDEX IF NOT EXISTS idx_tasks_subject ON study_tasks(subject_id);")
                cursor.execute("PRAGMA foreign_keys = ON;")
            else:
                task_migrations = [
                    ('subject_id', "INTEGER NULL"),
                    ('title', "TEXT DEFAULT ''"),
                    ('notes', "TEXT DEFAULT ''")
                ]
                for col_name, col_type in task_migrations:
                    if col_name not in existing_task_cols:
                        cursor.execute(f"ALTER TABLE study_tasks ADD COLUMN {col_name} {col_type};")

            # 9. Phase 6: Adaptive Study Planner (Spaced Repetition & Catch-Up) + Video Recommendations
            cursor.execute("PRAGMA table_info(study_plans)")
            existing_plan_cols = {row['name'] for row in cursor.fetchall()}
            if 'plan_strategy' not in existing_plan_cols:
                cursor.execute("ALTER TABLE study_plans ADD COLUMN plan_strategy TEXT DEFAULT 'balanced';")

            cursor.execute("PRAGMA table_info(study_tasks)")
            existing_task_cols = {row['name'] for row in cursor.fetchall()}
            if 'interval_day' not in existing_task_cols:
                cursor.execute("ALTER TABLE study_tasks ADD COLUMN interval_day INTEGER NULL;")

            cursor.execute("CREATE INDEX IF NOT EXISTS idx_tasks_interval ON study_tasks(plan_id, interval_day);")
            cursor.execute("CREATE INDEX IF NOT EXISTS idx_tasks_completion_date ON study_tasks(plan_id, is_completed, scheduled_date);")

            conn.execute(
                "INSERT OR IGNORE INTO schema_migrations (version) VALUES (?)",
                ("6.0.0",)
            )
            conn.commit()

    def create_user(self, user_data: Dict[str, Any]) -> Dict[str, Any]:
        """Insert a user and return the inserted record."""
        query = """
            INSERT INTO users (
                email, password_hash, full_name, education_level, school_class,
                board, stream, degree_course, college, branch, semester,
                target_exam_date, learning_level, notes_style, explanation_format,
                content_language, preferred_language, study_hours_per_day, theme
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """
        content_lang = user_data.get('content_language') or user_data.get('preferred_language', 'en')
        params = (
            user_data['email'],
            user_data['password_hash'],
            user_data['full_name'],
            user_data.get('education_level', 'college'),
            user_data.get('school_class', ''),
            user_data.get('board', ''),
            user_data.get('stream', ''),
            user_data.get('degree_course', ''),
            user_data.get('college', ''),
            user_data.get('branch', ''),
            user_data.get('semester', 1),
            user_data.get('target_exam_date', None),
            user_data.get('learning_level', 'intermediate'),
            user_data.get('notes_style', 'exam_oriented'),
            user_data.get('explanation_format', 'both'),
            content_lang,
            content_lang,
            user_data.get('study_hours_per_day', 3.0),
            user_data.get('theme', 'light')
        )
        with self._connection() as conn:
            cursor = conn.cursor()
            cursor.execute(query, params)
            user_id = cursor.lastrowid
            conn.commit()
            
        return self.get_user_by_id(user_id)

    def get_user_by_id(self, user_id: int) -> Optional[Dict[str, Any]]:
        with self._connection() as conn:
            cursor = conn.cursor()
            cursor.execute("SELECT * FROM users WHERE id = ?", (user_id,))
            row = cursor.fetchone()
            return dict(row) if row else None

    def get_user_by_email(self, email: str) -> Optional[Dict[str, Any]]:
        with self._connection() as conn:
            cursor = conn.cursor()
            cursor.execute("SELECT * FROM users WHERE LOWER(email) = LOWER(?)", (email.strip(),))
            row = cursor.fetchone()
            return dict(row) if row else None

    def update_user_preferences(self, user_id: int, preferences: Dict[str, Any]) -> bool:
        allowed_fields = [
            'education_level', 'school_class', 'board', 'stream', 'degree_course',
            'learning_level', 'notes_style', 'explanation_format',
            'content_language', 'preferred_language', 'study_hours_per_day', 'theme',
            'college', 'branch', 'semester', 'target_exam_date'
        ]
        updates = []
        params = []
        for key in allowed_fields:
            if key in preferences:
                updates.append(f"{key} = ?")
                params.append(preferences[key])

        # Keep content_language and preferred_language synchronized
        if 'content_language' in preferences and 'preferred_language' not in preferences:
            updates.append("preferred_language = ?")
            params.append(preferences['content_language'])
        elif 'preferred_language' in preferences and 'content_language' not in preferences:
            updates.append("content_language = ?")
            params.append(preferences['preferred_language'])

        if not updates:
            return False

        updates.append("updated_at = CURRENT_TIMESTAMP")
        params.append(user_id)
        query = f"UPDATE users SET {', '.join(updates)} WHERE id = ?"
        
        with self._connection() as conn:
            cursor = conn.cursor()
            cursor.execute(query, tuple(params))
            conn.commit()
            return cursor.rowcount > 0

    def validate_ownership(self, user_id: int, subject_id: Optional[int] = None, topic_id: Optional[int] = None) -> bool:
        """Verify strict tenant consistency across user, subject, and topic."""
        with self._connection() as conn:
            cursor = conn.cursor()
            if subject_id is not None and topic_id is None:
                cursor.execute("SELECT id FROM subjects WHERE id = ? AND user_id = ?", (subject_id, user_id))
                return cursor.fetchone() is not None

            if topic_id is not None and subject_id is None:
                query = """
                    SELECT t.id 
                    FROM syllabus_topics t
                    JOIN syllabus_units u ON t.unit_id = u.id
                    JOIN subjects s ON u.subject_id = s.id
                    WHERE t.id = ? AND s.user_id = ?
                """
                cursor.execute(query, (topic_id, user_id))
                return cursor.fetchone() is not None

            if topic_id is not None and subject_id is not None:
                query = """
                    SELECT t.id 
                    FROM syllabus_topics t
                    JOIN syllabus_units u ON t.unit_id = u.id
                    JOIN subjects s ON u.subject_id = s.id
                    WHERE t.id = ? AND s.id = ? AND s.user_id = ?
                """
                cursor.execute(query, (topic_id, subject_id, user_id))
                return cursor.fetchone() is not None

            return True

    def get_quiz_for_taking(self, quiz_id: int, user_id: int) -> Optional[Dict[str, Any]]:
        """Retrieve quiz and questions, strictly stripping correct answers, model answers, and rubrics."""
        with self._connection() as conn:
            cursor = conn.cursor()
            cursor.execute("""
                SELECT q.*, s.name as subject_name, s.code as subject_code,
                       t.title as topic_title
                FROM quizzes q
                JOIN subjects s ON q.subject_id = s.id
                LEFT JOIN syllabus_topics t ON q.topic_id = t.id
                WHERE q.id = ? AND q.user_id = ?
            """, (quiz_id, user_id))
            quiz_row = cursor.fetchone()
            if not quiz_row:
                return None

            quiz_data = dict(quiz_row)
            cursor.execute("""
                SELECT id, quiz_id, topic_id, question_type, question_text,
                       option_a, option_b, option_c, option_d, options_json, difficulty
                FROM quiz_questions
                WHERE quiz_id = ?
                ORDER BY id ASC
            """, (quiz_id,))
            questions = [dict(r) for r in cursor.fetchall()]
            
            for q in questions:
                q.pop('correct_answer', None)
                q.pop('model_answer', None)
                q.pop('evaluation_rubric', None)
                q.pop('explanation', None)

            quiz_data['questions'] = questions
            return quiz_data

    def get_dashboard_metrics(self, user_id: int) -> Dict[str, Any]:
        """Fetch genuine student metrics from database with no fabricated data."""
        with self._connection() as conn:
            cursor = conn.cursor()
            
            cursor.execute("SELECT COUNT(*) as count FROM subjects WHERE user_id = ?", (user_id,))
            total_subjects = cursor.fetchone()['count']
            
            cursor.execute("SELECT COUNT(*) as count FROM study_materials WHERE user_id = ?", (user_id,))
            total_materials = cursor.fetchone()['count']
            
            cursor.execute("SELECT COUNT(*) as count FROM quiz_attempts WHERE user_id = ?", (user_id,))
            total_quizzes = cursor.fetchone()['count']
            
            cursor.execute("SELECT AVG(mastery_score) as avg_mastery FROM topic_mastery WHERE user_id = ?", (user_id,))
            avg_mastery_row = cursor.fetchone()['avg_mastery']
            average_mastery = round(float(avg_mastery_row), 1) if avg_mastery_row is not None else 0.0
            
            cursor.execute("SELECT COUNT(*) as count FROM topic_mastery WHERE user_id = ? AND is_weak_topic = 1", (user_id,))
            weak_topics_count = cursor.fetchone()['count']

            cursor.execute("""
                SELECT id, name, code, target_score, color_code, created_at 
                FROM subjects 
                WHERE user_id = ? 
                ORDER BY created_at DESC LIMIT 5
            """, (user_id,))
            recent_subjects = [dict(r) for r in cursor.fetchall()]

            cursor.execute("""
                SELECT qa.id, q.title, qa.score, qa.total_possible, qa.percentage, qa.attempted_at
                FROM quiz_attempts qa
                JOIN quizzes q ON qa.quiz_id = q.id
                WHERE qa.user_id = ?
                ORDER BY qa.attempted_at DESC LIMIT 5
            """, (user_id,))
            recent_attempts = [dict(r) for r in cursor.fetchall()]

        radar_data = self.get_mastery_radar_data(user_id)

        return {
            "total_subjects": total_subjects,
            "total_materials": total_materials,
            "total_quizzes": total_quizzes,
            "average_mastery": average_mastery,
            "weak_topics_count": weak_topics_count,
            "recent_subjects": recent_subjects,
            "recent_attempts": recent_attempts,
            "radar_data": radar_data,
            "has_data": total_subjects > 0 or total_materials > 0 or total_quizzes > 0
        }

    # =========================================================================
    # Phase 2: Subject Management
    # =========================================================================
    def create_subject(self, user_id: int, name: str, code: str = '', description: str = '', target_score: int = 85, color_code: str = '#4F46E5') -> Dict[str, Any]:
        with self._connection() as conn:
            cursor = conn.cursor()
            cursor.execute("""
                INSERT INTO subjects (user_id, name, code, description, target_score, color_code)
                VALUES (?, ?, ?, ?, ?, ?)
            """, (user_id, name.strip(), code.strip(), description.strip(), target_score, color_code.strip() or '#4F46E5'))
            subject_id = cursor.lastrowid
            conn.commit()
        return self.get_subject_by_id(subject_id, user_id)

    def get_user_subjects(self, user_id: int) -> List[Dict[str, Any]]:
        with self._connection() as conn:
            cursor = conn.cursor()
            cursor.execute("""
                SELECT s.*, 
                    (SELECT COUNT(*) FROM study_materials WHERE subject_id = s.id) as materials_count
                FROM subjects s 
                WHERE s.user_id = ? 
                ORDER BY s.name COLLATE NOCASE ASC
            """, (user_id,))
            return [dict(row) for row in cursor.fetchall()]

    def get_subject_by_id(self, subject_id: int, user_id: int) -> Optional[Dict[str, Any]]:
        with self._connection() as conn:
            cursor = conn.cursor()
            cursor.execute("SELECT * FROM subjects WHERE id = ? AND user_id = ?", (subject_id, user_id))
            row = cursor.fetchone()
            return dict(row) if row else None

    def delete_subject(self, subject_id: int, user_id: int) -> bool:
        with self._connection() as conn:
            cursor = conn.cursor()
            cursor.execute("DELETE FROM subjects WHERE id = ? AND user_id = ?", (subject_id, user_id))
            conn.commit()
            return cursor.rowcount > 0

    # =========================================================================
    # Phase 2: Study Materials Management
    # =========================================================================
    def create_study_material(self, material_data: Dict[str, Any]) -> Dict[str, Any]:
        with self._connection() as conn:
            cursor = conn.cursor()
            cursor.execute("""
                INSERT INTO study_materials (
                    user_id, subject_id, filename, original_name, file_type, 
                    file_size, storage_path, processed_status, page_count, chunk_count,
                    title, document_type, academic_year, ocr_needed, error_message, file_hash
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """, (
                material_data['user_id'],
                material_data['subject_id'],
                material_data['filename'],
                material_data['original_name'],
                material_data.get('file_type', 'pdf'),
                material_data.get('file_size', 0),
                material_data['storage_path'],
                material_data.get('processed_status', 'pending'),
                material_data.get('page_count', 0),
                material_data.get('chunk_count', 0),
                material_data.get('title') or material_data['original_name'],
                material_data.get('document_type', 'notes'),
                material_data.get('academic_year', ''),
                material_data.get('ocr_needed', 0),
                material_data.get('error_message', ''),
                material_data.get('file_hash', '')
            ))
            material_id = cursor.lastrowid
            conn.commit()
        return self.get_study_material_by_id(material_id, material_data['user_id'])

    def find_study_material_by_hash(self, user_id: int, subject_id: int, file_hash: str) -> Optional[Dict[str, Any]]:
        if not file_hash:
            return None
        with self._connection() as conn:
            cursor = conn.cursor()
            cursor.execute("""
                SELECT sm.*, s.name as subject_name, s.color_code as subject_color
                FROM study_materials sm
                JOIN subjects s ON sm.subject_id = s.id
                WHERE sm.user_id = ? AND sm.subject_id = ? AND sm.file_hash = ?
                LIMIT 1
            """, (user_id, subject_id, file_hash))
            row = cursor.fetchone()
            return dict(row) if row else None

    def get_study_material_by_id(self, material_id: int, user_id: int) -> Optional[Dict[str, Any]]:
        with self._connection() as conn:
            cursor = conn.cursor()
            cursor.execute("""
                SELECT sm.*, s.name as subject_name, s.color_code as subject_color
                FROM study_materials sm
                JOIN subjects s ON sm.subject_id = s.id
                WHERE sm.id = ? AND sm.user_id = ?
            """, (material_id, user_id))
            row = cursor.fetchone()
            return dict(row) if row else None

    def get_user_study_materials(self, user_id: int, subject_id: Optional[int] = None, document_type: Optional[str] = None, search: Optional[str] = None) -> List[Dict[str, Any]]:
        with self._connection() as conn:
            cursor = conn.cursor()
            query = """
                SELECT sm.*, s.name as subject_name, s.color_code as subject_color
                FROM study_materials sm
                JOIN subjects s ON sm.subject_id = s.id
                WHERE sm.user_id = ?
            """
            params: List[Any] = [user_id]
            if subject_id:
                query += " AND sm.subject_id = ?"
                params.append(subject_id)
            if document_type:
                query += " AND sm.document_type = ?"
                params.append(document_type)
            if search:
                query += " AND (sm.title LIKE ? OR sm.original_name LIKE ? OR sm.filename LIKE ?)"
                term = f"%{search.strip()}%"
                params.extend([term, term, term])
            
            query += " ORDER BY sm.created_at DESC"
            cursor.execute(query, params)
            return [dict(row) for row in cursor.fetchall()]

    def update_study_material(self, material_id: int, updates: Dict[str, Any]) -> bool:
        if not updates:
            return True
        allowed_cols = {'title', 'document_type', 'academic_year', 'processed_status', 'page_count', 'chunk_count', 'ocr_needed', 'error_message', 'storage_path'}
        set_clauses = []
        params = []
        for col, val in updates.items():
            if col in allowed_cols:
                set_clauses.append(f"{col} = ?")
                params.append(val)
        if not set_clauses:
            return True
        params.append(material_id)
        with self._connection() as conn:
            cursor = conn.cursor()
            cursor.execute(f"UPDATE study_materials SET {', '.join(set_clauses)} WHERE id = ?", params)
            conn.commit()
            return cursor.rowcount > 0

    def delete_study_material(self, material_id: int, user_id: int) -> bool:
        with self._connection() as conn:
            cursor = conn.cursor()
            cursor.execute("DELETE FROM study_materials WHERE id = ? AND user_id = ?", (material_id, user_id))
            conn.commit()
            return cursor.rowcount > 0

    # =========================================================================
    # Phase 2: Document Chunks
    # =========================================================================
    def save_document_chunks(self, material_id: int, user_id: int, subject_id: int, chunks: List[Dict[str, Any]]) -> int:
        if not chunks:
            return 0
        with self._connection() as conn:
            cursor = conn.cursor()
            cursor.execute("DELETE FROM document_chunks WHERE material_id = ?", (material_id,))
            
            insert_sql = """
                INSERT INTO document_chunks (material_id, topic_id, page_number, chunk_index, content, embedding_id, user_id, subject_id)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            """
            data_to_insert = [
                (
                    material_id,
                    c.get('topic_id'),
                    c.get('page_number', 1),
                    c.get('chunk_index', idx),
                    c.get('content', ''),
                    c.get('embedding_id', ''),
                    user_id,
                    subject_id
                )
                for idx, c in enumerate(chunks)
            ]
            cursor.executemany(insert_sql, data_to_insert)
            conn.commit()
            return len(data_to_insert)

    def get_user_document_chunks(self, user_id: int, subject_id: Optional[int] = None, material_id: Optional[int] = None) -> List[Dict[str, Any]]:
        with self._connection() as conn:
            cursor = conn.cursor()
            query = """
                SELECT dc.*, sm.title as document_title, sm.original_name, sm.document_type, s.name as subject_name
                FROM document_chunks dc
                JOIN study_materials sm ON dc.material_id = sm.id
                JOIN subjects s ON sm.subject_id = s.id
                WHERE sm.user_id = ?
            """
            params: List[Any] = [user_id]
            if subject_id:
                query += " AND sm.subject_id = ?"
                params.append(subject_id)
            if material_id:
                query += " AND dc.material_id = ?"
                params.append(material_id)
            query += " ORDER BY dc.material_id ASC, dc.chunk_index ASC"
            cursor.execute(query, params)
            return [dict(row) for row in cursor.fetchall()]

    def delete_chunks_by_material(self, material_id: int) -> bool:
        with self._connection() as conn:
            cursor = conn.cursor()
            cursor.execute("DELETE FROM document_chunks WHERE material_id = ?", (material_id,))
            conn.commit()
            return True

    # =========================================================================
    # Phase 2: AI Tutor Chat Conversations & Messages
    # =========================================================================
    def create_chat_conversation(self, user_id: int, title: str, subject_id: Optional[int] = None) -> Dict[str, Any]:
        with self._connection() as conn:
            cursor = conn.cursor()
            cursor.execute("""
                INSERT INTO chat_conversations (user_id, title, subject_id)
                VALUES (?, ?, ?)
            """, (user_id, title.strip() or 'New Conversation', subject_id))
            conv_id = cursor.lastrowid
            conn.commit()
        return self.get_chat_conversation_by_id(conv_id, user_id)

    def get_user_chat_conversations(self, user_id: int, subject_id: Optional[int] = None) -> List[Dict[str, Any]]:
        with self._connection() as conn:
            cursor = conn.cursor()
            query = """
                SELECT cc.*, s.name as subject_name, s.color_code as subject_color,
                    (SELECT COUNT(*) FROM chat_messages WHERE conversation_id = cc.id) as message_count
                FROM chat_conversations cc
                LEFT JOIN subjects s ON cc.subject_id = s.id
                WHERE cc.user_id = ?
            """
            params: List[Any] = [user_id]
            if subject_id:
                query += " AND cc.subject_id = ?"
                params.append(subject_id)
            query += " ORDER BY cc.updated_at DESC"
            cursor.execute(query, params)
            return [dict(row) for row in cursor.fetchall()]

    def get_chat_conversation_by_id(self, conversation_id: int, user_id: int) -> Optional[Dict[str, Any]]:
        with self._connection() as conn:
            cursor = conn.cursor()
            cursor.execute("""
                SELECT cc.*, s.name as subject_name, s.color_code as subject_color
                FROM chat_conversations cc
                LEFT JOIN subjects s ON cc.subject_id = s.id
                WHERE cc.id = ? AND cc.user_id = ?
            """, (conversation_id, user_id))
            row = cursor.fetchone()
            return dict(row) if row else None

    def delete_chat_conversation(self, conversation_id: int, user_id: int) -> bool:
        with self._connection() as conn:
            cursor = conn.cursor()
            cursor.execute("DELETE FROM chat_conversations WHERE id = ? AND user_id = ?", (conversation_id, user_id))
            conn.commit()
            return cursor.rowcount > 0

    def add_chat_message(self, conversation_id: int, user_id: int, role: str, content: str, sources_json: str = '[]', content_language: str = 'en') -> Dict[str, Any]:
        with self._connection() as conn:
            cursor = conn.cursor()
            cursor.execute("SELECT id FROM chat_conversations WHERE id = ? AND user_id = ?", (conversation_id, user_id))
            if not cursor.fetchone():
                raise PermissionError("Access denied: conversation does not belong to user.")
            
            cursor.execute("""
                INSERT INTO chat_messages (conversation_id, user_id, role, content, sources_json, content_language)
                VALUES (?, ?, ?, ?, ?, ?)
            """, (conversation_id, user_id, role, content, sources_json, content_language))
            msg_id = cursor.lastrowid

            cursor.execute("UPDATE chat_conversations SET updated_at = CURRENT_TIMESTAMP WHERE id = ?", (conversation_id,))
            conn.commit()

            cursor.execute("SELECT * FROM chat_messages WHERE id = ?", (msg_id,))
            return dict(cursor.fetchone())

    def get_conversation_messages(self, conversation_id: int, user_id: int) -> List[Dict[str, Any]]:
        with self._connection() as conn:
            cursor = conn.cursor()
            cursor.execute("SELECT id FROM chat_conversations WHERE id = ? AND user_id = ?", (conversation_id, user_id))
            if not cursor.fetchone():
                return []
            cursor.execute("""
                SELECT * FROM chat_messages 
                WHERE conversation_id = ? AND user_id = ?
                ORDER BY created_at ASC, id ASC
            """, (conversation_id, user_id))
            return [dict(row) for row in cursor.fetchall()]

    def clear_conversation_messages(self, conversation_id: int, user_id: int) -> bool:
        with self._connection() as conn:
            cursor = conn.cursor()
            cursor.execute("SELECT id FROM chat_conversations WHERE id = ? AND user_id = ?", (conversation_id, user_id))
            if not cursor.fetchone():
                return False
            cursor.execute("DELETE FROM chat_messages WHERE conversation_id = ? AND user_id = ?", (conversation_id, user_id))
            conn.commit()
            return True

    # =========================================================================
    # Phase 3: Syllabus Hierarchy & PYQ Intelligence Methods
    # =========================================================================
    def create_or_replace_syllabus_units(self, subject_id: int, units_data: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        """Idempotently replace all syllabus units and topics for a subject."""
        with self._connection() as conn:
            cursor = conn.cursor()
            # Clear existing units (cascades to topics)
            cursor.execute("DELETE FROM syllabus_units WHERE subject_id = ?", (subject_id,))
            
            for u_idx, u in enumerate(units_data, start=1):
                unit_number = u.get('unit_number') or u_idx
                unit_title = u.get('title') or f"Unit {unit_number}"
                weightage = float(u.get('weightage_percent', 0.0) or 0.0)
                
                cursor.execute("""
                    INSERT INTO syllabus_units (subject_id, unit_number, title, weightage_percent)
                    VALUES (?, ?, ?, ?)
                """, (subject_id, unit_number, unit_title, weightage))
                unit_id = cursor.lastrowid
                
                for t in u.get('topics', []):
                    title = t.get('title', '').strip()
                    if not title:
                        continue
                    desc = t.get('description', '').strip()
                    diff = t.get('difficulty_level', 'medium')
                    est_hours = float(t.get('estimated_hours', 2.0) or 2.0)
                    cursor.execute("""
                        INSERT INTO syllabus_topics (unit_id, title, description, estimated_hours, difficulty_level, importance_score)
                        VALUES (?, ?, ?, ?, ?, 0.0)
                    """, (unit_id, title, desc, est_hours, diff))
            
            conn.commit()
        return self.get_subject_syllabus_tree(subject_id)

    def get_subject_syllabus_tree(self, subject_id: int) -> List[Dict[str, Any]]:
        with self._connection() as conn:
            cursor = conn.cursor()
            cursor.execute("""
                SELECT * FROM syllabus_units 
                WHERE subject_id = ? 
                ORDER BY unit_number ASC, id ASC
            """, (subject_id,))
            units = [dict(r) for r in cursor.fetchall()]

            for u in units:
                cursor.execute("""
                    SELECT t.*, u.title as unit_title, u.unit_number
                    FROM syllabus_topics t
                    JOIN syllabus_units u ON t.unit_id = u.id
                    WHERE t.unit_id = ?
                    ORDER BY t.id ASC
                """, (u['id'],))
                u['topics'] = [dict(t) for t in cursor.fetchall()]

            return units

    def get_topic_by_id(self, topic_id: int) -> Optional[Dict[str, Any]]:
        with self._connection() as conn:
            cursor = conn.cursor()
            cursor.execute("""
                SELECT t.*, u.title as unit_title, u.unit_number, u.subject_id, s.name as subject_name, s.user_id
                FROM syllabus_topics t
                JOIN syllabus_units u ON t.unit_id = u.id
                JOIN subjects s ON u.subject_id = s.id
                WHERE t.id = ?
            """, (topic_id,))
            row = cursor.fetchone()
            return dict(row) if row else None

    def update_syllabus_topic(self, topic_id: int, updates: Dict[str, Any]) -> bool:
        allowed = {'title', 'description', 'estimated_hours', 'difficulty_level', 'importance_score'}
        clean_updates = {k: v for k, v in updates.items() if k in allowed}
        if not clean_updates:
            return False
        set_clauses = [f"{k} = ?" for k in clean_updates.keys()]
        values = list(clean_updates.values()) + [topic_id]
        with self._connection() as conn:
            cursor = conn.cursor()
            cursor.execute(f"UPDATE syllabus_topics SET {', '.join(set_clauses)} WHERE id = ?", values)
            conn.commit()
            return cursor.rowcount > 0

    def create_or_replace_pyq_record(self, pyq_data: Dict[str, Any]) -> Dict[str, Any]:
        with self._connection() as conn:
            cursor = conn.cursor()
            mat_id = pyq_data.get('material_id', 0)
            user_id = pyq_data['user_id']
            subject_id = pyq_data['subject_id']
            year = int(pyq_data.get('year') or 0)
            term = pyq_data.get('exam_term', 'Final')
            filename = pyq_data.get('filename', '')
            storage_path = pyq_data.get('storage_path', '')
            title = pyq_data.get('title', '')
            status = pyq_data.get('processed_status', 'completed')

            # Check if record for material_id already exists
            if mat_id:
                cursor.execute("SELECT id FROM pyqs WHERE material_id = ?", (mat_id,))
                existing = cursor.fetchone()
                if existing:
                    cursor.execute("""
                        UPDATE pyqs SET year = ?, exam_term = ?, title = ?, processed_status = ?
                        WHERE id = ?
                    """, (year, term, title, status, existing['id']))
                    conn.commit()
                    cursor.execute("SELECT * FROM pyqs WHERE id = ?", (existing['id'],))
                    return dict(cursor.fetchone())

            cursor.execute("""
                INSERT INTO pyqs (user_id, subject_id, material_id, year, exam_term, filename, storage_path, title, processed_status)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
            """, (user_id, subject_id, mat_id, year, term, filename, storage_path, title, status))
            pyq_id = cursor.lastrowid
            conn.commit()
            cursor.execute("SELECT * FROM pyqs WHERE id = ?", (pyq_id,))
            return dict(cursor.fetchone())

    def save_pyq_questions(self, pyq_id: int, questions_data: List[Dict[str, Any]]) -> int:
        with self._connection() as conn:
            cursor = conn.cursor()
            # Clear old questions for this pyq_id (prevent duplicates on retry)
            cursor.execute("DELETE FROM pyq_questions WHERE pyq_id = ?", (pyq_id,))
            inserted = 0
            for q in questions_data:
                cursor.execute("""
                    INSERT INTO pyq_questions (
                        pyq_id, material_id, topic_id, question_number, question_text, 
                        marks, academic_year, section, page_number, question_type, 
                        confidence_score, confidence_level, secondary_topic_id, is_manually_mapped
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """, (
                    pyq_id,
                    q.get('material_id', 0),
                    q.get('topic_id'),
                    q.get('question_number', ''),
                    q.get('question_text', ''),
                    int(q.get('marks') or 0),
                    str(q.get('academic_year') or ''),
                    q.get('section', ''),
                    int(q.get('page_number', 1) or 1),
                    q.get('question_type', 'theory'),
                    float(q.get('confidence_score', 0.0) or 0.0),
                    q.get('confidence_level', 'unmapped'),
                    q.get('secondary_topic_id'),
                    int(q.get('is_manually_mapped', 0) or 0)
                ))
                inserted += 1

            # Update question_count in pyqs
            cursor.execute("UPDATE pyqs SET question_count = ? WHERE id = ?", (inserted, pyq_id))
            conn.commit()
            return inserted

    def get_subject_pyq_questions(self, subject_id: int, user_id: int) -> List[Dict[str, Any]]:
        with self._connection() as conn:
            cursor = conn.cursor()
            cursor.execute("""
                SELECT q.*, p.year as pyq_year, p.exam_term, p.title as paper_title, p.title as material_title, p.filename,
                       t.title as topic_title, u.title as unit_title, u.unit_number,
                       t2.title as secondary_topic_title
                FROM pyq_questions q
                JOIN pyqs p ON q.pyq_id = p.id
                LEFT JOIN syllabus_topics t ON q.topic_id = t.id
                LEFT JOIN syllabus_units u ON t.unit_id = u.id
                LEFT JOIN syllabus_topics t2 ON q.secondary_topic_id = t2.id
                WHERE p.subject_id = ? AND p.user_id = ?
                ORDER BY q.id ASC
            """, (subject_id, user_id))
            return [dict(r) for r in cursor.fetchall()]

    def get_topic_mapped_questions(self, topic_id: int, user_id: int) -> List[Dict[str, Any]]:
        with self._connection() as conn:
            cursor = conn.cursor()
            cursor.execute("""
                SELECT q.*, p.year as pyq_year, p.exam_term, p.title as paper_title, p.title as material_title, p.filename, p.storage_path,
                       t.title as topic_title, u.title as unit_title, u.unit_number
                FROM pyq_questions q
                JOIN pyqs p ON q.pyq_id = p.id
                JOIN syllabus_topics t ON q.topic_id = t.id
                JOIN syllabus_units u ON t.unit_id = u.id
                WHERE q.topic_id = ? AND p.user_id = ?
                ORDER BY q.id ASC
            """, (topic_id, user_id))
            return [dict(r) for r in cursor.fetchall()]

    def update_pyq_question_mapping(
        self,
        question_id: int,
        topic_id: Optional[int],
        secondary_topic_id: Optional[int] = None,
        confidence_score: float = 1.0,
        confidence_level: str = 'high',
        is_manual: bool = True
    ) -> bool:
        with self._connection() as conn:
            cursor = conn.cursor()
            cursor.execute("""
                UPDATE pyq_questions
                SET topic_id = ?, secondary_topic_id = ?, confidence_score = ?, confidence_level = ?, is_manually_mapped = ?
                WHERE id = ?
            """, (topic_id, secondary_topic_id, confidence_score, confidence_level, 1 if is_manual else 0, question_id))
            conn.commit()
            return cursor.rowcount > 0

    def save_or_update_topic_importance(self, subject_id: int, importance_records: List[Dict[str, Any]]) -> bool:
        with self._connection() as conn:
            cursor = conn.cursor()
            for r in importance_records:
                topic_id = r['topic_id']
                appearances = int(r.get('pyq_appearance_count', 0))
                total_marks = int(r.get('total_marks_allotted', 0))
                score = float(r.get('importance_score', 0.0))
                priority = r.get('priority_level', 'low')
                years_count = int(r.get('years_appeared_count', 0))
                freq_score = float(r.get('frequency_score', 0.0))
                marks_score = float(r.get('marks_score', 0.0))
                years_list = r.get('years_list', '')

                cursor.execute("""
                    INSERT INTO topic_importance (
                        subject_id, topic_id, pyq_appearance_count, total_marks_allotted,
                        importance_score, priority_level, years_appeared_count,
                        frequency_score, marks_score, years_list, updated_at
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, CURRENT_TIMESTAMP)
                    ON CONFLICT(topic_id) DO UPDATE SET
                        subject_id = excluded.subject_id,
                        pyq_appearance_count = excluded.pyq_appearance_count,
                        total_marks_allotted = excluded.total_marks_allotted,
                        importance_score = excluded.importance_score,
                        priority_level = excluded.priority_level,
                        years_appeared_count = excluded.years_appeared_count,
                        frequency_score = excluded.frequency_score,
                        marks_score = excluded.marks_score,
                        years_list = excluded.years_list,
                        updated_at = CURRENT_TIMESTAMP
                """, (subject_id, topic_id, appearances, total_marks, score, priority, years_count, freq_score, marks_score, years_list))

                # Update score on syllabus_topics for consistency
                cursor.execute("UPDATE syllabus_topics SET importance_score = ? WHERE id = ?", (score, topic_id))

            conn.commit()
            return True

    def get_subject_topic_importance(self, subject_id: int) -> List[Dict[str, Any]]:
        with self._connection() as conn:
            cursor = conn.cursor()
            cursor.execute("""
                SELECT ti.*, t.title as topic_title, t.description as topic_description,
                       u.title as unit_title, u.unit_number
                FROM topic_importance ti
                JOIN syllabus_topics t ON ti.topic_id = t.id
                JOIN syllabus_units u ON t.unit_id = u.id
                WHERE ti.subject_id = ?
                ORDER BY ti.importance_score DESC, ti.pyq_appearance_count DESC
            """, (subject_id,))
            return [dict(r) for r in cursor.fetchall()]

    # =========================================================================
    # Phase 4: Personalised Notes & Video Learning
    # =========================================================================
    def save_user_note(self, note_data: Dict[str, Any]) -> Dict[str, Any]:
        """Save a synthesized note for a student."""
        query = """
            INSERT INTO user_notes (
                user_id, subject_id, topic_id, unit_id, title, content_markdown,
                format_type, language, scope, notes_style, learning_level,
                sources_json, diagram_code, version
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """
        params = (
            note_data['user_id'],
            note_data['subject_id'],
            note_data.get('topic_id'),
            note_data.get('unit_id'),
            note_data['title'],
            note_data['content_markdown'],
            note_data.get('format_type', 'summary'),
            note_data.get('language', 'en'),
            note_data.get('scope', 'topic'),
            note_data.get('notes_style', 'exam_oriented'),
            note_data.get('learning_level', 'intermediate'),
            note_data.get('sources_json', '[]'),
            note_data.get('diagram_code', ''),
            note_data.get('version', 1)
        )
        with self._connection() as conn:
            cursor = conn.cursor()
            cursor.execute(query, params)
            note_id = cursor.lastrowid
            conn.commit()
        return self.get_user_note_by_id(note_id, note_data['user_id'])

    def get_user_notes(
        self,
        user_id: int,
        subject_id: Optional[int] = None,
        unit_id: Optional[int] = None,
        topic_id: Optional[int] = None,
        search: Optional[str] = None
    ) -> List[Dict[str, Any]]:
        """Retrieve student notes with optional filters, sorted by updated date."""
        query = """
            SELECT n.*, s.name as subject_name, s.code as subject_code,
                   t.title as topic_title, u.title as unit_title, u.unit_number
            FROM user_notes n
            JOIN subjects s ON n.subject_id = s.id
            LEFT JOIN syllabus_topics t ON n.topic_id = t.id
            LEFT JOIN syllabus_units u ON (n.unit_id = u.id OR t.unit_id = u.id)
            WHERE n.user_id = ?
        """
        params = [user_id]
        if subject_id:
            query += " AND n.subject_id = ?"
            params.append(subject_id)
        if unit_id:
            query += " AND (n.unit_id = ? OR t.unit_id = ?)"
            params.extend([unit_id, unit_id])
        if topic_id:
            query += " AND n.topic_id = ?"
            params.append(topic_id)
        if search:
            query += " AND (n.title LIKE ? OR n.content_markdown LIKE ?)"
            search_param = f"%{search}%"
            params.extend([search_param, search_param])

        query += " ORDER BY n.updated_at DESC, n.created_at DESC"
        with self._connection() as conn:
            cursor = conn.cursor()
            cursor.execute(query, tuple(params))
            return [dict(r) for r in cursor.fetchall()]

    def get_user_note_by_id(self, note_id: int, user_id: int) -> Optional[Dict[str, Any]]:
        """Retrieve a specific note verifying student ownership."""
        query = """
            SELECT n.*, s.name as subject_name, s.code as subject_code,
                   t.title as topic_title, u.title as unit_title, u.unit_number
            FROM user_notes n
            JOIN subjects s ON n.subject_id = s.id
            LEFT JOIN syllabus_topics t ON n.topic_id = t.id
            LEFT JOIN syllabus_units u ON (n.unit_id = u.id OR t.unit_id = u.id)
            WHERE n.id = ? AND n.user_id = ?
        """
        with self._connection() as conn:
            cursor = conn.cursor()
            cursor.execute(query, (note_id, user_id))
            row = cursor.fetchone()
            return dict(row) if row else None

    def update_user_note(self, note_id: int, user_id: int, updates: Dict[str, Any]) -> bool:
        """Update an existing note's title or content, incrementing version."""
        allowed_fields = [
            'title', 'content_markdown', 'format_type', 'language',
            'notes_style', 'learning_level', 'sources_json', 'diagram_code'
        ]
        set_clauses = ["version = version + 1", "updated_at = CURRENT_TIMESTAMP"]
        params = []
        for f in allowed_fields:
            if f in updates:
                set_clauses.append(f"{f} = ?")
                params.append(updates[f])

        params.extend([note_id, user_id])
        query = f"UPDATE user_notes SET {', '.join(set_clauses)} WHERE id = ? AND user_id = ?"
        with self._connection() as conn:
            cursor = conn.cursor()
            cursor.execute(query, tuple(params))
            conn.commit()
            return cursor.rowcount > 0

    def delete_user_note(self, note_id: int, user_id: int) -> bool:
        """Delete a user note with ownership verification."""
        with self._connection() as conn:
            cursor = conn.cursor()
            cursor.execute("DELETE FROM user_notes WHERE id = ? AND user_id = ?", (note_id, user_id))
            conn.commit()
            return cursor.rowcount > 0

    def save_video_recommendation(self, video_data: Dict[str, Any]) -> Dict[str, Any]:
        """Save or update a video recommendation avoiding duplicates."""
        topic_id = video_data.get('topic_id', 0)
        video_id_code = video_data.get('video_id_code', '').strip()
        video_url = video_data.get('video_url', '').strip()

        with self._connection() as conn:
            cursor = conn.cursor()
            existing = None
            if video_id_code:
                cursor.execute(
                    "SELECT id FROM video_recommendations WHERE topic_id = ? AND video_id_code = ?",
                    (topic_id, video_id_code)
                )
                existing = cursor.fetchone()
            if not existing and video_url:
                cursor.execute(
                    "SELECT id FROM video_recommendations WHERE topic_id = ? AND video_url = ?",
                    (topic_id, video_url)
                )
                existing = cursor.fetchone()

            if existing:
                vid = existing['id']
                cursor.execute("""
                    UPDATE video_recommendations SET
                        video_title = ?, channel_name = ?, duration = ?, language = ?,
                        difficulty_level = ?, thumbnail_url = ?, relevance_score = ?,
                        description = ?, published_at = ?, view_count = ?, like_count = ?,
                        recommendation_reason = ?, duration_seconds = ?
                    WHERE id = ?
                """, (
                    video_data['video_title'],
                    video_data.get('channel_name', ''),
                    video_data.get('duration', ''),
                    video_data.get('language', 'en'),
                    video_data.get('difficulty_level', 'intermediate'),
                    video_data.get('thumbnail_url', ''),
                    video_data.get('relevance_score', 0.0),
                    video_data.get('description', ''),
                    video_data.get('published_at', ''),
                    int(video_data.get('view_count', 0) or 0),
                    int(video_data.get('like_count', 0) or 0),
                    video_data.get('recommendation_reason', ''),
                    int(video_data.get('duration_seconds', 0) or 0),
                    vid
                ))
            else:
                cursor.execute("""
                    INSERT INTO video_recommendations (
                        topic_id, subject_id, unit_id, video_title, video_url,
                        channel_name, duration, language, difficulty_level,
                        thumbnail_url, relevance_score, video_id_code, description, published_at,
                        view_count, like_count, recommendation_reason, duration_seconds
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """, (
                    topic_id,
                    video_data.get('subject_id'),
                    video_data.get('unit_id'),
                    video_data['video_title'],
                    video_url,
                    video_data.get('channel_name', ''),
                    video_data.get('duration', ''),
                    video_data.get('language', 'en'),
                    video_data.get('difficulty_level', 'intermediate'),
                    video_data.get('thumbnail_url', ''),
                    video_data.get('relevance_score', 0.0),
                    video_id_code,
                    video_data.get('description', ''),
                    video_data.get('published_at', ''),
                    int(video_data.get('view_count', 0) or 0),
                    int(video_data.get('like_count', 0) or 0),
                    video_data.get('recommendation_reason', ''),
                    int(video_data.get('duration_seconds', 0) or 0)
                ))
                vid = cursor.lastrowid

            conn.commit()
            cursor.execute("SELECT * FROM video_recommendations WHERE id = ?", (vid,))
            row = cursor.fetchone()
            return dict(row) if row else video_data

    def get_topic_videos(
        self,
        topic_id: int,
        user_id: Optional[int] = None,
        language: Optional[str] = None,
        duration_filter: Optional[str] = None,
        difficulty_filter: Optional[str] = None,
        sort_by: str = 'relevance'
    ) -> List[Dict[str, Any]]:
        """Retrieve recommended videos for a topic with optional student progress and filters."""
        query = """
            SELECT v.*,
                   COALESCE(p.is_bookmarked, 0) as is_bookmarked,
                   COALESCE(p.is_watched, 0) as is_watched,
                   p.user_rating, p.watched_at
            FROM video_recommendations v
            LEFT JOIN user_video_progress p ON (v.id = p.video_id AND p.user_id = ?)
            WHERE v.topic_id = ?
        """
        params: List[Any] = [user_id, topic_id]

        if language and language != 'all':
            query += " AND v.language = ?"
            params.append(language)

        if duration_filter:
            if duration_filter == 'under_10':
                query += " AND (v.duration_seconds > 0 AND v.duration_seconds < 600)"
            elif duration_filter == '10_30':
                query += " AND (v.duration_seconds >= 600 AND v.duration_seconds <= 1800)"
            elif duration_filter == 'above_30':
                query += " AND (v.duration_seconds > 1800)"

        if difficulty_filter and difficulty_filter != 'all':
            query += " AND v.difficulty_level = ?"
            params.append(difficulty_filter)

        if sort_by == 'views':
            query += " ORDER BY v.view_count DESC, v.relevance_score DESC, v.id DESC"
        elif sort_by == 'date':
            query += " ORDER BY v.published_at DESC, v.relevance_score DESC, v.id DESC"
        else: # relevance
            query += " ORDER BY v.relevance_score DESC, v.view_count DESC, v.id DESC"

        with self._connection() as conn:
            cursor = conn.cursor()
            cursor.execute(query, tuple(params))
            return [dict(r) for r in cursor.fetchall()]

    def get_subject_videos(
        self,
        subject_id: int,
        user_id: Optional[int] = None,
        language: Optional[str] = None,
        duration_filter: Optional[str] = None,
        difficulty_filter: Optional[str] = None,
        sort_by: str = 'relevance'
    ) -> List[Dict[str, Any]]:
        """Retrieve videos for all topics under a subject with optional student progress and filters."""
        query = """
            SELECT v.*, t.title as topic_title, u.title as unit_title,
                   COALESCE(p.is_bookmarked, 0) as is_bookmarked,
                   COALESCE(p.is_watched, 0) as is_watched,
                   p.user_rating, p.watched_at
            FROM video_recommendations v
            LEFT JOIN syllabus_topics t ON v.topic_id = t.id
            LEFT JOIN syllabus_units u ON (v.unit_id = u.id OR t.unit_id = u.id)
            LEFT JOIN user_video_progress p ON (v.id = p.video_id AND p.user_id = ?)
            WHERE (v.subject_id = ? OR (t.id IS NOT NULL AND u.subject_id = ?))
        """
        params: List[Any] = [user_id, subject_id, subject_id]

        if language and language != 'all':
            query += " AND v.language = ?"
            params.append(language)

        if duration_filter:
            if duration_filter == 'under_10':
                query += " AND (v.duration_seconds > 0 AND v.duration_seconds < 600)"
            elif duration_filter == '10_30':
                query += " AND (v.duration_seconds >= 600 AND v.duration_seconds <= 1800)"
            elif duration_filter == 'above_30':
                query += " AND (v.duration_seconds > 1800)"

        if difficulty_filter and difficulty_filter != 'all':
            query += " AND v.difficulty_level = ?"
            params.append(difficulty_filter)

        if sort_by == 'views':
            query += " ORDER BY v.view_count DESC, v.relevance_score DESC, v.id DESC"
        elif sort_by == 'date':
            query += " ORDER BY v.published_at DESC, v.relevance_score DESC, v.id DESC"
        else: # relevance
            query += " ORDER BY v.relevance_score DESC, v.view_count DESC, v.id DESC"

        with self._connection() as conn:
            cursor = conn.cursor()
            cursor.execute(query, tuple(params))
            return [dict(r) for r in cursor.fetchall()]

    def toggle_video_bookmark(self, user_id: int, video_id: int) -> bool:
        """Toggle bookmark state in user_video_progress."""
        with self._connection() as conn:
            cursor = conn.cursor()
            cursor.execute("SELECT is_bookmarked FROM user_video_progress WHERE user_id = ? AND video_id = ?", (user_id, video_id))
            row = cursor.fetchone()
            if row:
                new_state = 0 if row['is_bookmarked'] else 1
                cursor.execute("UPDATE user_video_progress SET is_bookmarked = ? WHERE user_id = ? AND video_id = ?", (new_state, user_id, video_id))
            else:
                new_state = 1
                cursor.execute("INSERT INTO user_video_progress (user_id, video_id, is_bookmarked) VALUES (?, ?, 1)", (user_id, video_id))
            conn.commit()
            return bool(new_state)

    def toggle_video_watched(self, user_id: int, video_id: int) -> bool:
        """Toggle watched state in user_video_progress."""
        with self._connection() as conn:
            cursor = conn.cursor()
            cursor.execute("SELECT is_watched FROM user_video_progress WHERE user_id = ? AND video_id = ?", (user_id, video_id))
            row = cursor.fetchone()
            if row:
                new_state = 0 if row['is_watched'] else 1
                watched_at = "CURRENT_TIMESTAMP" if new_state else "NULL"
                cursor.execute(f"UPDATE user_video_progress SET is_watched = ?, watched_at = {watched_at} WHERE user_id = ? AND video_id = ?", (new_state, user_id, video_id))
            else:
                new_state = 1
                cursor.execute("INSERT INTO user_video_progress (user_id, video_id, is_watched, watched_at) VALUES (?, ?, 1, CURRENT_TIMESTAMP)", (user_id, video_id))
            conn.commit()
            return bool(new_state)

    def get_user_bookmarked_videos(self, user_id: int) -> List[Dict[str, Any]]:
        """Retrieve all videos bookmarked by a student."""
        query = """
            SELECT v.*, t.title as topic_title, s.name as subject_name,
                   1 as is_bookmarked, COALESCE(p.is_watched, 0) as is_watched,
                   p.watched_at
            FROM user_video_progress p
            JOIN video_recommendations v ON p.video_id = v.id
            LEFT JOIN syllabus_topics t ON v.topic_id = t.id
            LEFT JOIN subjects s ON v.subject_id = s.id
            WHERE p.user_id = ? AND p.is_bookmarked = 1
            ORDER BY v.created_at DESC
        """
        with self._connection() as conn:
            cursor = conn.cursor()
            cursor.execute(query, (user_id,))
            return [dict(r) for r in cursor.fetchall()]

    # =========================================================================
    # Phase 5: Smart Quiz System, Topic Mastery & Study Planner
    # =========================================================================

    def create_quiz(self, quiz_data: Optional[Dict[str, Any]] = None, **kwargs) -> Dict[str, Any]:
        """Create a new quiz record and return full dict."""
        data = dict(quiz_data or {})
        data.update(kwargs)
        with self._connection() as conn:
            cursor = conn.cursor()
            cursor.execute("""
                INSERT INTO quizzes (
                    user_id, subject_id, topic_id, unit_id, title, quiz_type,
                    total_questions, time_limit_minutes, difficulty, language
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """, (
                data['user_id'],
                data['subject_id'],
                data.get('topic_id'),
                data.get('unit_id'),
                data.get('title', 'Practice Quiz').strip(),
                data.get('quiz_type', 'mcq'),
                data.get('total_questions', 5),
                data.get('time_limit_minutes', 10),
                data.get('difficulty', 'medium'),
                data.get('language', 'en')
            ))
            quiz_id = cursor.lastrowid
            conn.commit()
        return self.get_quiz_by_id(quiz_id, data['user_id'])

    def save_quiz_questions(self, quiz_id: int, questions_data: List[Dict[str, Any]]) -> int:
        """Batch insert questions for a quiz."""
        count = 0
        with self._connection() as conn:
            cursor = conn.cursor()
            for q in questions_data:
                opts = q.get('options_json') or q.get('options') or []
                opts_json = opts if isinstance(opts, str) else json.dumps(opts)
                cursor.execute("""
                    INSERT INTO quiz_questions (
                        quiz_id, topic_id, question_type, question_text,
                        option_a, option_b, option_c, option_d, options_json,
                        correct_answer, model_answer, evaluation_rubric,
                        explanation, difficulty, points
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """, (
                    quiz_id,
                    q.get('topic_id'),
                    q.get('question_type', 'mcq'),
                    q.get('question_text', '').strip(),
                    q.get('option_a'),
                    q.get('option_b'),
                    q.get('option_c'),
                    q.get('option_d'),
                    opts_json,
                    q.get('correct_answer'),
                    q.get('model_answer', ''),
                    q.get('evaluation_rubric', ''),
                    q.get('explanation', ''),
                    q.get('difficulty', 'medium'),
                    float(q.get('points') or 1.0)
                ))
                count += 1
            cursor.execute("UPDATE quizzes SET total_questions = ? WHERE id = ?", (count, quiz_id))
            conn.commit()
        return count

    def get_user_quizzes(self, user_id: int, subject_id: Optional[int] = None) -> List[Dict[str, Any]]:
        """List quizzes created for a user with subject & attempt stats."""
        query = """
            SELECT q.*, s.name as subject_name, s.code as subject_code,
                   t.title as topic_title,
                   COUNT(qa.id) as attempts_count,
                   MAX(qa.percentage) as best_percentage,
                   MAX(qa.attempted_at) as last_attempted_at
            FROM quizzes q
            JOIN subjects s ON q.subject_id = s.id
            LEFT JOIN syllabus_topics t ON q.topic_id = t.id
            LEFT JOIN quiz_attempts qa ON q.id = qa.quiz_id AND qa.user_id = q.user_id
            WHERE q.user_id = ?
        """
        params = [user_id]
        if subject_id:
            query += " AND q.subject_id = ?"
            params.append(subject_id)
        query += " GROUP BY q.id ORDER BY q.created_at DESC"
        with self._connection() as conn:
            cursor = conn.cursor()
            cursor.execute(query, params)
            return [dict(r) for r in cursor.fetchall()]

    def get_quiz_by_id(self, quiz_id: int, user_id: int) -> Optional[Dict[str, Any]]:
        """Get full quiz details including questions and answers (for evaluation)."""
        with self._connection() as conn:
            cursor = conn.cursor()
            cursor.execute("""
                SELECT q.*, s.name as subject_name, s.code as subject_code,
                       t.title as topic_title
                FROM quizzes q
                JOIN subjects s ON q.subject_id = s.id
                LEFT JOIN syllabus_topics t ON q.topic_id = t.id
                WHERE q.id = ? AND q.user_id = ?
            """, (quiz_id, user_id))
            quiz_row = cursor.fetchone()
            if not quiz_row:
                return None
            quiz_dict = dict(quiz_row)
            cursor.execute("""
                SELECT qq.*, t.title as topic_title
                FROM quiz_questions qq
                LEFT JOIN syllabus_topics t ON qq.topic_id = t.id
                WHERE qq.quiz_id = ?
                ORDER BY qq.id ASC
            """, (quiz_id,))
            quiz_dict['questions'] = [dict(r) for r in cursor.fetchall()]
            return quiz_dict

    def delete_quiz(self, quiz_id: int, user_id: int) -> bool:
        """Delete a quiz owned by the student."""
        with self._connection() as conn:
            cursor = conn.cursor()
            cursor.execute("DELETE FROM quizzes WHERE id = ? AND user_id = ?", (quiz_id, user_id))
            conn.commit()
            return cursor.rowcount > 0

    def create_quiz_attempt(self, attempt_data: Optional[Dict[str, Any]] = None, **kwargs) -> Dict[str, Any]:
        """Record a completed quiz attempt with score."""
        data = dict(attempt_data or {})
        data.update(kwargs)
        with self._connection() as conn:
            cursor = conn.cursor()
            cursor.execute("""
                INSERT INTO quiz_attempts (
                    quiz_id, user_id, score, total_possible, percentage, time_taken_seconds
                ) VALUES (?, ?, ?, ?, ?, ?)
            """, (
                data['quiz_id'],
                data['user_id'],
                data['score'],
                data['total_possible'],
                data['percentage'],
                data.get('time_taken_seconds', data.get('time_spent_seconds', 0))
            ))
            attempt_id = cursor.lastrowid
            conn.commit()
        return self.get_quiz_attempt_by_id(attempt_id, data['user_id'])

    def save_quiz_responses(self, attempt_id: int, responses: List[Dict[str, Any]]) -> int:
        """Save question-level responses for an attempt."""
        count = 0
        with self._connection() as conn:
            cursor = conn.cursor()
            for r in responses:
                cursor.execute("""
                    INSERT INTO quiz_responses (
                        attempt_id, question_id, response_type, selected_option,
                        text_response, self_rating, score_awarded, is_correct, feedback
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                """, (
                    attempt_id,
                    r['question_id'],
                    r.get('response_type', 'selection'),
                    r.get('selected_option'),
                    r.get('text_response'),
                    r.get('self_rating'),
                    r.get('score_awarded', 0.0),
                    1 if r.get('is_correct') else 0,
                    r.get('feedback', '')
                ))
                count += 1
            conn.commit()
        return count

    def get_quiz_attempt_by_id(self, attempt_id: int, user_id: int) -> Optional[Dict[str, Any]]:
        """Get summary of a quiz attempt."""
        with self._connection() as conn:
            cursor = conn.cursor()
            cursor.execute("""
                SELECT qa.*, q.title as quiz_title, q.quiz_type, q.subject_id,
                       s.name as subject_name, s.code as subject_code
                FROM quiz_attempts qa
                JOIN quizzes q ON qa.quiz_id = q.id
                JOIN subjects s ON q.subject_id = s.id
                WHERE qa.id = ? AND qa.user_id = ?
            """, (attempt_id, user_id))
            row = cursor.fetchone()
            return dict(row) if row else None

    def get_attempt_review(self, attempt_id: int, user_id: int) -> Optional[Dict[str, Any]]:
        """Retrieve attempt with full question review, student answers, and model explanations."""
        attempt = self.get_quiz_attempt_by_id(attempt_id, user_id)
        if not attempt:
            return None
        with self._connection() as conn:
            cursor = conn.cursor()
            cursor.execute("""
                SELECT qr.*, qq.question_text, qq.question_type, qq.option_a, qq.option_b,
                       qq.option_c, qq.option_d, qq.correct_answer, qq.model_answer,
                       qq.explanation, qq.difficulty, qq.topic_id,
                       t.title as topic_title
                FROM quiz_responses qr
                JOIN quiz_questions qq ON qr.question_id = qq.id
                LEFT JOIN syllabus_topics t ON qq.topic_id = t.id
                WHERE qr.attempt_id = ?
                ORDER BY qr.id ASC
            """, (attempt_id,))
            attempt['responses'] = [dict(r) for r in cursor.fetchall()]
            return attempt

    def get_user_quiz_attempts(self, user_id: int, quiz_id: Optional[int] = None, subject_id: Optional[int] = None, limit: int = 50) -> List[Dict[str, Any]]:
        """List quiz attempts for a student."""
        query = """
            SELECT qa.*, q.title as quiz_title, q.quiz_type, q.subject_id,
                   s.name as subject_name, s.code as subject_code,
                   (SELECT COUNT(*) FROM quiz_questions WHERE quiz_id = q.id) as question_count
            FROM quiz_attempts qa
            JOIN quizzes q ON qa.quiz_id = q.id
            JOIN subjects s ON q.subject_id = s.id
            WHERE qa.user_id = ?
        """
        params = [user_id]
        if quiz_id:
            query += " AND qa.quiz_id = ?"
            params.append(quiz_id)
        if subject_id:
            query += " AND q.subject_id = ?"
            params.append(subject_id)
        query += " ORDER BY qa.attempted_at DESC LIMIT ?"
        params.append(limit)
        with self._connection() as conn:
            cursor = conn.cursor()
            cursor.execute(query, params)
            return [dict(r) for r in cursor.fetchall()]

    def get_topic_mastery(self, user_id: int, topic_id: int) -> Optional[Dict[str, Any]]:
        """Fetch mastery record for a student and topic."""
        with self._connection() as conn:
            cursor = conn.cursor()
            cursor.execute("SELECT * FROM topic_mastery WHERE user_id = ? AND topic_id = ?", (user_id, topic_id))
            row = cursor.fetchone()
            return dict(row) if row else None

    def update_topic_mastery_record(
        self,
        user_id: int,
        subject_id: int,
        topic_id: int,
        mastery_score: float,
        is_weak: bool,
        weak_priority_score: float,
        result_score: Optional[float] = None,
        confidence_rating: Optional[int] = None
    ) -> Dict[str, Any]:
        """Update or insert topic mastery score and priority."""
        mastery_score = max(0.0, min(100.0, float(mastery_score)))
        if mastery_score >= 80:
            level = 'mastered'
        elif mastery_score >= 60:
            level = 'proficient'
        elif mastery_score >= 40:
            level = 'developing'
        else:
            level = 'novice'

        with self._connection() as conn:
            cursor = conn.cursor()
            cursor.execute("SELECT id, total_attempts FROM topic_mastery WHERE user_id = ? AND topic_id = ?", (user_id, topic_id))
            existing = cursor.fetchone()
            if existing:
                total_attempts = existing['total_attempts'] + 1
                cursor.execute("""
                    UPDATE topic_mastery
                    SET mastery_score = ?,
                        mastery_level = ?,
                        is_weak_topic = ?,
                        weak_priority_score = ?,
                        total_attempts = ?,
                        last_studied_at = CURRENT_TIMESTAMP,
                        updated_at = CURRENT_TIMESTAMP,
                        confidence_rating = COALESCE(?, confidence_rating)
                    WHERE id = ?
                """, (mastery_score, level, 1 if is_weak else 0, weak_priority_score, total_attempts, confidence_rating, existing['id']))
            else:
                cursor.execute("""
                    INSERT INTO topic_mastery (
                        user_id, subject_id, topic_id, mastery_score, mastery_level,
                        accuracy_rate, total_attempts, is_weak_topic, weak_priority_score,
                        last_studied_at, confidence_rating
                    ) VALUES (?, ?, ?, ?, ?, ?, 1, ?, ?, CURRENT_TIMESTAMP, ?)
                """, (
                    user_id, subject_id, topic_id, mastery_score, level,
                    mastery_score, 1 if is_weak else 0, weak_priority_score,
                    confidence_rating or 3
                ))
            conn.commit()
        return self.get_topic_mastery(user_id, topic_id)

    def get_user_subject_mastery(self, user_id: int, subject_id: Optional[int] = None) -> List[Dict[str, Any]]:
        """Get all assessed topics and their mastery scores for a student."""
        query = """
            SELECT tm.*, t.title as topic_title, t.difficulty_level,
                   u.unit_number, u.title as unit_title,
                   s.name as subject_name, s.code as subject_code
            FROM topic_mastery tm
            JOIN syllabus_topics t ON tm.topic_id = t.id
            JOIN syllabus_units u ON t.unit_id = u.id
            JOIN subjects s ON tm.subject_id = s.id
            WHERE tm.user_id = ?
        """
        params = [user_id]
        if subject_id:
            query += " AND tm.subject_id = ?"
            params.append(subject_id)
        query += " ORDER BY tm.mastery_score ASC"
        with self._connection() as conn:
            cursor = conn.cursor()
            cursor.execute(query, params)
            return [dict(r) for r in cursor.fetchall()]

    def get_weak_topics(self, user_id: int, subject_id: Optional[int] = None) -> List[Dict[str, Any]]:
        """Get weak topics sorted by priority score."""
        query = """
            SELECT tm.*, t.title as topic_title, t.difficulty_level,
                   u.unit_number, u.title as unit_title,
                   s.name as subject_name, s.code as subject_code,
                   ti.importance_score as importance_score,
                   ti.priority_level as priority_level
            FROM topic_mastery tm
            JOIN syllabus_topics t ON tm.topic_id = t.id
            JOIN syllabus_units u ON t.unit_id = u.id
            JOIN subjects s ON tm.subject_id = s.id
            LEFT JOIN topic_importance ti ON tm.topic_id = ti.topic_id
            WHERE tm.user_id = ? AND (tm.is_weak_topic = 1 OR tm.mastery_score < 60)
        """
        params = [user_id]
        if subject_id:
            query += " AND tm.subject_id = ?"
            params.append(subject_id)
        query += " ORDER BY tm.weak_priority_score DESC, tm.mastery_score ASC"
        with self._connection() as conn:
            cursor = conn.cursor()
            cursor.execute(query, params)
            return [dict(r) for r in cursor.fetchall()]

    def create_study_plan(self, plan_data: Dict[str, Any]) -> Dict[str, Any]:
        """Create a new study plan supporting single-subject and all-subjects comprehensive scopes."""
        with self._connection() as conn:
            cursor = conn.cursor()
            user_id = plan_data['user_id']
            subject_id = plan_data.get('subject_id')
            scope_type = plan_data.get('scope_type')

            if not scope_type:
                scope_type = 'all_subjects' if (subject_id is None or subject_id == 0 or subject_id == 'all') else 'single_subject'

            if scope_type == 'all_subjects':
                subject_id = None
                cursor.execute("""
                    UPDATE study_plans SET status = 'archived'
                    WHERE user_id = ? AND scope_type = 'all_subjects' AND status = 'active'
                """, (user_id,))
            else:
                subject_id = int(subject_id)
                cursor.execute("""
                    UPDATE study_plans SET status = 'archived'
                    WHERE user_id = ? AND subject_id = ? AND status = 'active'
                """, (user_id, subject_id))

            days_raw = plan_data.get('study_days_json', [])
            days_str = days_raw if isinstance(days_raw, str) else json.dumps(days_raw)
            plan_strategy = plan_data.get('plan_strategy', 'balanced')
            if plan_strategy not in ('balanced', 'spaced_repetition', 'exam_crunch'):
                plan_strategy = 'balanced'

            cursor.execute("""
                INSERT INTO study_plans (
                    user_id, subject_id, start_date, end_date, daily_target_hours,
                    status, title, exam_date, study_days_json, scope_type, plan_strategy
                ) VALUES (?, ?, ?, ?, ?, 'active', ?, ?, ?, ?, ?)
            """, (
                user_id,
                subject_id,
                plan_data['start_date'],
                plan_data['end_date'],
                plan_data.get('daily_target_hours', 2.0),
                plan_data.get('title', 'Exam Preparation Plan').strip(),
                plan_data.get('exam_date'),
                days_str,
                scope_type,
                plan_strategy
            ))
            plan_id = cursor.lastrowid
            conn.commit()

            cursor.execute("""
                SELECT sp.*, s.name as subject_name, s.code as subject_code
                FROM study_plans sp
                LEFT JOIN subjects s ON sp.subject_id = s.id
                WHERE sp.id = ?
            """, (plan_id,))
            row = cursor.fetchone()
            return dict(row) if row else None

    def get_active_study_plan(self, user_id: int, subject_id: Optional[int] = None) -> Optional[Dict[str, Any]]:
        """Get student's current active study plan."""
        query = """
            SELECT sp.*, s.name as subject_name, s.code as subject_code
            FROM study_plans sp
            LEFT JOIN subjects s ON sp.subject_id = s.id
            WHERE sp.user_id = ? AND sp.status = 'active'
        """
        params = [user_id]
        if subject_id:
            query += " AND sp.subject_id = ?"
            params.append(subject_id)
        query += " ORDER BY sp.created_at DESC LIMIT 1"
        with self._connection() as conn:
            cursor = conn.cursor()
            cursor.execute(query, params)
            row = cursor.fetchone()
            return dict(row) if row else None

    def get_study_plan_by_id(self, plan_id: int, user_id: Optional[int] = None) -> Optional[Dict[str, Any]]:
        """Retrieve a specific study plan by ID with optional user validation."""
        query = """
            SELECT sp.*, s.name as subject_name, s.code as subject_code
            FROM study_plans sp
            LEFT JOIN subjects s ON sp.subject_id = s.id
            WHERE sp.id = ?
        """
        params = [plan_id]
        if user_id is not None:
            query += " AND sp.user_id = ?"
            params.append(user_id)
        with self._connection() as conn:
            cursor = conn.cursor()
            cursor.execute(query, params)
            row = cursor.fetchone()
            return dict(row) if row else None

    def update_study_plan(self, plan_id: int, user_id: int, updates: Dict[str, Any]) -> bool:
        """Update study plan configuration fields."""
        allowed_fields = {'exam_date', 'end_date', 'daily_target_hours', 'plan_strategy', 'study_days_json', 'title', 'status'}
        filtered = {k: v for k, v in updates.items() if k in allowed_fields}
        if not filtered:
            return False

        set_clause = ", ".join(f"{k} = ?" for k in filtered.keys())
        params = []
        for v in filtered.values():
            if isinstance(v, (list, dict)):
                params.append(json.dumps(v))
            else:
                params.append(v)
        params.extend([plan_id, user_id])

        query = f"UPDATE study_plans SET {set_clause} WHERE id = ? AND user_id = ?"
        with self._connection() as conn:
            cursor = conn.cursor()
            cursor.execute(query, params)
            conn.commit()
            return cursor.rowcount > 0

    def get_user_study_plans(self, user_id: int) -> List[Dict[str, Any]]:
        """List all study plans created by student with progress stats."""
        query = """
            SELECT sp.*, s.name as subject_name, s.code as subject_code,
                   COUNT(st.id) as total_tasks,
                   SUM(CASE WHEN st.is_completed = 1 THEN 1 ELSE 0 END) as completed_tasks
            FROM study_plans sp
            LEFT JOIN subjects s ON sp.subject_id = s.id
            LEFT JOIN study_tasks st ON sp.id = st.plan_id
            WHERE sp.user_id = ?
            GROUP BY sp.id
            ORDER BY sp.created_at DESC
        """
        with self._connection() as conn:
            cursor = conn.cursor()
            cursor.execute(query, (user_id,))
            return [dict(r) for r in cursor.fetchall()]

    def save_study_tasks(self, plan_id: int, tasks: List[Dict[str, Any]]) -> int:
        """Save a batch of scheduled study tasks retaining actual subject association and interval day."""
        count = 0
        with self._connection() as conn:
            cursor = conn.cursor()
            for t in tasks:
                cursor.execute("""
                    INSERT INTO study_tasks (
                        plan_id, topic_id, subject_id, scheduled_date, task_type,
                        allocated_minutes, is_completed, title, notes, interval_day
                    ) VALUES (
                        ?, ?,
                        COALESCE(?, (SELECT u.subject_id FROM syllabus_topics top JOIN syllabus_units u ON top.unit_id = u.id WHERE top.id = ?)),
                        ?, ?, ?, ?, ?, ?, ?
                    )
                """, (
                    plan_id,
                    t['topic_id'],
                    t.get('subject_id'),
                    t['topic_id'],
                    t['scheduled_date'],
                    t.get('task_type', 'learn'),
                    t.get('allocated_minutes', 45),
                    1 if t.get('is_completed') else 0,
                    t.get('title', '').strip(),
                    t.get('notes', ''),
                    t.get('interval_day')
                ))
                count += 1
            conn.commit()
        return count

    def get_plan_tasks(self, plan_id: int, scheduled_date: Optional[str] = None) -> List[Dict[str, Any]]:
        """Retrieve tasks belonging to a study plan with subject, unit, and spaced repetition interval."""
        query = """
            SELECT st.*, st.allocated_minutes as estimated_minutes, st.allocated_minutes as duration_minutes,
                   COALESCE(st.subject_id, u.subject_id) as subject_id,
                   s.name as subject_name, s.code as subject_code,
                   t.title as topic_title, t.difficulty_level,
                   u.unit_number, u.title as unit_title
            FROM study_tasks st
            JOIN syllabus_topics t ON st.topic_id = t.id
            JOIN syllabus_units u ON t.unit_id = u.id
            LEFT JOIN subjects s ON COALESCE(st.subject_id, u.subject_id) = s.id
            WHERE st.plan_id = ?
        """
        params = [plan_id]
        if scheduled_date:
            query += " AND st.scheduled_date = ?"
            params.append(scheduled_date)
        query += " ORDER BY st.scheduled_date ASC, st.id ASC"
        with self._connection() as conn:
            cursor = conn.cursor()
            cursor.execute(query, params)
            return [dict(r) for r in cursor.fetchall()]

    def get_user_tasks(
        self,
        user_id: int,
        start_date: Optional[str] = None,
        end_date: Optional[str] = None,
        is_completed: Optional[int] = None,
        status: Optional[str] = None,
        **kwargs
    ) -> List[Dict[str, Any]]:
        """Retrieve scheduled study tasks across all active plans with preserved subject association."""
        query = """
            SELECT st.*, st.allocated_minutes as estimated_minutes, st.allocated_minutes as duration_minutes,
                   COALESCE(st.subject_id, u.subject_id, sp.subject_id) as subject_id,
                   sp.title as plan_title, sp.scope_type, sp.plan_strategy,
                   s.name as subject_name, s.code as subject_code,
                   t.title as topic_title, t.difficulty_level,
                   u.unit_number, u.title as unit_title
            FROM study_tasks st
            JOIN study_plans sp ON st.plan_id = sp.id
            JOIN syllabus_topics t ON st.topic_id = t.id
            JOIN syllabus_units u ON t.unit_id = u.id
            LEFT JOIN subjects s ON COALESCE(st.subject_id, u.subject_id, sp.subject_id) = s.id
            WHERE sp.user_id = ? AND sp.status = 'active'
        """
        params = [user_id]
        if status:
            if status == 'pending':
                is_completed = 0
            elif status == 'completed':
                is_completed = 1
            # If status == 'all', is_completed stays None
        if start_date:
            query += " AND st.scheduled_date >= ?"
            params.append(start_date)
        if end_date:
            query += " AND st.scheduled_date <= ?"
            params.append(end_date)
        if is_completed is not None:
            query += " AND st.is_completed = ?"
            params.append(is_completed)
        query += " ORDER BY st.scheduled_date ASC, st.id ASC"
        with self._connection() as conn:
            cursor = conn.cursor()
            cursor.execute(query, params)
            return [dict(r) for r in cursor.fetchall()]

    def update_study_task_status(self, task_id: int, user_id: int, is_completed: bool) -> bool:
        """Mark a study task complete or incomplete with ownership check."""
        with self._connection() as conn:
            cursor = conn.cursor()
            completed_str = "CURRENT_TIMESTAMP" if is_completed else "NULL"
            val = 1 if is_completed else 0
            cursor.execute(f"""
                UPDATE study_tasks
                SET is_completed = ?, completed_at = {completed_str}
                WHERE id = ? AND plan_id IN (SELECT id FROM study_plans WHERE user_id = ?)
            """, (val, task_id, user_id))
            conn.commit()
            return cursor.rowcount > 0

    def reschedule_study_task(self, task_id: int, user_id: int, new_date: str) -> bool:
        """Reschedule an uncompleted study task to a new date with ownership check. Completed tasks cannot be moved."""
        with self._connection() as conn:
            cursor = conn.cursor()
            cursor.execute("""
                UPDATE study_tasks
                SET scheduled_date = ?
                WHERE id = ? AND is_completed = 0
                  AND plan_id IN (SELECT id FROM study_plans WHERE user_id = ?)
            """, (new_date, task_id, user_id))
            conn.commit()
            return cursor.rowcount > 0

    def get_user_analytics_metrics(self, user_id: int, subject_id: Optional[int] = None) -> Dict[str, Any]:
        """Fetch consolidated student analytics metrics from genuine database records."""
        with self._connection() as conn:
            cursor = conn.cursor()
            cursor.execute("SELECT COUNT(*) as count, AVG(percentage) as avg_pct FROM quiz_attempts WHERE user_id = ?", (user_id,))
            q_row = cursor.fetchone()
            total_quizzes = q_row['count'] if q_row else 0
            avg_quiz_score = round(float(q_row['avg_pct']), 1) if q_row and q_row['avg_pct'] is not None else 0.0

            cursor.execute("SELECT COUNT(*) as count FROM topic_mastery WHERE user_id = ? AND mastery_score >= 80.0", (user_id,))
            mastered_topics = cursor.fetchone()['count']

            cursor.execute("SELECT COUNT(*) as count FROM topic_mastery WHERE user_id = ? AND (is_weak_topic = 1 OR mastery_score < 60.0)", (user_id,))
            weak_topics_count = cursor.fetchone()['count']

            cursor.execute("""
                SELECT COUNT(st.id) as total,
                       SUM(CASE WHEN st.is_completed = 1 THEN 1 ELSE 0 END) as completed
                FROM study_tasks st
                JOIN study_plans sp ON st.plan_id = sp.id
                WHERE sp.user_id = ?
            """, (user_id,))
            t_row = cursor.fetchone()
            total_tasks = t_row['total'] if t_row else 0
            completed_tasks = t_row['completed'] if t_row and t_row['completed'] is not None else 0
            task_completion_pct = round((completed_tasks / total_tasks * 100), 1) if total_tasks > 0 else 0.0

            cursor.execute("SELECT AVG(mastery_score) as avg_m FROM topic_mastery WHERE user_id = ?", (user_id,))
            avg_m_row = cursor.fetchone()['avg_m']
            avg_mastery = round(float(avg_m_row), 1) if avg_m_row is not None else 0.0

            return {
                "total_quizzes": total_quizzes,
                "avg_quiz_score": avg_quiz_score,
                "mastered_topics": mastered_topics,
                "weak_topics_count": weak_topics_count,
                "total_tasks": total_tasks,
                "completed_tasks": completed_tasks,
                "task_completion_pct": task_completion_pct,
                "average_mastery": avg_mastery,
                "has_data": (total_quizzes > 0 or total_tasks > 0 or avg_mastery > 0)
            }

    def get_quiz_score_trend(self, user_id: int, subject_id: Optional[int] = None, limit: int = 15) -> List[Dict[str, Any]]:
        """Get chronological quiz scores for trend visualization."""
        query = """
            SELECT qa.id, qa.score, qa.total_possible, qa.percentage, qa.time_taken_seconds,
                   qa.attempted_at, q.title as quiz_title, s.name as subject_name
            FROM quiz_attempts qa
            JOIN quizzes q ON qa.quiz_id = q.id
            JOIN subjects s ON q.subject_id = s.id
            WHERE qa.user_id = ?
        """
        params = [user_id]
        if subject_id:
            query += " AND q.subject_id = ?"
            params.append(subject_id)
        query += " ORDER BY qa.attempted_at ASC LIMIT ?"
        params.append(limit)
        with self._connection() as conn:
            cursor = conn.cursor()
            cursor.execute(query, params)
            return [dict(r) for r in cursor.fetchall()]

    def get_mastery_radar_data(self, user_id: int, subject_id: Optional[int] = None) -> Dict[str, Any]:
        """Get topic-wise or unit-wise mastery percentages for radar/bar charts."""
        with self._connection() as conn:
            cursor = conn.cursor()
            if subject_id:
                # 1. Subject-specific view: group by syllabus units of that subject
                cursor.execute("""
                    SELECT u.unit_number, u.title,
                           AVG(COALESCE(tm.mastery_score, 0)) as avg_mastery
                    FROM syllabus_units u
                    LEFT JOIN syllabus_topics t ON u.id = t.unit_id
                    LEFT JOIN topic_mastery tm ON t.id = tm.topic_id AND tm.user_id = ?
                    WHERE u.subject_id = ?
                    GROUP BY u.id
                    ORDER BY u.unit_number ASC
                """, (user_id, subject_id))
                rows = cursor.fetchall()
                if rows:
                    labels = [f"Unit {r['unit_number']}: {r['title'][:32]}" for r in rows]
                    scores = [round(float(r['avg_mastery']), 1) for r in rows]
                else:
                    cursor.execute("""
                        SELECT t.title as topic_title, tm.mastery_score
                        FROM topic_mastery tm
                        JOIN syllabus_topics t ON tm.topic_id = t.id
                        JOIN syllabus_units u ON t.unit_id = u.id
                        WHERE tm.user_id = ? AND u.subject_id = ?
                        ORDER BY tm.updated_at DESC LIMIT 8
                    """, (user_id, subject_id))
                    rows = cursor.fetchall()
                    labels = [r['topic_title'][:32] for r in rows]
                    scores = [round(float(r['mastery_score']), 1) for r in rows]
            else:
                # 2. All Subjects / Overall Curriculum Mastery Breakdown:
                # Group by enrolled subjects to provide a real multi-axis curriculum overview
                cursor.execute("""
                    SELECT s.id, s.name, s.code,
                           AVG(COALESCE(tm.mastery_score, 0)) as avg_mastery
                    FROM subjects s
                    LEFT JOIN syllabus_units u ON s.id = u.subject_id
                    LEFT JOIN syllabus_topics t ON u.id = t.unit_id
                    LEFT JOIN topic_mastery tm ON t.id = tm.topic_id AND tm.user_id = ?
                    WHERE s.user_id = ?
                    GROUP BY s.id
                    ORDER BY s.id ASC
                    LIMIT 8
                """, (user_id, user_id))
                subject_rows = cursor.fetchall()

                if len(subject_rows) >= 3:
                    labels = [r['name'][:30] for r in subject_rows]
                    scores = [round(float(r['avg_mastery']), 1) for r in subject_rows]
                else:
                    # If fewer than 3 subjects, check for syllabus units across subjects
                    cursor.execute("""
                        SELECT u.unit_number, u.title, s.name as subject_name,
                               AVG(COALESCE(tm.mastery_score, 0)) as avg_mastery
                        FROM syllabus_units u
                        JOIN subjects s ON u.subject_id = s.id
                        LEFT JOIN syllabus_topics t ON u.id = t.unit_id
                        LEFT JOIN topic_mastery tm ON t.id = tm.topic_id AND tm.user_id = ?
                        WHERE s.user_id = ?
                        GROUP BY u.id
                        ORDER BY s.id ASC, u.unit_number ASC
                        LIMIT 8
                    """, (user_id, user_id))
                    unit_rows = cursor.fetchall()
                    if len(unit_rows) >= 3:
                        labels = [f"Unit {r['unit_number']}: {r['title'][:28]}" for r in unit_rows]
                        scores = [round(float(r['avg_mastery']), 1) for r in unit_rows]
                    else:
                        # Fallback to direct assessed topics
                        cursor.execute("""
                            SELECT t.title as topic_title, tm.mastery_score
                            FROM topic_mastery tm
                            JOIN syllabus_topics t ON tm.topic_id = t.id
                            WHERE tm.user_id = ?
                            ORDER BY tm.updated_at DESC LIMIT 8
                        """, (user_id,))
                        rows = cursor.fetchall()
                        def _clean_chart_label(txt: str) -> str:
                            if not txt:
                                return "Topic"
                            c = re.sub(r'^[^\w]+', '', txt.strip())
                            c = re.sub(r'^[a-z0-9]+\)\.?\s*', '', c, flags=re.IGNORECASE).strip()
                            return c[:32] if c else txt[:32]
                        labels = [_clean_chart_label(r['topic_title']) for r in rows]
                        scores = [round(float(r['mastery_score']), 1) for r in rows]

            return {
                "labels": labels,
                "scores": scores,
                "has_data": len(scores) > 0
            }

    # =========================================================================
    # Phase 6: Adaptive Study Planner & Educational Videos
    # =========================================================================

    def get_missed_study_tasks(self, user_id: int, plan_id: Optional[int] = None) -> List[Dict[str, Any]]:
        """Retrieve overdue pending study tasks scheduled prior to today."""
        today_str = datetime.date.today().isoformat()
        query = """
            SELECT st.*, st.allocated_minutes as estimated_minutes, st.allocated_minutes as duration_minutes,
                   COALESCE(st.subject_id, u.subject_id, sp.subject_id) as subject_id,
                   s.name as subject_name, s.code as subject_code,
                   t.title as topic_title, t.difficulty_level,
                   u.unit_number, u.title as unit_title,
                   sp.title as plan_title
            FROM study_tasks st
            JOIN study_plans sp ON st.plan_id = sp.id
            JOIN syllabus_topics t ON st.topic_id = t.id
            JOIN syllabus_units u ON t.unit_id = u.id
            LEFT JOIN subjects s ON COALESCE(st.subject_id, u.subject_id, sp.subject_id) = s.id
            WHERE sp.user_id = ? AND sp.status = 'active'
              AND st.is_completed = 0
              AND st.scheduled_date < ?
        """
        params = [user_id, today_str]
        if plan_id:
            query += " AND sp.id = ?"
            params.append(plan_id)
        query += " ORDER BY st.scheduled_date ASC, st.id ASC"
        with self._connection() as conn:
            cursor = conn.cursor()
            cursor.execute(query, params)
            return [dict(r) for r in cursor.fetchall()]

    def rebalance_study_tasks(self, user_id: int, plan_id_or_updates: Any, task_reschedules: Optional[List[Any]] = None) -> int:
        """Batch update scheduled dates for rescheduled / caught-up tasks with user validation."""
        if task_reschedules is None:
            updates_list = plan_id_or_updates
            plan_id = None
        else:
            plan_id = plan_id_or_updates
            updates_list = task_reschedules

        count = 0
        with self._connection() as conn:
            cursor = conn.cursor()
            for item in updates_list:
                if isinstance(item, dict):
                    task_id = item.get('task_id')
                    new_date = item.get('new_date')
                elif isinstance(item, (list, tuple)):
                    task_id, new_date = item[0], item[1]
                else:
                    continue

                if plan_id:
                    cursor.execute("""
                        UPDATE study_tasks
                        SET scheduled_date = ?
                        WHERE id = ? AND plan_id = ? AND is_completed = 0
                          AND plan_id IN (SELECT id FROM study_plans WHERE user_id = ?)
                    """, (new_date, task_id, plan_id, user_id))
                else:
                    cursor.execute("""
                        UPDATE study_tasks
                        SET scheduled_date = ?
                        WHERE id = ? AND is_completed = 0
                          AND plan_id IN (SELECT id FROM study_plans WHERE user_id = ?)
                    """, (new_date, task_id, user_id))

                if cursor.rowcount > 0:
                    count += 1
            conn.commit()
        return count

    def delete_uncompleted_plan_tasks(self, plan_id: int, user_id: int) -> int:
        """Safely remove only uncompleted pending tasks during plan regeneration, strictly preserving completed tasks."""
        with self._connection() as conn:
            cursor = conn.cursor()
            cursor.execute("""
                DELETE FROM study_tasks
                WHERE plan_id = ? AND is_completed = 0
                  AND plan_id IN (SELECT id FROM study_plans WHERE user_id = ?)
            """, (plan_id, user_id))
            conn.commit()
            return cursor.rowcount

    def atomic_replace_plan_tasks(
        self,
        plan_id: int,
        user_id: int,
        plan_updates: Optional[Dict[str, Any]] = None,
        tasks_to_insert: Optional[List[Dict[str, Any]]] = None
    ) -> bool:
        """
        Atomically update study plan configuration, remove uncompleted pending tasks,
        and insert new replacement tasks within a single database transaction.
        Preserves all completed tasks and their original IDs.
        If any error occurs, rolls back all changes, leaving existing tasks and plan intact.
        """
        with self._connection() as conn:
            cursor = conn.cursor()
            try:
                # 1. Verify plan ownership
                cursor.execute("SELECT id FROM study_plans WHERE id = ? AND user_id = ?", (plan_id, user_id))
                if not cursor.fetchone():
                    raise PermissionError(f"Access denied or study plan {plan_id} does not exist for your account.")

                # 2. Update study plan configuration if provided
                if plan_updates:
                    allowed_fields = {'exam_date', 'end_date', 'daily_target_hours', 'plan_strategy', 'study_days_json', 'title', 'status'}
                    filtered = {k: v for k, v in plan_updates.items() if k in allowed_fields}
                    if filtered:
                        set_clause = ", ".join(f"{k} = ?" for k in filtered.keys())
                        params = []
                        for v in filtered.values():
                            if isinstance(v, (list, dict)):
                                params.append(json.dumps(v))
                            else:
                                params.append(v)
                        params.extend([plan_id, user_id])
                        cursor.execute(f"UPDATE study_plans SET {set_clause} WHERE id = ? AND user_id = ?", params)

                # 3. Delete ONLY uncompleted pending tasks belonging to this plan and user
                cursor.execute("""
                    DELETE FROM study_tasks
                    WHERE plan_id = ? AND is_completed = 0
                      AND plan_id IN (SELECT id FROM study_plans WHERE user_id = ?)
                """, (plan_id, user_id))

                # 4. Insert replacement tasks
                if tasks_to_insert:
                    for t in tasks_to_insert:
                        cursor.execute("""
                            INSERT INTO study_tasks (
                                plan_id, topic_id, subject_id, scheduled_date, task_type,
                                allocated_minutes, is_completed, title, notes, interval_day
                            ) VALUES (
                                ?, ?,
                                COALESCE(?, (SELECT u.subject_id FROM syllabus_topics top JOIN syllabus_units u ON top.unit_id = u.id WHERE top.id = ?)),
                                ?, ?, ?, ?, ?, ?, ?
                            )
                        """, (
                            plan_id,
                            t['topic_id'],
                            t.get('subject_id'),
                            t['topic_id'],
                            t['scheduled_date'],
                            t.get('task_type', 'learn'),
                            t.get('allocated_minutes', 45),
                            1 if t.get('is_completed') else 0,
                            t.get('title', '').strip(),
                            t.get('notes', ''),
                            t.get('interval_day')
                        ))

                conn.commit()
                return True
            except Exception:
                conn.rollback()
                raise

    def get_study_streak(self, user_id: int) -> Dict[str, Any]:
        """Calculate student active study streak (consecutive days of completed tasks or tests)."""
        with self._connection() as conn:
            cursor = conn.cursor()
            cursor.execute("""
                SELECT DISTINCT activity_date FROM (
                    SELECT DATE(completed_at) as activity_date
                    FROM study_tasks st
                    JOIN study_plans sp ON st.plan_id = sp.id
                    WHERE sp.user_id = ? AND st.is_completed = 1 AND st.completed_at IS NOT NULL
                    UNION
                    SELECT DATE(attempted_at) as activity_date
                    FROM quiz_attempts
                    WHERE user_id = ? AND attempted_at IS NOT NULL
                ) WHERE activity_date IS NOT NULL
                ORDER BY activity_date DESC
            """, (user_id, user_id))
            rows = cursor.fetchall()

        dates = []
        for r in rows:
            if r['activity_date']:
                try:
                    dates.append(datetime.datetime.strptime(r['activity_date'][:10], "%Y-%m-%d").date())
                except Exception:
                    pass

        if not dates:
            return {"current_streak": 0, "longest_streak": 0, "last_activity_date": None, "is_active_today": False}

        today = datetime.date.today()
        yesterday = today - datetime.timedelta(days=1)
        is_active_today = (dates[0] == today)

        # Check if current streak is alive (active today or yesterday)
        current_streak = 0
        if dates[0] == today or dates[0] == yesterday:
            current_streak = 1
            expected_prev = dates[0] - datetime.timedelta(days=1)
            for d in dates[1:]:
                if d == expected_prev:
                    current_streak += 1
                    expected_prev -= datetime.timedelta(days=1)
                elif d > expected_prev:
                    continue
                else:
                    break

        # Calculate longest streak across history
        sorted_dates = sorted(list(set(dates)))
        temp_streak = 1
        longest_streak = 1
        for i in range(1, len(sorted_dates)):
            if sorted_dates[i] == sorted_dates[i-1] + datetime.timedelta(days=1):
                temp_streak += 1
                longest_streak = max(longest_streak, temp_streak)
            else:
                temp_streak = 1

        return {
            "current_streak": current_streak,
            "longest_streak": longest_streak,
            "last_activity_date": dates[0].isoformat() if dates else None,
            "is_active_today": is_active_today
        }

    def get_study_hours_breakdown(self, user_id: int, days: int = 7) -> Dict[str, Any]:
        """Get daily planned vs completed study hours over recent days for Chart.js."""
        today = datetime.date.today()
        start_date = today - datetime.timedelta(days=days - 1)
        date_list = [start_date + datetime.timedelta(days=i) for i in range(days)]
        date_strs = [d.isoformat() for d in date_list]
        labels = [d.strftime("%a %d") for d in date_list]

        with self._connection() as conn:
            cursor = conn.cursor()
            cursor.execute("""
                SELECT st.scheduled_date,
                       SUM(st.allocated_minutes) as planned_mins,
                       SUM(CASE WHEN st.is_completed = 1 THEN st.allocated_minutes ELSE 0 END) as completed_mins
                FROM study_tasks st
                JOIN study_plans sp ON st.plan_id = sp.id
                WHERE sp.user_id = ? AND st.scheduled_date >= ? AND st.scheduled_date <= ?
                GROUP BY st.scheduled_date
            """, (user_id, date_strs[0], date_strs[-1]))
            rows = {r['scheduled_date']: r for r in cursor.fetchall()}

        planned_hours = []
        completed_hours = []
        for d_str in date_strs:
            row = rows.get(d_str)
            p_h = round((row['planned_mins'] / 60.0), 1) if row and row['planned_mins'] else 0.0
            c_h = round((row['completed_mins'] / 60.0), 1) if row and row['completed_mins'] else 0.0
            planned_hours.append(p_h)
            completed_hours.append(c_h)

        return {
            "labels": labels,
            "dates": date_strs,
            "planned_hours": planned_hours,
            "completed_hours": completed_hours,
            "total_planned": round(sum(planned_hours), 1),
            "total_completed": round(sum(completed_hours), 1)
        }

    def get_syllabus_completion_overview(self, user_id: int) -> List[Dict[str, Any]]:
        """Overview of syllabus completion and topic mastery per enrolled subject."""
        subjects = self.get_user_subjects(user_id)
        result = []
        with self._connection() as conn:
            cursor = conn.cursor()
            for s in subjects:
                s_id = s['id']
                cursor.execute("""
                    SELECT COUNT(t.id) as total_topics
                    FROM syllabus_topics t
                    JOIN syllabus_units u ON t.unit_id = u.id
                    WHERE u.subject_id = ?
                """, (s_id,))
                total_topics = cursor.fetchone()['total_topics']

                cursor.execute("""
                    SELECT COUNT(id) as assessed_topics,
                           AVG(mastery_score) as avg_mastery,
                           SUM(CASE WHEN mastery_score >= 80.0 THEN 1 ELSE 0 END) as mastered_count
                    FROM topic_mastery
                    WHERE user_id = ? AND subject_id = ?
                """, (user_id, s_id))
                m_row = cursor.fetchone()
                assessed = m_row['assessed_topics'] if m_row else 0
                mastered = m_row['mastered_count'] if m_row and m_row['mastered_count'] else 0
                avg_m = round(float(m_row['avg_mastery']), 1) if m_row and m_row['avg_mastery'] is not None else 0.0

                completion_pct = round((assessed / total_topics * 100), 1) if total_topics > 0 else 0.0

                result.append({
                    "subject_id": s_id,
                    "subject_name": s['name'],
                    "subject_code": s.get('code', ''),
                    "color_code": s.get('color_code', '#4F46E5'),
                    "total_topics": total_topics,
                    "assessed_topics": assessed,
                    "mastered_topics": mastered,
                    "average_mastery": avg_m,
                    "completion_percentage": completion_pct,
                    "completion_pct": completion_pct
                })
        return result

    def rate_video(self, user_id: int, video_id: int, rating: int) -> bool:
        """Set student rating (1-5 stars) on a video recommendation."""
        rating = max(1, min(5, int(rating)))
        with self._connection() as conn:
            cursor = conn.cursor()
            cursor.execute("""
                INSERT INTO user_video_progress (user_id, video_id, user_rating)
                VALUES (?, ?, ?)
                ON CONFLICT(user_id, video_id) DO UPDATE SET user_rating = excluded.user_rating
            """, (user_id, video_id, rating))
            conn.commit()
            return True
