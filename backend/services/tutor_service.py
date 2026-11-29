import json
import re
from typing import Dict, Any, List, Optional
from backend.adapters.database.base import BaseDatabaseAdapter
from backend.adapters.ai.base import BaseAIAdapter
from backend.utils.validators import sanitize_text

def detect_explicit_language(text: str) -> Optional[str]:
    """
    Detect explicit response language instruction in user query.
    Highest priority in language determination.
    Returns: 'hinglish', 'hi', 'simple_en', 'en', or None.
    """
    if not text:
        return None
    
    lowered = text.lower()

    # 1. Check for Hinglish
    # Matches: "in hinglish", "hinglish mai", "hinglish me", "hinglish bhasha", "hinglish language", "hinglish explain"
    if re.search(r'\bhinglish\b', lowered):
        return 'hinglish'
    
    # 2. Check for Hindi
    # Matches: "in hindi", "hindi mai", "hindi me", "simple hindi", "saral hindi", "hindi bhasha", "shuddh hindi"
    # or Devanagari script characters
    if re.search(r'\b(simple\s+hindi|saral\s+hindi|shuddh\s+hindi|in\s+hindi|hindi\s+(?:me|mai|mein|language|bhasha))\b', lowered):
        return 'hi'
    if re.search(r'[\u0900-\u097F]', text) and not re.search(r'\bhinglish\b', lowered):
        return 'hi'
    if re.search(r'\bhindi\b', lowered) and not re.search(r'\benglish\b', lowered):
        return 'hi'

    # 3. Check for Simple English
    # Matches: "simple english", "easy english", "plain english", "in simple english"
    if re.search(r'\b(simple\s+english|easy\s+english|plain\s+english)\b', lowered):
        return 'simple_en'

    # 4. Check for Standard English
    # Matches: "in english", "english me", "english mai", "only english"
    if re.search(r'\b(in\s+english|english\s+(?:me|mai|mein|only|language)|only\s+in\s+english)\b', lowered):
        return 'en'

    return None

class TutorService:
    """Service layer managing multi-turn RAG AI Tutor conversations, context grounding, and citations."""

    def __init__(self, db_adapter: BaseDatabaseAdapter, ai_adapter: BaseAIAdapter):
        self.db = db_adapter
        self.ai = ai_adapter

    @staticmethod
    def detect_explicit_language(text: str) -> Optional[str]:
        return detect_explicit_language(text)

    def get_user_conversations(self, user_id: int, subject_id: Optional[int] = None) -> List[Dict[str, Any]]:
        return self.db.get_user_chat_conversations(user_id, subject_id)

    def get_conversation(self, conversation_id: int, user_id: int) -> Optional[Dict[str, Any]]:
        return self.db.get_chat_conversation_by_id(conversation_id, user_id)

    def create_conversation(self, user_id: int, title: str = "New Academic Session", subject_id: Optional[int] = None) -> Dict[str, Any]:
        clean_title = sanitize_text(title, 100) or "New Academic Session"
        if subject_id:
            subject = self.db.get_subject_by_id(subject_id, user_id)
            if not subject:
                subject_id = None
        return self.db.create_chat_conversation(user_id, clean_title, subject_id)

    def delete_conversation(self, conversation_id: int, user_id: int) -> bool:
        return self.db.delete_chat_conversation(conversation_id, user_id)

    def clear_conversation(self, conversation_id: int, user_id: int) -> bool:
        return self.db.clear_conversation_messages(conversation_id, user_id)

    def get_conversation_history(self, conversation_id: int, user_id: int) -> List[Dict[str, Any]]:
        messages = self.db.get_conversation_messages(conversation_id, user_id)
        # Parse sources_json
        for msg in messages:
            if msg.get('sources_json'):
                try:
                    msg['sources'] = json.loads(msg['sources_json'])
                except Exception:
                    msg['sources'] = []
            else:
                msg['sources'] = []
        return messages

    def ask_question(
        self,
        user_id: int,
        question: str,
        conversation_id: Optional[int] = None,
        subject_id: Optional[int] = None,
        language_override: Optional[str] = None
    ) -> Dict[str, Any]:
        """
        Execute RAG AI Tutor pipeline:
        1. Clean and validate query.
        2. Verify or create conversation session.
        3. Retrieve student's document chunks for subject.
        4. Rank relevant chunks using semantic / cosine similarity.
        5. Formulate grounded response with exact citations.
        6. Persist user and assistant messages in database.
        """
        clean_query = sanitize_text(question, 1000)
        if not clean_query:
            raise ValueError("Question cannot be empty.")

        # 1. Fetch Student Preferences
        user_data = self.db.get_user_by_id(user_id)
        if not user_data:
            raise PermissionError("User profile not found.")

        # Strict 3-Tier Language Priority System:
        # Tier 1 (Highest): Explicit language instruction inside the current question text
        # Tier 2: Selected Content Language passed via dropdown (language_override)
        # Tier 3 (Fallback): Saved profile preference in database (user_data['content_language'] or 'en')
        explicit_lang = self.detect_explicit_language(clean_query)
        if explicit_lang:
            lang = explicit_lang
        elif language_override:
            lang = language_override
        else:
            lang = user_data.get('content_language') or 'en'

        learning_level = user_data.get('learning_level', 'intermediate')
        notes_style = user_data.get('notes_style', 'exam_oriented')
        explanation_format = user_data.get('explanation_format', 'both')

        # 2. Manage Conversation Session
        if conversation_id:
            conv = self.db.get_chat_conversation_by_id(conversation_id, user_id)
            if not conv:
                raise PermissionError("Access denied: Conversation session does not exist or belongs to another student.")
            conv_id = conversation_id
            if not subject_id and conv.get('subject_id'):
                subject_id = conv['subject_id']
        else:
            title_snippet = clean_query[:35] + ("..." if len(clean_query) > 35 else "")
            new_conv = self.db.create_chat_conversation(user_id, title_snippet, subject_id)
            conv_id = new_conv['id']

        # 3. Record Student Message
        self.db.add_chat_message(
            conversation_id=conv_id,
            user_id=user_id,
            role="user",
            content=clean_query,
            sources_json="[]",
            content_language=lang
        )

        # 4. Retrieve Student's Document Chunks
        chunks = self.db.get_user_document_chunks(user_id=user_id, subject_id=subject_id)

        # 5. Semantic / TF-IDF Retrieval
        relevant_chunks = self.ai.retrieve_context(clean_query, chunks, top_k=4)

        # 6. Generate Grounded Academic Answer
        answer_data = self.ai.generate_answer(
            query=clean_query,
            context_chunks=relevant_chunks,
            language=lang,
            learning_level=learning_level,
            notes_style=notes_style,
            explanation_format=explanation_format
        )

        # 7. Record Assistant Response with Citations
        citations_json = json.dumps(answer_data.get('citations', []))
        assistant_msg = self.db.add_chat_message(
            conversation_id=conv_id,
            user_id=user_id,
            role="assistant",
            content=answer_data['answer'],
            sources_json=citations_json,
            content_language=lang
        )

        return {
            "conversation_id": conv_id,
            "message_id": assistant_msg['id'],
            "answer": answer_data['answer'],
            "citations": answer_data.get('citations', []),
            "has_grounding": answer_data.get('has_grounding', False),
            "content_language": lang,
            "website_language": "en"
        }
