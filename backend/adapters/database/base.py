from abc import ABC, abstractmethod
from typing import Optional, Dict, Any, List

class BaseDatabaseAdapter(ABC):
    """Abstract interface defining the persistence port for ExamPilot."""

    @abstractmethod
    def initialize_schema(self) -> None:
        """Create and bootstrap all schema tables, constraints, and initial migration markers."""
        pass

    @abstractmethod
    def create_user(self, user_data: Dict[str, Any]) -> Dict[str, Any]:
        """Insert a new user record and return created user data dictionary."""
        pass

    @abstractmethod
    def get_user_by_id(self, user_id: int) -> Optional[Dict[str, Any]]:
        """Retrieve a user by primary key ID."""
        pass

    @abstractmethod
    def get_user_by_email(self, email: str) -> Optional[Dict[str, Any]]:
        """Retrieve a user by unique email address."""
        pass

    @abstractmethod
    def update_user_preferences(self, user_id: int, preferences: Dict[str, Any]) -> bool:
        """Update learning preferences and profile options for a student."""
        pass

    @abstractmethod
    def get_dashboard_metrics(self, user_id: int) -> Dict[str, Any]:
        """Aggregate genuine student metrics from the database (zero fabricated numbers)."""
        pass

    @abstractmethod
    def validate_ownership(self, user_id: int, subject_id: Optional[int] = None, topic_id: Optional[int] = None) -> bool:
        """Strictly verify tenant boundary consistency across user, subject, and topic."""
        pass

    @abstractmethod
    def get_quiz_for_taking(self, quiz_id: int, user_id: int) -> Optional[Dict[str, Any]]:
        """Retrieve quiz questions with correct answers, model answers, and rubrics strictly stripped."""
        pass

    # --- Phase 2: Subject Management ---
    @abstractmethod
    def create_subject(self, user_id: int, name: str, code: str = '', description: str = '', target_score: int = 85, color_code: str = '#4F46E5') -> Dict[str, Any]:
        """Create a new subject for a student."""
        pass

    @abstractmethod
    def get_user_subjects(self, user_id: int) -> List[Dict[str, Any]]:
        """Retrieve all subjects belonging to a specific student."""
        pass

    @abstractmethod
    def get_subject_by_id(self, subject_id: int, user_id: int) -> Optional[Dict[str, Any]]:
        """Retrieve a specific subject verifying ownership."""
        pass

    @abstractmethod
    def delete_subject(self, subject_id: int, user_id: int) -> bool:
        """Delete a subject and all associated materials/chunks with ownership verification."""
        pass

    # --- Phase 2: Study Materials Management ---
    @abstractmethod
    def create_study_material(self, material_data: Dict[str, Any]) -> Dict[str, Any]:
        """Record an uploaded study material entry."""
        pass

    @abstractmethod
    def get_study_material_by_id(self, material_id: int, user_id: int) -> Optional[Dict[str, Any]]:
        """Retrieve a study material verifying student ownership."""
        pass

    @abstractmethod
    def find_study_material_by_hash(self, user_id: int, subject_id: int, file_hash: str) -> Optional[Dict[str, Any]]:
        """Find an existing study material with identical SHA-256 content hash for a user and subject."""
        pass

    @abstractmethod
    def get_user_study_materials(self, user_id: int, subject_id: Optional[int] = None, document_type: Optional[str] = None, search: Optional[str] = None) -> List[Dict[str, Any]]:
        """Retrieve study materials filtered by subject, document type, or search term."""
        pass

    @abstractmethod
    def update_study_material(self, material_id: int, updates: Dict[str, Any]) -> bool:
        """Update processing status, page count, chunk count, or error messages for a material."""
        pass

    @abstractmethod
    def delete_study_material(self, material_id: int, user_id: int) -> bool:
        """Delete a study material verifying student ownership."""
        pass

    # --- Phase 2: Document Chunks ---
    @abstractmethod
    def save_document_chunks(self, material_id: int, user_id: int, subject_id: int, chunks: List[Dict[str, Any]]) -> int:
        """Persist document chunks with page numbers and metadata."""
        pass

    @abstractmethod
    def get_user_document_chunks(self, user_id: int, subject_id: Optional[int] = None, material_id: Optional[int] = None) -> List[Dict[str, Any]]:
        """Retrieve document chunks belonging to a student for semantic search."""
        pass

    @abstractmethod
    def delete_chunks_by_material(self, material_id: int) -> bool:
        """Remove all chunks associated with a specific study material."""
        pass

    # --- Phase 2: AI Tutor Chat Conversations & Messages ---
    @abstractmethod
    def create_chat_conversation(self, user_id: int, title: str, subject_id: Optional[int] = None) -> Dict[str, Any]:
        """Create a new AI Tutor chat conversation session."""
        pass

    @abstractmethod
    def get_user_chat_conversations(self, user_id: int, subject_id: Optional[int] = None) -> List[Dict[str, Any]]:
        """Retrieve chat conversations for a student."""
        pass

    @abstractmethod
    def get_chat_conversation_by_id(self, conversation_id: int, user_id: int) -> Optional[Dict[str, Any]]:
        """Retrieve a conversation verifying student ownership."""
        pass

    @abstractmethod
    def delete_chat_conversation(self, conversation_id: int, user_id: int) -> bool:
        """Delete a chat conversation and all messages within it."""
        pass

    @abstractmethod
    def add_chat_message(self, conversation_id: int, user_id: int, role: str, content: str, sources_json: str = '[]', content_language: str = 'en') -> Dict[str, Any]:
        """Record a chat message from student or assistant with source references."""
        pass

    @abstractmethod
    def get_conversation_messages(self, conversation_id: int, user_id: int) -> List[Dict[str, Any]]:
        """Retrieve ordered chat messages for an authorized student session."""
        pass

    # --- Phase 3: Syllabus Hierarchy & PYQ Intelligence ---
    @abstractmethod
    def create_or_replace_syllabus_units(self, subject_id: int, units_data: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        """Save extracted syllabus units and topics, replacing prior entries for the subject."""
        pass

    @abstractmethod
    def get_subject_syllabus_tree(self, subject_id: int) -> List[Dict[str, Any]]:
        """Retrieve full hierarchical units and nested topics for a subject."""
        pass

    @abstractmethod
    def get_topic_by_id(self, topic_id: int) -> Optional[Dict[str, Any]]:
        """Retrieve a specific syllabus topic with unit details."""
        pass

    @abstractmethod
    def update_syllabus_topic(self, topic_id: int, updates: Dict[str, Any]) -> bool:
        """Update a syllabus topic's title, description, or importance."""
        pass

    @abstractmethod
    def create_or_replace_pyq_record(self, pyq_data: Dict[str, Any]) -> Dict[str, Any]:
        """Insert or update a PYQ document record."""
        pass

    @abstractmethod
    def save_pyq_questions(self, pyq_id: int, questions_data: List[Dict[str, Any]]) -> int:
        """Save extracted examination questions for a PYQ document."""
        pass

    @abstractmethod
    def get_subject_pyq_questions(self, subject_id: int, user_id: int) -> List[Dict[str, Any]]:
        """Retrieve all extracted PYQ questions for a student's subject."""
        pass

    @abstractmethod
    def get_topic_mapped_questions(self, topic_id: int, user_id: int) -> List[Dict[str, Any]]:
        """Retrieve questions mapped to a specific syllabus topic."""
        pass

    @abstractmethod
    def update_pyq_question_mapping(
        self,
        question_id: int,
        topic_id: Optional[int],
        secondary_topic_id: Optional[int] = None,
        confidence_score: float = 1.0,
        confidence_level: str = 'high',
        is_manual: bool = True
    ) -> bool:
        """Update question-to-topic mapping."""
        pass

    @abstractmethod
    def save_or_update_topic_importance(self, subject_id: int, importance_records: List[Dict[str, Any]]) -> bool:
        """Persist calculated empirical topic importance rankings for a subject."""
        pass

    @abstractmethod
    def get_subject_topic_importance(self, subject_id: int) -> List[Dict[str, Any]]:
        """Retrieve topic importance rankings for a subject."""
        pass

    @abstractmethod
    def clear_conversation_messages(self, conversation_id: int, user_id: int) -> bool:
        """Clear all messages from a conversation session."""
        pass

    # --- Phase 4: Personalised Notes & Video Learning ---
    @abstractmethod
    def save_user_note(self, note_data: Dict[str, Any]) -> Dict[str, Any]:
        """Insert or update a generated user note."""
        pass

    @abstractmethod
    def get_user_notes(
        self,
        user_id: int,
        subject_id: Optional[int] = None,
        unit_id: Optional[int] = None,
        topic_id: Optional[int] = None,
        search: Optional[str] = None
    ) -> List[Dict[str, Any]]:
        """Retrieve student notes with optional subject, unit, topic, or search filters."""
        pass

    @abstractmethod
    def get_user_note_by_id(self, note_id: int, user_id: int) -> Optional[Dict[str, Any]]:
        """Retrieve a specific user note verifying student ownership."""
        pass

    @abstractmethod
    def update_user_note(self, note_id: int, user_id: int, updates: Dict[str, Any]) -> bool:
        """Update an existing note's title, content, or metadata."""
        pass

    @abstractmethod
    def delete_user_note(self, note_id: int, user_id: int) -> bool:
        """Delete a user note verifying student ownership."""
        pass

    @abstractmethod
    def save_video_recommendation(self, video_data: Dict[str, Any]) -> Dict[str, Any]:
        """Save a curated or fetched video recommendation."""
        pass

    @abstractmethod
    def get_topic_videos(
        self,
        topic_id: int,
        user_id: Optional[int] = None,
        language: Optional[str] = None,
        duration_filter: Optional[str] = None,
        difficulty_filter: Optional[str] = None,
        sort_by: str = 'relevance'
    ) -> List[Dict[str, Any]]:
        """Retrieve videos recommended for a specific topic with optional student progress and filters."""
        pass

    @abstractmethod
    def get_subject_videos(
        self,
        subject_id: int,
        user_id: Optional[int] = None,
        language: Optional[str] = None,
        duration_filter: Optional[str] = None,
        difficulty_filter: Optional[str] = None,
        sort_by: str = 'relevance'
    ) -> List[Dict[str, Any]]:
        """Retrieve videos recommended for a subject with optional student progress and filters."""
        pass

    @abstractmethod
    def toggle_video_bookmark(self, user_id: int, video_id: int) -> bool:
        """Toggle bookmark state for a student on a video recommendation."""
        pass

    @abstractmethod
    def toggle_video_watched(self, user_id: int, video_id: int) -> bool:
        """Toggle watched status for a student on a video recommendation."""
        pass

    @abstractmethod
    def get_user_bookmarked_videos(self, user_id: int) -> List[Dict[str, Any]]:
        """Retrieve all videos bookmarked by a student."""
        pass

    # =========================================================================
    # Phase 5: Smart Quiz System, Topic Mastery & Study Planner
    # =========================================================================
    @abstractmethod
    def create_quiz(self, quiz_data: Dict[str, Any]) -> Dict[str, Any]:
        """Create a new quiz record."""
        pass

    @abstractmethod
    def save_quiz_questions(self, quiz_id: int, questions_data: List[Dict[str, Any]]) -> int:
        """Store questions generated for a quiz."""
        pass

    @abstractmethod
    def get_user_quizzes(self, user_id: int, subject_id: Optional[int] = None) -> List[Dict[str, Any]]:
        """List quizzes created for a user."""
        pass

    @abstractmethod
    def get_quiz_by_id(self, quiz_id: int, user_id: int) -> Optional[Dict[str, Any]]:
        """Get full quiz details including questions and answers."""
        pass

    @abstractmethod
    def delete_quiz(self, quiz_id: int, user_id: int) -> bool:
        """Delete a quiz owned by the student."""
        pass

    @abstractmethod
    def create_quiz_attempt(self, attempt_data: Dict[str, Any]) -> Dict[str, Any]:
        """Record a completed quiz attempt with score."""
        pass

    @abstractmethod
    def save_quiz_responses(self, attempt_id: int, responses: List[Dict[str, Any]]) -> int:
        """Save question-level responses for an attempt."""
        pass

    @abstractmethod
    def get_quiz_attempt_by_id(self, attempt_id: int, user_id: int) -> Optional[Dict[str, Any]]:
        """Get summary of a quiz attempt."""
        pass

    @abstractmethod
    def get_attempt_review(self, attempt_id: int, user_id: int) -> Optional[Dict[str, Any]]:
        """Retrieve attempt with full question review, student answers, and model explanations."""
        pass

    @abstractmethod
    def get_user_quiz_attempts(self, user_id: int, quiz_id: Optional[int] = None, subject_id: Optional[int] = None, limit: int = 50) -> List[Dict[str, Any]]:
        """List quiz attempts for a student."""
        pass

    @abstractmethod
    def get_topic_mastery(self, user_id: int, topic_id: int) -> Optional[Dict[str, Any]]:
        """Fetch mastery record for a student and topic."""
        pass

    @abstractmethod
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
        pass

    @abstractmethod
    def get_user_subject_mastery(self, user_id: int, subject_id: Optional[int] = None) -> List[Dict[str, Any]]:
        """Get all assessed topics and their mastery scores for a student."""
        pass

    @abstractmethod
    def get_weak_topics(self, user_id: int, subject_id: Optional[int] = None) -> List[Dict[str, Any]]:
        """Get weak topics sorted by priority score."""
        pass

    @abstractmethod
    def create_study_plan(self, plan_data: Dict[str, Any]) -> Dict[str, Any]:
        """Create a new study plan."""
        pass

    @abstractmethod
    def get_active_study_plan(self, user_id: int, subject_id: Optional[int] = None) -> Optional[Dict[str, Any]]:
        """Get student's current active study plan."""
        pass

    @abstractmethod
    def get_study_plan_by_id(self, plan_id: int, user_id: Optional[int] = None) -> Optional[Dict[str, Any]]:
        """Retrieve a specific study plan by ID with optional user validation."""
        pass

    @abstractmethod
    def update_study_plan(self, plan_id: int, user_id: int, updates: Dict[str, Any]) -> bool:
        """Update study plan configuration fields."""
        pass

    @abstractmethod
    def get_user_study_plans(self, user_id: int) -> List[Dict[str, Any]]:
        """List all study plans created by student."""
        pass

    @abstractmethod
    def save_study_tasks(self, plan_id: int, tasks: List[Dict[str, Any]]) -> int:
        """Save a batch of scheduled study tasks."""
        pass

    @abstractmethod
    def get_plan_tasks(self, plan_id: int, scheduled_date: Optional[str] = None) -> List[Dict[str, Any]]:
        """Retrieve tasks belonging to a study plan."""
        pass

    @abstractmethod
    def get_user_tasks(
        self,
        user_id: int,
        start_date: Optional[str] = None,
        end_date: Optional[str] = None,
        is_completed: Optional[int] = None
    ) -> List[Dict[str, Any]]:
        """Retrieve scheduled study tasks across all active plans."""
        pass

    @abstractmethod
    def update_study_task_status(self, task_id: int, user_id: int, is_completed: bool) -> bool:
        """Mark a study task complete or incomplete."""
        pass

    @abstractmethod
    def reschedule_study_task(self, task_id: int, user_id: int, new_date: str) -> bool:
        """Reschedule a study task to a new date."""
        pass

    @abstractmethod
    def get_user_analytics_metrics(self, user_id: int, subject_id: Optional[int] = None) -> Dict[str, Any]:
        """Fetch consolidated student analytics metrics."""
        pass

    @abstractmethod
    def get_quiz_score_trend(self, user_id: int, subject_id: Optional[int] = None, limit: int = 15) -> List[Dict[str, Any]]:
        """Get chronological quiz scores for trend visualization."""
        pass

    @abstractmethod
    def get_mastery_radar_data(self, user_id: int, subject_id: Optional[int] = None) -> Dict[str, Any]:
        """Get topic-wise or unit-wise mastery percentages for radar/bar charts."""
        pass

    # --- Phase 6: Adaptive Study Planner & Educational Videos ---
    @abstractmethod
    def get_missed_study_tasks(self, user_id: int, plan_id: Optional[int] = None) -> List[Dict[str, Any]]:
        """Retrieve overdue pending study tasks scheduled prior to today."""
        pass

    @abstractmethod
    def rebalance_study_tasks(self, user_id: int, plan_id_or_updates: Any, task_reschedules: Optional[List[Any]] = None) -> int:
        """Batch update scheduled dates for rescheduled/caught-up tasks with user validation."""
        pass

    @abstractmethod
    def delete_uncompleted_plan_tasks(self, plan_id: int, user_id: int) -> int:
        """Safely remove only uncompleted pending tasks during plan regeneration, strictly preserving completed tasks."""
        pass

    @abstractmethod
    def atomic_replace_plan_tasks(
        self,
        plan_id: int,
        user_id: int,
        plan_updates: Optional[Dict[str, Any]] = None,
        tasks_to_insert: Optional[List[Dict[str, Any]]] = None
    ) -> bool:
        """Atomically update plan config, delete uncompleted tasks, and insert new tasks in a single transaction."""
        pass

    @abstractmethod
    def get_study_streak(self, user_id: int) -> Dict[str, Any]:
        """Calculate student active study streak (consecutive days of completed tasks or tests)."""
        pass

    @abstractmethod
    def get_study_hours_breakdown(self, user_id: int, days: int = 7) -> Dict[str, Any]:
        """Get daily planned vs completed study hours for Chart.js bar graphs."""
        pass

    @abstractmethod
    def get_syllabus_completion_overview(self, user_id: int) -> List[Dict[str, Any]]:
        """Overview of syllabus completion and topic mastery per enrolled subject."""
        pass

    @abstractmethod
    def rate_video(self, user_id: int, video_id: int, rating: int) -> bool:
        """Record student rating (1-5 stars) on a video recommendation."""
        pass
