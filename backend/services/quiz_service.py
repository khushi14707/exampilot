from typing import Dict, Any, List, Optional
from backend.adapters.database.base import BaseDatabaseAdapter
from backend.adapters.ai.base import BaseAIAdapter

class QuizService:
    """Service orchestrating quiz generation, taking, server-side evaluation, and review."""

    def __init__(self, db_adapter: BaseDatabaseAdapter, ai_adapter: BaseAIAdapter, mastery_service: Any = None):
        self.db = db_adapter
        self.ai = ai_adapter
        self.mastery = mastery_service

    def create_and_generate_quiz(
        self,
        user_id: int,
        options: Optional[Dict[str, Any]] = None,
        **kwargs
    ) -> Dict[str, Any]:
        """
        Synthesize and store a new assessment grounded in student's subject materials.
        """
        opts = dict(options or {})
        opts.update(kwargs)
        subject_id = opts.get('subject_id')
        if not subject_id or not self.db.validate_ownership(user_id, subject_id=int(subject_id)):
            raise PermissionError("Access denied: Subject does not belong to your account.")

        subject_id = int(subject_id)
        topic_id = int(opts['topic_id']) if opts.get('topic_id') else None
        unit_id = int(opts['unit_id']) if opts.get('unit_id') else None
        difficulty = opts.get('difficulty', 'medium')
        raw_quiz_type = opts.get('question_type') or opts.get('quiz_type', 'all')
        quiz_type = 'mixed' if raw_quiz_type in ('all', 'mixed') else raw_quiz_type
        num_questions = int(opts.get('num_questions', 5))
        language = opts.get('language', 'en')
        time_limit = int(opts.get('time_limit_mins') or opts.get('time_limit_minutes', 0))

        # Determine target concept / topic title
        topic_title = "General Subject Practice"
        if topic_id:
            top_rec = self.db.get_topic_by_id(topic_id)
            if top_rec:
                topic_title = top_rec['title']
        elif unit_id:
            units = self.db.get_subject_syllabus_tree(subject_id)
            match_u = next((u for u in units if u['id'] == unit_id), None)
            if match_u:
                topic_title = f"Unit {match_u['unit_number']}: {match_u['title']}"

        # Retrieve relevant context chunks
        chunks = self.db.get_user_document_chunks(user_id=user_id, subject_id=subject_id)
        retrieved_chunks = self.ai.retrieve_context(topic_title, chunks, top_k=4)

        # Generate questions
        questions = self.ai.generate_quiz_questions(
            topic_title=topic_title,
            context_chunks=retrieved_chunks,
            quiz_type=quiz_type,
            num_questions=num_questions,
            difficulty=difficulty,
            language=language
        )

        title = opts.get('title') or f"{topic_title} Diagnostic Quiz"

        # Save Quiz
        quiz_record = self.db.create_quiz({
            "user_id": user_id,
            "subject_id": subject_id,
            "topic_id": topic_id,
            "unit_id": unit_id,
            "title": title,
            "quiz_type": quiz_type,
            "total_questions": len(questions),
            "time_limit_minutes": time_limit,
            "difficulty": difficulty,
            "language": language
        })

        # Save Questions
        for q in questions:
            q['topic_id'] = topic_id
        self.db.save_quiz_questions(quiz_record['id'], questions)

        return self.db.get_quiz_by_id(quiz_record['id'], user_id)

    def get_quiz_for_taking(self, quiz_id: int, user_id: int) -> Optional[Dict[str, Any]]:
        """
        Retrieve quiz questions for a test session, strictly stripping correct answers.
        """
        return self.db.get_quiz_for_taking(quiz_id, user_id)

    def submit_quiz(
        self,
        quiz_id: int,
        user_id: int,
        submission: Any = None,
        responses: Any = None,
        time_spent_seconds: int = 0,
        **kwargs
    ) -> Dict[str, Any]:
        """
        Server-side validation and grading of quiz answers.
        Never trust client-side scoring.
        """
        quiz = self.db.get_quiz_by_id(quiz_id, user_id)
        if not quiz:
            raise PermissionError("Access denied or quiz does not exist.")

        if isinstance(submission, dict) and ('answers' in submission or 'responses' in submission):
            answers_map = submission.get('responses') or submission.get('answers') or {}
            time_taken = int(submission.get('time_spent_seconds') or submission.get('time_taken_seconds', time_spent_seconds))
        elif isinstance(submission, dict) and submission:
            answers_map = submission
            time_taken = time_spent_seconds
        else:
            answers_map = responses or {}
            time_taken = time_spent_seconds

        questions = quiz.get('questions', [])
        total_possible = sum(float(q.get('points') or 1.0) for q in questions) or float(len(questions))
        total_score = 0.0

        evaluated_responses: List[Dict[str, Any]] = []
        topic_scores: Dict[int, Dict[str, float]] = {}

        for q in questions:
            qid_str = str(q['id'])
            student_ans = answers_map.get(qid_str)
            q_type = q.get('question_type', 'mcq')
            correct_ans = q.get('correct_answer')
            model_ans = q.get('model_answer', '')
            rubric = q.get('evaluation_rubric', '')
            q_points = float(q.get('points') or 1.0)

            score_awarded = 0.0
            is_correct = False
            feedback = ""
            selected_option = None
            text_response = None
            self_rating = None

            if q_type in ('mcq', 'true_false'):
                selected_option = str(student_ans).strip() if student_ans else ""
                expected = str(correct_ans).strip() if correct_ans else ""
                if selected_option and (selected_option.lower() == expected.lower() or selected_option.upper().startswith(expected.upper()[:1])):
                    score_awarded = q_points
                    is_correct = True
                    feedback = "Correct! Well done."
                else:
                    score_awarded = 0.0
                    is_correct = False
                    feedback = f"Incorrect. Correct answer is {correct_ans}."

            elif q_type in ('short_answer', 'descriptive', 'numerical'):
                text_response = str(student_ans).strip() if student_ans else ""
                eval_res = self.ai.evaluate_short_answer(
                    question_text=q['question_text'],
                    student_answer=text_response,
                    model_answer=model_ans or correct_ans,
                    rubric=rubric,
                    language=quiz.get('language', 'en')
                )
                score_awarded = round(eval_res['score_awarded'] * q_points, 2)
                is_correct = eval_res['is_correct']
                feedback = eval_res['feedback']

            elif q_type == 'pyq_self_assessment':
                self_rating = str(student_ans).strip().lower() if student_ans else 'dont_know_it'
                if self_rating in ('know_it', 'strong'):
                    score_awarded = q_points
                    is_correct = True
                elif self_rating in ('partially_know_it', 'partial'):
                    score_awarded = q_points * 0.5
                    is_correct = False
                else:
                    score_awarded = 0.0
                    is_correct = False
                feedback = f"Self-assessment recorded as {self_rating.replace('_', ' ')}."

            total_score += score_awarded

            evaluated_responses.append({
                "question_id": q['id'],
                "response_type": "text" if q_type in ('short_answer', 'descriptive') else ("self_rating" if q_type == 'pyq_self_assessment' else "selection"),
                "selected_option": selected_option,
                "text_response": text_response,
                "self_rating": self_rating,
                "score_awarded": score_awarded,
                "is_correct": is_correct,
                "feedback": feedback,
                "topic_id": q.get('topic_id')
            })

            # Track by topic for mastery calculation
            t_id = q.get('topic_id') or quiz.get('topic_id')
            if t_id:
                if t_id not in topic_scores:
                    topic_scores[t_id] = {"score": 0.0, "total": 0.0}
                topic_scores[t_id]["score"] += score_awarded
                topic_scores[t_id]["total"] += q_points

        percentage = max(0.0, min(100.0, round((total_score / total_possible * 100), 1))) if total_possible > 0 else 0.0

        # Save Attempt Record
        attempt = self.db.create_quiz_attempt({
            "quiz_id": quiz_id,
            "user_id": user_id,
            "score": round(total_score, 2),
            "total_possible": round(total_possible, 2),
            "percentage": percentage,
            "time_taken_seconds": time_taken
        })

        # Save Responses
        self.db.save_quiz_responses(attempt['id'], evaluated_responses)

        # Trigger Topic Mastery Updates
        if self.mastery:
            for t_id, sc in topic_scores.items():
                if sc["total"] > 0:
                    topic_pct = max(0.0, min(100.0, round((sc["score"] / sc["total"] * 100), 1)))
                    self.mastery.update_mastery(
                        user_id=user_id,
                        subject_id=quiz['subject_id'],
                        topic_id=t_id,
                        assessed_result_pct=topic_pct
                    )

        return self.get_attempt_review(attempt['id'], user_id)

    def get_attempt_review(self, attempt_id: int, user_id: int) -> Optional[Dict[str, Any]]:
        """Retrieve attempt review with questions, student answers, and explanations."""
        return self.db.get_attempt_review(attempt_id, user_id)

    def get_user_quizzes(self, user_id: int, subject_id: Optional[int] = None) -> List[Dict[str, Any]]:
        """List quizzes created by a student."""
        return self.db.get_user_quizzes(user_id, subject_id)

    def get_user_quiz_attempts(
        self,
        user_id: int,
        quiz_id: Optional[int] = None,
        subject_id: Optional[int] = None,
        limit: Optional[int] = None
    ) -> List[Dict[str, Any]]:
        """List past test attempts."""
        attempts = self.db.get_user_quiz_attempts(user_id, quiz_id, subject_id)
        if limit and limit > 0:
            return attempts[:limit]
        return attempts

    def delete_quiz(self, quiz_id: int, user_id: int) -> bool:
        """Delete a quiz."""
        return self.db.delete_quiz(quiz_id, user_id)
