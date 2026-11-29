import re
from typing import Dict, Any, List, Optional, Tuple
from backend.adapters.database.base import BaseDatabaseAdapter
from backend.adapters.ai.base import BaseAIAdapter

# Configurable Confidence Thresholds
CONFIDENCE_HIGH_THRESHOLD = 0.40
CONFIDENCE_MEDIUM_THRESHOLD = 0.22

# Configurable Topic Importance Category Thresholds
CATEGORY_VERY_IMPORTANT_THRESHOLD = 75.0
CATEGORY_IMPORTANT_THRESHOLD = 50.0
CATEGORY_MODERATE_THRESHOLD = 25.0

class PYQService:
    """Service layer managing PYQ parsing, question extraction, semantic topic mapping, and topic importance scoring."""

    def __init__(self, db_adapter: BaseDatabaseAdapter, ai_adapter: Optional[BaseAIAdapter] = None, storage_adapter=None):
        self.db = db_adapter
        self.ai = ai_adapter
        self.storage = storage_adapter

    def extract_questions_from_pyq(self, material_id: int, user_id: int) -> Dict[str, Any]:
        """
        Extract individual questions, marks, and year from an uploaded PYQ document.
        Idempotent: removes prior questions for this material before saving new ones.
        """
        material = self.db.get_study_material_by_id(material_id, user_id)
        if not material:
            raise PermissionError("Access denied: Material does not belong to your account.")

        subject_id = material['subject_id']

        # 1. Fetch chunks with page numbers
        chunks = self.db.get_user_document_chunks(user_id, material_id=material_id)
        
        # 2. Extract examination year and term from title, academic_year, or content
        exam_year, exam_term = self._detect_exam_year_and_term(material, chunks)

        # 3. Create or update parent PYQ record
        pyq_record = self.db.create_or_replace_pyq_record({
            "user_id": user_id,
            "subject_id": subject_id,
            "material_id": material_id,
            "year": int(exam_year) if str(exam_year).isdigit() else 0,
            "exam_term": exam_term,
            "filename": material.get('filename', ''),
            "storage_path": material.get('storage_path', ''),
            "title": material.get('title') or material.get('original_name'),
            "processed_status": "completed"
        })
        pyq_id = pyq_record['id']

        # 4. Parse question items across chunks/pages
        questions = self._parse_questions_from_chunks(chunks, material_id, exam_year)

        # 5. Save questions idempotently
        saved_count = self.db.save_pyq_questions(pyq_id, questions)

        # 6. Run automatic topic mapping
        mapping_res = self.map_questions_to_topics(subject_id, user_id)

        # 7. Recalculate topic importance scores
        self.calculate_topic_importance(subject_id, user_id)

        return {
            "success": True,
            "pyq_id": pyq_id,
            "material_id": material_id,
            "subject_id": subject_id,
            "year": exam_year,
            "exam_year": exam_year,
            "exam_term": exam_term,
            "questions_count": saved_count,
            "total_questions": saved_count,
            "mapped_count": mapping_res.get('mapped_count', 0),
            "unmapped_count": mapping_res.get('unmapped_count', 0)
        }

    def _detect_exam_year_and_term(self, material: Dict[str, Any], chunks: List[Dict[str, Any]]) -> Tuple[str, str]:
        """Detect academic examination year and term (Final/Midterm/Supplementary/Unit Test)."""
        # Check academic_year field
        raw_year = str(material.get('academic_year') or '').strip()
        year_m = re.search(r'(?:19\d{2}|20\d{2})', raw_year)
        if year_m:
            detected_year = year_m.group(0)
        else:
            # Check title
            title_m = re.search(r'(?:19\d{2}|20\d{2})', material.get('title', '') + ' ' + material.get('original_name', ''))
            if title_m:
                detected_year = title_m.group(0)
            else:
                # Check first page content
                first_page_text = " ".join(c.get('content', '') for c in chunks[:3])
                content_m = re.search(r'(?:19\d{2}|20\d{2})', first_page_text)
                detected_year = content_m.group(0) if content_m else "Unknown"

        # Detect Exam Term
        full_text = (material.get('title', '') + " " + " ".join(c.get('content', '') for c in chunks[:2])).lower()
        if 'midterm' in full_text or 'mid term' in full_text or 'internal' in full_text:
            exam_term = 'Midterm'
        elif 'suppl' in full_text or 'backlog' in full_text:
            exam_term = 'Supplementary'
        elif 'unit test' in full_text:
            exam_term = 'Unit Test'
        else:
            exam_term = 'Final'

        return detected_year, exam_term

    def _parse_questions_from_chunks(self, chunks: List[Dict[str, Any]], material_id: int, exam_year: str) -> List[Dict[str, Any]]:
        """Parse structured questions, subparts, marks, and sections from text chunks."""
        questions: List[Dict[str, Any]] = []
        current_section = "Main"

        # Regex for Question numbers: "Q.1", "Q1", "1.", "1 (a)", "Question 3:", "1)"
        q_start_regex = re.compile(
            r'^(?:q(?:uestion)?\.?\s*([0-9]{1,2}(?:\s*[\(\.][a-z0-9][\)]?)?)|([0-9]{1,2})\.|\(([0-9]{1,2})\))\s*(.*)$',
            re.IGNORECASE
        )

        # Regex for Sections: "Section A", "Part B", "Group C"
        section_regex = re.compile(r'^(?:section|part|group)\s*[-:]?\s*([a-e1-4])\b', re.IGNORECASE)

        for chunk in chunks:
            page_num = chunk.get('page_number', 1)
            content = chunk.get('content', '')
            lines = [l.strip() for l in content.split('\n') if l.strip()]

            current_q_num = None
            current_q_lines = []
            current_marks = 0

            for line in lines:
                # Check for Section header
                sec_m = section_regex.search(line)
                if sec_m:
                    current_section = f"Section {sec_m.group(1).upper()}"
                    continue

                # Check for new Question start
                qm = q_start_regex.match(line)
                if qm:
                    # Save prior question if accumulated
                    if current_q_num and current_q_lines:
                        q_text = " ".join(current_q_lines).strip()
                        if len(q_text) > 10:
                            q_type = self._classify_question_type(q_text)
                            questions.append({
                                "material_id": material_id,
                                "question_number": current_q_num,
                                "question_text": q_text,
                                "marks": current_marks,
                                "academic_year": exam_year,
                                "section": current_section,
                                "page_number": page_num,
                                "question_type": q_type,
                                "confidence_score": 0.0,
                                "confidence_level": "unmapped",
                                "topic_id": None,
                                "secondary_topic_id": None,
                                "is_manually_mapped": 0
                            })

                    # Start new question
                    num_part = qm.group(1) or qm.group(2) or qm.group(3) or str(len(questions) + 1)
                    current_q_num = f"Q{num_part.strip()}"
                    text_remainder = qm.group(4) if len(qm.groups()) >= 4 else ""
                    
                    # Extract marks
                    detected_marks, clean_line = self._extract_marks(text_remainder or line)
                    current_marks = detected_marks
                    current_q_lines = [clean_line] if clean_line else []
                else:
                    if current_q_num is not None:
                        # Extract marks if on subsequent line
                        line_marks, clean_subline = self._extract_marks(line)
                        if line_marks > 0 and current_marks == 0:
                            current_marks = line_marks
                        current_q_lines.append(clean_subline)

            # Flush last question of chunk
            if current_q_num and current_q_lines:
                q_text = " ".join(current_q_lines).strip()
                if len(q_text) > 10:
                    q_type = self._classify_question_type(q_text)
                    questions.append({
                        "material_id": material_id,
                        "question_number": current_q_num,
                        "question_text": q_text,
                        "marks": current_marks,
                        "academic_year": exam_year,
                        "section": current_section,
                        "page_number": page_num,
                        "question_type": q_type,
                        "confidence_score": 0.0,
                        "confidence_level": "unmapped",
                        "topic_id": None,
                        "secondary_topic_id": None,
                        "is_manually_mapped": 0
                    })

        # Fallback: if no question numbers detected (e.g. single long paper), split by paragraphs
        if not questions and chunks:
            for idx, c in enumerate(chunks, start=1):
                raw_text = c.get('content', '').strip()
                if len(raw_text) > 25:
                    marks, clean_t = self._extract_marks(raw_text)
                    questions.append({
                        "material_id": material_id,
                        "question_number": f"Q{idx}",
                        "question_text": clean_t[:300],
                        "marks": marks,
                        "academic_year": exam_year,
                        "section": "Main",
                        "page_number": c.get('page_number', 1),
                        "question_type": self._classify_question_type(clean_t),
                        "confidence_score": 0.0,
                        "confidence_level": "unmapped",
                        "topic_id": None,
                        "secondary_topic_id": None,
                        "is_manually_mapped": 0
                    })

        return questions

    def _extract_marks(self, line: str) -> Tuple[int, str]:
        """Extract marks in formats [5 marks], (10), 5M, 2 Marks and return clean text."""
        # e.g. [5 Marks], (10 marks), [10], (5), 4 Marks
        marks_m = re.search(r'(?:\[\s*(\d{1,2})\s*(?:marks?|m)?\s*\]|\(\s*(\d{1,2})\s*(?:marks?|m)?\s*\)|(?:\b|^)(\d{1,2})\s*marks?\b)', line, re.IGNORECASE)
        marks = 0
        clean_line = line
        if marks_m:
            val = marks_m.group(1) or marks_m.group(2) or marks_m.group(3)
            if val and val.isdigit():
                marks = int(val)
                # Remove the marks notation from question text
                clean_line = line[:marks_m.start()] + line[marks_m.end():]
        return marks, clean_line.strip()

    def _classify_question_type(self, text: str) -> str:
        """Classify question into mcq, numerical, or theory."""
        lowered = text.lower()
        if re.search(r'\([a-d]\)|\boption\b', lowered):
            return 'mcq'
        if any(w in lowered for w in ['calculate', 'derive', 'find the value', 'solve for', 'compute', 'numerical']):
            return 'numerical'
        return 'theory'

    def map_questions_to_topics(self, subject_id: int, user_id: int, question_ids: Optional[List[int]] = None) -> Dict[str, Any]:
        """
        Map extracted PYQ questions to syllabus topics using semantic similarity & cosine distance.
        Assigns confidence level: high, medium, low, or unmapped.
        """
        if not self.db.validate_ownership(user_id, subject_id=subject_id):
            raise PermissionError("Access denied: Subject does not belong to your account.")

        # 1. Fetch syllabus topics
        units = self.db.get_subject_syllabus_tree(subject_id)
        all_topics: List[Dict[str, Any]] = []
        for u in units:
            for t in u.get('topics', []):
                all_topics.append({
                    "id": t['id'],
                    "title": t['title'],
                    "description": t.get('description', ''),
                    "unit_title": u['title'],
                    "unit_number": u['unit_number'],
                    "search_text": f"{u['title']} {t['title']} {t.get('description', '')}"
                })

        if not all_topics:
            return {"mapped_count": 0, "unmapped_count": 0, "message": "No syllabus topics found to map questions against."}

        # 2. Fetch subject PYQ questions
        questions = self.db.get_subject_pyq_questions(subject_id, user_id)
        if question_ids:
            questions = [q for q in questions if q['id'] in question_ids]

        mapped_count = 0
        unmapped_count = 0

        # Topic representation corpus for TF-IDF / Cosine Similarity
        topic_corpus = [t['search_text'] for t in all_topics]

        for q in questions:
            # Skip if student already manually mapped this question
            if q.get('is_manually_mapped') == 1 and q.get('topic_id'):
                mapped_count += 1
                continue

            q_text = q['question_text']
            best_topic_id, best_score, sec_topic_id = self._match_question_to_topics(q_text, all_topics, topic_corpus)

            # Assign confidence tier
            if best_score >= CONFIDENCE_HIGH_THRESHOLD:
                conf_level = 'high'
            elif best_score >= CONFIDENCE_MEDIUM_THRESHOLD:
                conf_level = 'medium'
            elif best_score > 0.10:
                conf_level = 'low'
            else:
                conf_level = 'unmapped'
                best_topic_id = None
                sec_topic_id = None

            self.db.update_pyq_question_mapping(
                question_id=q['id'],
                topic_id=best_topic_id,
                secondary_topic_id=sec_topic_id,
                confidence_score=round(float(best_score), 4),
                confidence_level=conf_level,
                is_manual=False
            )

            if best_topic_id is not None:
                mapped_count += 1
            else:
                unmapped_count += 1

        return {
            "mapped_count": mapped_count,
            "unmapped_count": unmapped_count,
            "total_questions": len(questions)
        }

    def _match_question_to_topics(
        self,
        query: str,
        topics: List[Dict[str, Any]],
        corpus: List[str]
    ) -> Tuple[Optional[int], float, Optional[int]]:
        """Calculate semantic cosine similarity between question and syllabus topics."""
        if not query or not topics:
            return None, 0.0, None

        # Build chunks list compatible with AI Adapter retrieve_context
        pseudo_chunks = [{"content": text, "index": i} for i, text in enumerate(corpus)]
        
        if self.ai:
            retrieved = self.ai.retrieve_context(query, pseudo_chunks, top_k=2)
            if retrieved:
                top_idx = retrieved[0]['index']
                top_score = float(retrieved[0].get('similarity_score', 0.0))
                best_topic_id = topics[top_idx]['id']
                
                sec_topic_id = None
                if len(retrieved) > 1 and retrieved[1].get('similarity_score', 0.0) >= 0.20:
                    sec_idx = retrieved[1]['index']
                    sec_topic_id = topics[sec_idx]['id']

                return best_topic_id, top_score, sec_topic_id

        # Fallback simple word overlap
        q_words = set(re.findall(r'\w+', query.lower()))
        scores = []
        for idx, t in enumerate(topics):
            t_words = set(re.findall(r'\w+', t['search_text'].lower()))
            overlap = len(q_words.intersection(t_words))
            score = overlap / max(1, len(q_words))
            scores.append((score, t['id']))

        scores.sort(key=lambda x: x[0], reverse=True)
        best_score, best_id = scores[0] if scores else (0.0, None)
        sec_id = scores[1][1] if len(scores) > 1 and scores[1][0] >= 0.20 else None

        return (best_id if best_score > 0.05 else None), round(best_score, 4), sec_id

    def manually_map_question(
        self,
        question_id: int,
        user_id: int,
        topic_id: Optional[int] = None,
        secondary_topic_id: Optional[int] = None,
        marks: Optional[int] = None
    ) -> bool:
        """Allow student to review and manually correct topic mappings and marks."""
        # Flexible handling if topic_id and user_id were passed positionally in reverse: (question_id, topic_id, user_id)
        if not self.db.get_user_by_id(user_id) and isinstance(topic_id, int) and self.db.get_user_by_id(topic_id):
            user_id, topic_id = topic_id, user_id

        # Verify question ownership
        with self.db._connection() as conn:
            cursor = conn.cursor()
            cursor.execute("""
                SELECT q.*, p.subject_id, p.user_id 
                FROM pyq_questions q
                JOIN pyqs p ON q.pyq_id = p.id
                WHERE q.id = ? AND p.user_id = ?
            """, (question_id, user_id))
            q_row = cursor.fetchone()
            if not q_row:
                raise PermissionError("Access denied: Question does not belong to your account.")
            
            subject_id = q_row['subject_id']

            # If assigning a topic, verify topic belongs to same subject & user
            if topic_id is not None:
                if not self.db.validate_ownership(user_id, subject_id=subject_id, topic_id=topic_id):
                    raise PermissionError("Access denied: Target topic does not belong to this subject.")

        # Update mapping
        conf_level = 'high' if topic_id else 'unmapped'
        conf_score = 1.0 if topic_id else 0.0
        success = self.db.update_pyq_question_mapping(
            question_id=question_id,
            topic_id=topic_id,
            secondary_topic_id=secondary_topic_id,
            confidence_score=conf_score,
            confidence_level=conf_level,
            is_manual=True
        )

        # Update marks if requested
        if marks is not None:
            with self.db._connection() as conn:
                cursor = conn.cursor()
                cursor.execute("UPDATE pyq_questions SET marks = ? WHERE id = ?", (marks, question_id))
                conn.commit()

        # Recalculate topic importance scores
        if success:
            self.calculate_topic_importance(subject_id, user_id)

        return success

    def calculate_topic_importance(self, subject_id: int, user_id: int) -> List[Dict[str, Any]]:
        """
        Calculate explainable Topic Importance Score:
        - Frequency Score = (Topic Question Count / Max Topic Question Count) * 100
        - Marks Score = (Topic Total Marks / Max Topic Total Marks) * 100
        - Overall Importance Score = (0.60 * Frequency Score) + (0.40 * Marks Score)
        - Priority categories: Very Important (>=75), Important (50-74), Moderate (25-49), Low Priority (<25)
        """
        if not self.db.validate_ownership(user_id, subject_id=subject_id):
            raise PermissionError("Access denied: Subject does not belong to your account.")

        # 1. Fetch all topics for subject
        units = self.db.get_subject_syllabus_tree(subject_id)
        all_topics: List[Dict[str, Any]] = []
        for u in units:
            for t in u.get('topics', []):
                all_topics.append(t)

        if not all_topics:
            return []

        # 2. Fetch all mapped questions for this subject
        questions = self.db.get_subject_pyq_questions(subject_id, user_id)

        # 3. Aggregate per topic
        topic_stats: Dict[int, Dict[str, Any]] = {}
        for t in all_topics:
            topic_stats[t['id']] = {
                "topic_id": t['id'],
                "pyq_appearance_count": 0,
                "total_marks_allotted": 0,
                "years_set": set()
            }

        for q in questions:
            tid = q.get('topic_id')
            if tid and tid in topic_stats:
                topic_stats[tid]['pyq_appearance_count'] += 1
                topic_stats[tid]['total_marks_allotted'] += int(q.get('marks') or 0)
                year_str = str(q.get('academic_year') or q.get('pyq_year') or '').strip()
                if year_str and year_str.isdigit():
                    topic_stats[tid]['years_set'].add(year_str)

        # 4. Find maximums for normalization
        max_q_count = max((s['pyq_appearance_count'] for s in topic_stats.values()), default=0)
        max_marks = max((s['total_marks_allotted'] for s in topic_stats.values()), default=0)

        importance_records = []
        for tid, stats in topic_stats.items():
            q_cnt = stats['pyq_appearance_count']
            marks = stats['total_marks_allotted']
            years = sorted(list(stats['years_set']))

            # Formula calculations
            freq_score = (q_cnt / max_q_count * 100.0) if max_q_count > 0 else 0.0
            marks_score = (marks / max_marks * 100.0) if max_marks > 0 else 0.0
            overall_score = round((0.60 * freq_score) + (0.40 * marks_score), 2)

            # Categorization
            if overall_score >= CATEGORY_VERY_IMPORTANT_THRESHOLD:
                priority = 'high'
            elif overall_score >= CATEGORY_IMPORTANT_THRESHOLD:
                priority = 'medium'
            elif overall_score >= CATEGORY_MODERATE_THRESHOLD:
                priority = 'low'
            else:
                priority = 'low'

            record = {
                "topic_id": tid,
                "pyq_appearance_count": q_cnt,
                "total_marks_allotted": marks,
                "importance_score": overall_score,
                "priority_level": priority,
                "years_appeared_count": len(years),
                "frequency_score": round(freq_score, 2),
                "marks_score": round(marks_score, 2),
                "years_list": ", ".join(years)
            }
            importance_records.append(record)

        # 5. Persist to database
        self.db.save_or_update_topic_importance(subject_id, importance_records)
        return importance_records

    def get_pyq_analysis_dashboard(self, subject_id: int, user_id: int) -> Dict[str, Any]:
        """
        Aggregate genuine metrics and Chart.js datasets for the PYQ Analysis Dashboard.
        Zero fabricated statistics.
        """
        if not self.db.validate_ownership(user_id, subject_id=subject_id):
            raise PermissionError("Access denied: Subject does not belong to your account.")

        subject = self.db.get_subject_by_id(subject_id, user_id)
        
        # 1. Subject overview KPIs
        all_materials = self.db.get_user_study_materials(user_id, subject_id=subject_id, document_type='pyq')
        total_papers = len(all_materials)

        questions = self.db.get_subject_pyq_questions(subject_id, user_id)
        total_questions = len(questions)
        mapped_questions = [q for q in questions if q.get('topic_id') is not None]
        total_mapped = len(mapped_questions)
        completion_pct = round((total_mapped / max(1, total_questions)) * 100, 1) if total_questions > 0 else 0.0

        # Syllabus topics count
        units = self.db.get_subject_syllabus_tree(subject_id)
        total_topics = sum(len(u.get('topics', [])) for u in units)

        # 2. Topic Importance table data
        importance_rows = self.db.get_subject_topic_importance(subject_id)
        
        # Format human-friendly categories
        for row in importance_rows:
            score = row.get('importance_score', 0.0)
            if score >= CATEGORY_VERY_IMPORTANT_THRESHOLD:
                row['category_label'] = 'Very Important'
                row['badge_color'] = '#EF4444' # Red
                row['badge_bg'] = '#FEF2F2'
            elif score >= CATEGORY_IMPORTANT_THRESHOLD:
                row['category_label'] = 'Important'
                row['badge_color'] = '#F59E0B' # Amber
                row['badge_bg'] = '#FFFBEB'
            elif score >= CATEGORY_MODERATE_THRESHOLD:
                row['category_label'] = 'Moderate'
                row['badge_color'] = '#3B82F6' # Blue
                row['badge_bg'] = '#EFF6FF'
            else:
                row['category_label'] = 'Low Priority'
                row['badge_color'] = '#6B7280' # Gray
                row['badge_bg'] = '#F3F4F6'

        # 3. Chart.js Datasets
        # Chart 1: Top Frequently Asked Topics (Top 10 sorted descending)
        top_by_freq = [t for t in sorted(importance_rows, key=lambda x: x.get('pyq_appearance_count', 0), reverse=True) if t.get('pyq_appearance_count', 0) > 0][:10]
        chart_freq = {
            "labels": [t['topic_title'] for t in top_by_freq],
            "data": [t['pyq_appearance_count'] for t in top_by_freq],
            "full_titles": [t['topic_title'] for t in top_by_freq]
        }

        # Chart 2: Marks Distribution by Topic (Top 10 sorted descending)
        top_by_marks = [t for t in sorted(importance_rows, key=lambda x: x.get('total_marks_allotted', 0), reverse=True) if t.get('total_marks_allotted', 0) > 0][:10]
        chart_marks = {
            "labels": [t['topic_title'] for t in top_by_marks],
            "data": [t['total_marks_allotted'] for t in top_by_marks],
            "full_titles": [t['topic_title'] for t in top_by_marks]
        }

        # Chart 3: Unit-wise Questions Distribution
        unit_counts: Dict[str, int] = {}
        for q in mapped_questions:
            u_title = q.get('unit_title') or f"Unit {q.get('unit_number', 1)}"
            unit_counts[u_title] = unit_counts.get(u_title, 0) + 1
        total_unit_q = sum(unit_counts.values()) or 1
        unit_labels = list(unit_counts.keys())
        unit_data = [unit_counts[k] for k in unit_labels]
        unit_pcts = [round((unit_counts[k] / total_unit_q) * 100, 1) for k in unit_labels]

        chart_units = {
            "labels": unit_labels,
            "data": unit_data,
            "percentages": unit_pcts,
            "total_questions": total_unit_q
        }

        # Chart 4: Year-wise question trend
        year_counts: Dict[str, int] = {}
        for q in questions:
            y = str(q.get('academic_year') or q.get('pyq_year') or '').strip()
            if y and y != 'Unknown':
                year_counts[y] = year_counts.get(y, 0) + 1
        sorted_years = sorted(year_counts.keys())
        chart_years = {
            "labels": sorted_years,
            "data": [year_counts[y] for y in sorted_years]
        }

        # Questions for review (low confidence or unmapped)
        review_questions = [
            q for q in questions 
            if q.get('confidence_level') in ('low', 'unmapped', 'medium') or q.get('topic_id') is None
        ]

        return {
            "subject": subject,
            "total_papers": total_papers,
            "total_questions": total_questions,
            "total_mapped": total_mapped,
            "total_topics": total_topics,
            "completion_pct": completion_pct,
            "important_topics": importance_rows,
            "review_questions": review_questions,
            "charts": {
                "frequency": chart_freq,
                "marks": chart_marks,
                "units": chart_units,
                "years": chart_years
            },
            "has_data": total_questions > 0 and len(importance_rows) > 0
        }

    def get_topic_details(self, topic_id: int, user_id: int) -> Dict[str, Any]:
        """Fetch complete topic details and actual mapped questions verifying ownership."""
        topic = self.db.get_topic_by_id(topic_id)
        if not topic or topic.get('user_id') != user_id:
            raise PermissionError("Access denied: Topic does not belong to your account.")

        subject_id = topic['subject_id']

        # Get importance record
        importance_rows = self.db.get_subject_topic_importance(subject_id)
        topic_imp = next((r for r in importance_rows if r['topic_id'] == topic_id), None)

        # Get all mapped questions
        mapped_questions = self.db.get_topic_mapped_questions(topic_id, user_id)

        # Category formatting
        score = topic_imp.get('importance_score', 0.0) if topic_imp else 0.0
        if score >= CATEGORY_VERY_IMPORTANT_THRESHOLD:
            category_label = 'Very Important'
            badge_color = '#EF4444'
            badge_bg = '#FEF2F2'
        elif score >= CATEGORY_IMPORTANT_THRESHOLD:
            category_label = 'Important'
            badge_color = '#F59E0B'
            badge_bg = '#FFFBEB'
        elif score >= CATEGORY_MODERATE_THRESHOLD:
            category_label = 'Moderate'
            badge_color = '#3B82F6'
            badge_bg = '#EFF6FF'
        else:
            category_label = 'Low Priority'
            badge_color = '#6B7280'
            badge_bg = '#F3F4F6'

        return {
            "topic": topic,
            "importance": topic_imp or {},
            "category_label": category_label,
            "badge_color": badge_color,
            "badge_bg": badge_bg,
            "questions": mapped_questions,
            "questions_count": len(mapped_questions),
            "total_marks": sum(int(q.get('marks') or 0) for q in mapped_questions)
        }
