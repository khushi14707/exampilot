import json
from typing import List, Dict, Any, Optional
from backend.adapters.database.base import BaseDatabaseAdapter
from backend.adapters.ai.base import BaseAIAdapter

class NotesService:
    """
    Service orchestrating personalized study notes generation, visual diagram synthesis,
    and notes management (CRUD, version tracking, multi-tenant security).
    """

    def __init__(self, db_adapter: BaseDatabaseAdapter, ai_adapter: BaseAIAdapter):
        self.db = db_adapter
        self.ai = ai_adapter

    def generate_notes(
        self,
        user_id: int,
        subject_id: int,
        scope: str = 'topic',
        topic_id: Optional[int] = None,
        unit_id: Optional[int] = None,
        selected_topic_ids: Optional[List[int]] = None,
        source_filter: str = 'all',
        language: Optional[str] = None,
        notes_style: Optional[str] = None,
        learning_level: Optional[str] = None,
        include_diagram: bool = True
    ) -> Dict[str, Any]:
        """
        Synthesize personalized notes grounded in student's uploaded curriculum materials.
        Supports single topic, complete unit, or custom topic group.
        """
        # 1. Validate subject ownership
        if not self.db.validate_ownership(user_id, subject_id=subject_id):
            raise PermissionError("Access denied: Subject does not belong to your account.")

        user = self.db.get_user_by_id(user_id)
        if not user:
            raise ValueError(f"Student with ID {user_id} not found.")

        # 2. Resolve preferences (temporary overrides take precedence over profile defaults)
        resolved_lang = language or user.get('content_language') or 'en'
        resolved_style = notes_style or user.get('notes_style') or 'exam_oriented'
        resolved_level = learning_level or user.get('learning_level') or 'intermediate'
        edu_level = user.get('education_level', 'college')

        academic_meta = {
            "education_level": edu_level,
            "school_class": user.get('school_class', ''),
            "board": user.get('board', ''),
            "stream": user.get('stream', ''),
            "degree_course": user.get('degree_course', ''),
            "branch": user.get('branch', ''),
            "semester": user.get('semester', 1)
        }

        # 3. Determine scope, target title, and related Phase 3 context
        pyq_questions = []
        importance_info = None
        topic_record = None
        resolved_title = "Study Notes"

        if scope == 'topic' and topic_id:
            topic_record = self.db.get_topic_by_id(topic_id)
            if not topic_record:
                raise ValueError(f"Topic {topic_id} not found.")
            resolved_title = topic_record['title']

            # Related PYQ questions from Phase 3
            try:
                pyq_questions = self.db.get_topic_mapped_questions(topic_id, user_id)
            except Exception:
                pyq_questions = []

            # Topic importance score
            try:
                all_ti = self.db.get_subject_topic_importance(subject_id)
                for ti in all_ti:
                    if ti['topic_id'] == topic_id:
                        importance_info = ti
                        break
            except Exception:
                importance_info = None

        elif scope == 'unit' and unit_id:
            # Complete unit notes
            syllabus_tree = self.db.get_subject_syllabus_tree(subject_id)
            matching_unit = next((u for u in syllabus_tree if u['id'] == unit_id), None)
            if matching_unit:
                resolved_title = f"Unit {matching_unit['unit_number']}: {matching_unit['title']}"
                topics_in_unit = matching_unit.get('topics', [])
                academic_meta['unit_topics'] = [t['title'] for t in topics_in_unit]
            else:
                resolved_title = f"Unit {unit_id} Comprehensive Notes"

        elif scope == 'custom' and selected_topic_ids:
            # Custom topic group
            topic_titles = []
            for tid in selected_topic_ids:
                t = self.db.get_topic_by_id(tid)
                if t:
                    topic_titles.append(t['title'])
            resolved_title = " & ".join(topic_titles[:2]) if topic_titles else "Custom Selected Topics"
            academic_meta['custom_topics'] = topic_titles

        # 4. Retrieve student's document chunks
        all_chunks = self.db.get_user_document_chunks(user_id=user_id, subject_id=subject_id)

        # Apply source material filter if requested
        if source_filter and source_filter != 'all':
            valid_mats = self.db.get_user_study_materials(user_id, subject_id=subject_id, document_type=source_filter)
            valid_mat_ids = {m['id'] for m in valid_mats}
            relevant_corpus = [c for c in all_chunks if c.get('material_id') in valid_mat_ids]
        else:
            relevant_corpus = all_chunks

        # Semantic retrieval
        retrieved_chunks = self.ai.retrieve_context(resolved_title, relevant_corpus, top_k=6)

        # 5. Synthesize grounded personalized notes via LocalRAGAdapter
        generated = self.ai.generate_personalized_notes(
            topic_title=resolved_title,
            context_chunks=retrieved_chunks,
            notes_style=resolved_style,
            learning_level=resolved_level,
            language=resolved_lang,
            education_level=edu_level,
            academic_meta=academic_meta,
            pyq_questions=pyq_questions,
            importance_info=importance_info,
            include_diagram=include_diagram
        )

        return {
            "subject_id": subject_id,
            "topic_id": topic_id,
            "unit_id": unit_id,
            "scope": scope,
            "title": resolved_title,
            "content_markdown": generated['content_markdown'],
            "diagram_code": generated.get('diagram_code', ''),
            "citations": generated.get('citations', []),
            "has_grounding": generated.get('has_grounding', False),
            "language": resolved_lang,
            "notes_style": resolved_style,
            "learning_level": resolved_level,
            "education_level": edu_level,
            "pyq_questions_count": len(pyq_questions)
        }

    def save_note(self, user_id: int, note_data: Dict[str, Any]) -> Dict[str, Any]:
        """Save a generated or reviewed note to student's library with QA validation."""
        subject_id = note_data.get('subject_id')
        if not subject_id or not self.db.validate_ownership(user_id, subject_id=int(subject_id)):
            raise PermissionError("Access denied: Subject does not belong to your account.")

        title_raw = str(note_data.get('title', 'Study Notes')).strip() or 'Study Notes'
        content = note_data.get('content_markdown', '')
        
        # Enforce quality validation: ensure no raw unit dumps or placeholder Q&A
        if content and hasattr(self.ai, '_validate_and_sanitize_qa'):
            clean_concept = getattr(self.ai, '_clean_topic_concept', lambda t: t)(title_raw)
            content = self.ai._validate_and_sanitize_qa(content, clean_concept)

        payload = {
            "user_id": user_id,
            "subject_id": int(subject_id),
            "topic_id": int(note_data['topic_id']) if note_data.get('topic_id') else None,
            "unit_id": int(note_data['unit_id']) if note_data.get('unit_id') else None,
            "title": title_raw,
            "content_markdown": content,
            "format_type": note_data.get('format_type', 'summary'),
            "language": note_data.get('language', 'en'),
            "scope": note_data.get('scope', 'topic'),
            "notes_style": note_data.get('notes_style', 'exam_oriented'),
            "learning_level": note_data.get('learning_level', 'intermediate'),
            "sources_json": json.dumps(note_data.get('citations', [])),
            "diagram_code": note_data.get('diagram_code', ''),
            "version": 1
        }
        return self.db.save_user_note(payload)

    def get_user_notes(
        self,
        user_id: int,
        subject_id: Optional[int] = None,
        unit_id: Optional[int] = None,
        topic_id: Optional[int] = None,
        search: Optional[str] = None
    ) -> List[Dict[str, Any]]:
        """List student notes with optional filters."""
        return self.db.get_user_notes(
            user_id=user_id,
            subject_id=subject_id,
            unit_id=unit_id,
            topic_id=topic_id,
            search=search
        )

    def get_note_by_id(self, note_id: int, user_id: int) -> Optional[Dict[str, Any]]:
        """Retrieve a specific note verifying student ownership."""
        note = self.db.get_user_note_by_id(note_id, user_id)
        if note and note.get('sources_json'):
            try:
                note['citations'] = json.loads(note['sources_json'])
            except Exception:
                note['citations'] = []
        return note

    def update_note(self, note_id: int, user_id: int, updates: Dict[str, Any]) -> bool:
        """Update note content, title, or diagrams with ownership check."""
        existing = self.db.get_user_note_by_id(note_id, user_id)
        if not existing:
            raise PermissionError("Access denied: Note not found or belongs to another student.")
        return self.db.update_user_note(note_id, user_id, updates)

    def delete_note(self, note_id: int, user_id: int) -> bool:
        """Delete a saved note with ownership check."""
        existing = self.db.get_user_note_by_id(note_id, user_id)
        if not existing:
            raise PermissionError("Access denied: Note not found or belongs to another student.")
        return self.db.delete_user_note(note_id, user_id)

    def regenerate_note(
        self,
        note_id: int,
        user_id: int,
        options: Optional[Dict[str, Any]] = None
    ) -> Dict[str, Any]:
        """
        Regenerate an existing note while preserving prior content unless confirmed.
        Increments the version number upon saving.
        """
        note = self.get_note_by_id(note_id, user_id)
        if not note:
            raise PermissionError("Access denied: Note not found or belongs to another student.")

        opts = options or {}
        language = opts.get('language') or note.get('language')
        notes_style = opts.get('notes_style') or note.get('notes_style')
        learning_level = opts.get('learning_level') or note.get('learning_level')
        include_diagram = opts.get('include_diagram', True)

        new_data = self.generate_notes(
            user_id=user_id,
            subject_id=note['subject_id'],
            scope=note.get('scope', 'topic'),
            topic_id=note.get('topic_id'),
            unit_id=note.get('unit_id'),
            language=language,
            notes_style=notes_style,
            learning_level=learning_level,
            include_diagram=include_diagram
        )

        return new_data

    def regenerate_and_save_note(
        self,
        note_id: int,
        user_id: int,
        options: Optional[Dict[str, Any]] = None
    ) -> Dict[str, Any]:
        """
        Regenerate an existing note and commit updates directly, incrementing version.
        """
        new_data = self.regenerate_note(note_id, user_id, options)
        updates = {
            "title": new_data.get('title'),
            "content_markdown": new_data.get('content_markdown'),
            "diagram_code": new_data.get('diagram_code', ''),
            "language": new_data.get('language'),
            "notes_style": new_data.get('notes_style'),
            "learning_level": new_data.get('learning_level'),
            "sources_json": json.dumps(new_data.get('citations', []))
        }
        self.update_note(note_id, user_id, updates)
        return self.get_note_by_id(note_id, user_id)
