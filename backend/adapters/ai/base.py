from abc import ABC, abstractmethod
from typing import List, Dict, Any

class BaseAIAdapter(ABC):
    """Abstract interface defining the AI & Cognitive Learning port for ExamPilot."""

    @abstractmethod
    def generate_embeddings(self, texts: List[str]) -> List[List[float]]:
        """Compute vector embeddings for text passages."""
        pass

    @abstractmethod
    def retrieve_context(self, query: str, chunks: List[Dict[str, Any]], top_k: int = 5) -> List[Dict[str, Any]]:
        """Retrieve most relevant context chunks using vector similarity or TF-IDF."""
        pass

    @abstractmethod
    def generate_answer(self, query: str, context_chunks: List[Dict[str, Any]], language: str = 'en') -> Dict[str, Any]:
        """Synthesize a grounded answer citing exact source pages."""
        pass

    @abstractmethod
    def generate_notes(self, topic_title: str, context_chunks: List[Dict[str, Any]], notes_style: str = 'exam_oriented', language: str = 'en') -> str:
        """Synthesize structured study notes."""
        pass

    @abstractmethod
    def generate_personalized_notes(
        self,
        topic_title: str,
        context_chunks: List[Dict[str, Any]],
        notes_style: str = 'exam_oriented',
        learning_level: str = 'intermediate',
        language: str = 'en',
        education_level: str = 'college',
        academic_meta: Any = None,
        pyq_questions: Any = None,
        importance_info: Any = None,
        include_diagram: bool = True
    ) -> Dict[str, Any]:
        """Synthesize comprehensive personalized study notes."""
        pass

    @abstractmethod
    def generate_visual_diagram(
        self,
        topic_title: str,
        context_chunks: Any = None,
        diagram_type: str = 'flowchart',
        language: str = 'en'
    ) -> Dict[str, Any]:
        """Generate standalone visual diagram and explanatory breakdown."""
        pass

    @abstractmethod
    def generate_quiz_questions(
        self,
        topic_title: str,
        context_chunks: List[Dict[str, Any]],
        quiz_type: str = 'mcq',
        num_questions: int = 5,
        difficulty: str = 'medium',
        language: str = 'en',
        pyq_questions: Any = None
    ) -> List[Dict[str, Any]]:
        """Synthesize relevant grounded quiz questions with options, answers, and explanations."""
        pass

    @abstractmethod
    def evaluate_short_answer(
        self,
        question_text: str,
        student_answer: str,
        model_answer: str,
        rubric: str = '',
        language: str = 'en'
    ) -> Dict[str, Any]:
        """Evaluate a student's short or descriptive answer against model answer and rubric."""
        pass
