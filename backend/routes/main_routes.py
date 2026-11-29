import io
import datetime
from flask import Blueprint, render_template, redirect, url_for, jsonify, current_app, request, flash, send_file
from flask_login import login_required, current_user
from backend.services.document_service import DocumentProcessingError, DuplicateDocumentError

main_bp = Blueprint('main', __name__)

@main_bp.route('/')
def index():
    if current_user.is_authenticated:
        return redirect(url_for('main.dashboard'))
    return redirect(url_for('auth.login'))

@main_bp.route('/dashboard')
@login_required
def dashboard():
    metrics = current_app.db_adapter.get_dashboard_metrics(current_user.id)
    return render_template('dashboard.html', metrics=metrics, active_nav='dashboard')

@main_bp.route('/api/dashboard/metrics')
@login_required
def dashboard_metrics_api():
    metrics = current_app.db_adapter.get_dashboard_metrics(current_user.id)
    return jsonify(metrics)

# =============================================================================
# Phase 2: Subjects Module
# =============================================================================
@main_bp.route('/subjects')
@login_required
def subjects():
    user_subjects = current_app.subject_service.get_user_subjects(current_user.id)
    return render_template('subjects.html', subjects=user_subjects, active_nav='subjects')

@main_bp.route('/subjects/add', methods=['POST'])
@login_required
def subjects_add():
    name = request.form.get('name', '').strip()
    code = request.form.get('code', '').strip()
    description = request.form.get('description', '').strip()
    target_score = request.form.get('target_score', 85)
    
    if not name:
        flash("Subject name is required.", "danger")
        return redirect(url_for('main.subjects'))
    
    try:
        current_app.subject_service.create_subject(
            user_id=current_user.id,
            name=name,
            code=code,
            description=description,
            target_score=int(target_score or 85)
        )
        flash(f"Subject '{name}' has been added to your curriculum.", "success")
    except Exception as e:
        flash(f"Failed to add subject: {str(e)}", "danger")
        
    return redirect(url_for('main.subjects'))

@main_bp.route('/subjects/<int:subject_id>/delete', methods=['POST'])
@login_required
def subjects_delete(subject_id: int):
    success = current_app.subject_service.delete_subject(subject_id, current_user.id)
    if success:
        flash("Subject and associated materials deleted.", "info")
    else:
        flash("Subject could not be deleted or does not exist.", "danger")
    return redirect(url_for('main.subjects'))

# =============================================================================
# Phase 2: Study Materials Module (PDF Upload & Processing)
# =============================================================================
@main_bp.route('/materials')
@login_required
def materials():
    user_subjects = current_app.subject_service.get_user_subjects(current_user.id)
    
    subj_filter = request.args.get('subject_id')
    doc_type_filter = request.args.get('document_type')
    search_query = request.args.get('q')

    # Validate that the selected subject belongs to the currently logged-in user
    valid_subject_ids = {s['id'] for s in user_subjects}
    selected_subject_id = None
    selected_subject = None
    if subj_filter and subj_filter.isdigit():
        candidate_id = int(subj_filter)
        if candidate_id in valid_subject_ids:
            selected_subject_id = candidate_id
            for s in user_subjects:
                if s['id'] == selected_subject_id:
                    selected_subject = s
                    break

    user_materials = current_app.document_service.get_user_materials(
        user_id=current_user.id,
        subject_id=selected_subject_id,
        document_type=doc_type_filter or None,
        search_query=search_query or None
    )
    
    return render_template(
        'materials.html',
        subjects=user_subjects,
        materials=user_materials,
        selected_subject_id=selected_subject_id,
        selected_subject=selected_subject,
        active_nav='materials'
    )

@main_bp.route('/materials/upload', methods=['POST'])
@login_required
def materials_upload():
    if 'file' not in request.files:
        flash("No file part provided in upload request.", "danger")
        return redirect(url_for('main.materials'))

    file = request.files['file']
    if not file or file.filename == '':
        flash("Please select a PDF document to upload.", "danger")
        return redirect(url_for('main.materials'))

    subject_id_raw = request.form.get('subject_id')
    if not subject_id_raw or not subject_id_raw.isdigit():
        flash("Please select a valid subject.", "danger")
        return redirect(url_for('main.materials'))
    
    subject_id = int(subject_id_raw)
    title = request.form.get('title', '').strip()
    doc_type = request.form.get('document_type', 'notes').strip()
    academic_year = request.form.get('academic_year', '').strip()

    try:
        mat = current_app.document_service.upload_document(
            user_id=current_user.id,
            subject_id=subject_id,
            file_stream=file.stream,
            filename=file.filename,
            title=title,
            document_type=doc_type,
            academic_year=academic_year
        )
        uploaded_subject_id = mat.get('subject_id') or subject_id
        if mat.get('ocr_needed'):
            flash(
                f"Document '{mat.get('title')}' was uploaded, but appears to be a scanned image with little extractable text. "
                "OCR processing is required to extract full content for the AI Tutor.",
                "warning"
            )
        else:
            flash(f"Document '{mat.get('title')}' processed successfully ({mat.get('chunk_count', 0)} chunks ready for AI Tutor).", "success")
            
            # Phase 3 automated extraction for syllabus and PYQs
            if doc_type == 'syllabus':
                try:
                    s_res = current_app.syllabus_service.extract_syllabus_from_material(mat['id'], current_user.id)
                    flash(f"Syllabus processed: Extracted {s_res['total_units']} units and {s_res['total_topics']} topics.", "info")
                except Exception as ex:
                    flash(f"Syllabus auto-extraction notice: {str(ex)}", "warning")
            elif doc_type == 'pyq':
                try:
                    q_res = current_app.pyq_service.extract_questions_from_pyq(mat['id'], current_user.id)
                    current_app.pyq_service.map_questions_to_topics(uploaded_subject_id, current_user.id)
                    current_app.pyq_service.calculate_topic_importance(uploaded_subject_id, current_user.id)
                    flash(f"PYQ processed: Extracted {q_res.get('total_questions', 0)} questions and calculated topic importance.", "info")
                except Exception as ex:
                    flash(f"PYQ auto-extraction notice: {str(ex)}", "warning")
        
        return redirect(url_for('main.materials', subject_id=uploaded_subject_id))
    except DuplicateDocumentError as dde:
        flash(str(dde), "warning")
        return redirect(url_for('main.materials', subject_id=subject_id))
    except DocumentProcessingError as dpe:
        flash(str(dpe), "danger")
        return redirect(url_for('main.materials', subject_id=subject_id))
    except PermissionError as pe:
        flash(str(pe), "danger")
        return redirect(url_for('main.materials'))
    except Exception as e:
        flash(f"Document upload failed: {str(e)}", "danger")
        return redirect(url_for('main.materials', subject_id=subject_id))

@main_bp.route('/materials/<int:material_id>/delete', methods=['POST'])
@login_required
def materials_delete(material_id: int):
    success = current_app.document_service.delete_material(material_id, current_user.id)
    if success:
        flash("Document and all indexed chunks were deleted.", "info")
    else:
        flash("Could not delete document. Ownership verification failed or document not found.", "danger")
    return redirect(url_for('main.materials'))

@main_bp.route('/materials/<int:material_id>/download')
@login_required
def materials_download(material_id: int):
    try:
        file_bytes, filename = current_app.document_service.get_material_file_content(material_id, current_user.id)
        return send_file(
            io.BytesIO(file_bytes),
            mimetype='application/pdf',
            as_attachment=False,
            download_name=filename
        )
    except PermissionError as pe:
        flash(str(pe), "danger")
        return redirect(url_for('main.materials'))
    except Exception as e:
        flash(f"Could not retrieve file: {str(e)}", "danger")
        return redirect(url_for('main.materials'))

# =============================================================================
# Phase 3: Syllabus Structure Extraction & Curriculum Module
# =============================================================================
@main_bp.route('/syllabus')
@login_required
def syllabus():
    user_subjects = current_app.subject_service.get_user_subjects(current_user.id)
    subj_filter = request.args.get('subject_id')
    booklet_view = request.args.get('booklet')
    booklet_id = request.args.get('booklet_id')
    
    # Retrieve all user curriculum booklets for history switcher
    all_booklets = current_app.syllabus_service.get_user_curriculum_booklets(current_user.id)
    curriculum_booklet = current_app.syllabus_service.get_user_curriculum_booklet(current_user.id, booklet_id=booklet_id)
    if curriculum_booklet and curriculum_booklet.get('subjects'):
        for b_subj in curriculum_booklet['subjects']:
            matched = next(
                (s for s in user_subjects if s['name'].lower() == b_subj['name'].lower() or (b_subj.get('code') and s.get('code', '').lower() == b_subj['code'].lower())),
                None
            )
            b_subj['is_enrolled'] = matched is not None
            b_subj['enrolled_id'] = matched['id'] if matched else None

    selected_subject_id = None
    selected_subject = None
    if subj_filter and subj_filter.isdigit():
        candidate_id = int(subj_filter)
        for s in user_subjects:
            if s['id'] == candidate_id:
                selected_subject_id = candidate_id
                selected_subject = s
                break
    
    if not selected_subject_id and user_subjects and not booklet_view:
        selected_subject_id = user_subjects[0]['id']
        selected_subject = user_subjects[0]

    syllabus_tree = []
    syllabus_materials = []
    if selected_subject_id:
        syllabus_tree = current_app.syllabus_service.get_subject_syllabus(selected_subject_id, current_user.id)
        syllabus_materials = current_app.document_service.get_user_materials(
            user_id=current_user.id,
            subject_id=selected_subject_id,
            document_type='syllabus'
        )

    return render_template(
        'syllabus.html',
        subjects=user_subjects,
        selected_subject_id=selected_subject_id,
        selected_subject=selected_subject,
        syllabus_tree=syllabus_tree,
        syllabus_materials=syllabus_materials,
        curriculum_booklet=curriculum_booklet,
        all_booklets=all_booklets,
        active_nav='syllabus'
    )

@main_bp.route('/syllabus/enroll-subject', methods=['POST'])
@login_required
def syllabus_enroll_subject():
    subject_name = request.form.get('subject_name', '').strip()
    code = request.form.get('code', '').strip()

    if not subject_name:
        flash("Subject name is required to enroll.", "danger")
        return redirect(url_for('main.syllabus'))

    try:
        res = current_app.syllabus_service.enroll_subject_from_curriculum(
            user_id=current_user.id,
            subject_name=subject_name,
            code=code
        )
        flash(
            f"✓ Added '{res['name']}' ({res['code']}) to your subjects with {res['units_count']} units and {res['topics_count']} topics! You can now generate notes and quizzes directly.",
            "success"
        )
        return redirect(url_for('main.syllabus', subject_id=res['subject_id']))
    except Exception as e:
        flash(f"Could not enroll subject: {str(e)}", "danger")
        return redirect(url_for('main.syllabus'))

@main_bp.route('/syllabus/enroll-all', methods=['POST'])
@login_required
def syllabus_enroll_all():
    try:
        results = current_app.syllabus_service.enroll_all_curriculum_subjects(current_user.id)
        subj_names = [r['name'] for r in results]
        total_units = sum(r['units_count'] for r in results)
        total_topics = sum(r['topics_count'] for r in results)
        flash(
            f"✓ Successfully added all {len(results)} subjects ({', '.join(subj_names[:3])}...) with {total_units} units and {total_topics} topics to your curriculum!",
            "success"
        )
        return redirect(url_for('main.syllabus'))
    except Exception as e:
        flash(f"Failed to add all subjects: {str(e)}", "danger")
        return redirect(url_for('main.syllabus'))

@main_bp.route('/syllabus/booklets/<booklet_id>/delete', methods=['POST'])
@login_required
def syllabus_booklet_delete(booklet_id: str):
    """Delete a previously uploaded syllabus booklet from user's history."""
    try:
        deleted = current_app.syllabus_service.delete_user_curriculum_booklet(current_user.id, booklet_id)
        if deleted:
            flash("Syllabus booklet removed from your history.", "info")
        else:
            flash("Syllabus booklet not found.", "warning")
    except Exception as e:
        flash(f"Could not delete syllabus booklet: {str(e)}", "danger")
    return redirect(url_for('main.syllabus'))

@main_bp.route('/syllabus/extract/<int:material_id>', methods=['POST'])
@login_required
def syllabus_extract(material_id: int):
    try:
        res = current_app.syllabus_service.extract_syllabus_from_material(material_id, current_user.id)
        flash(f"Successfully extracted {res['total_units']} units and {res['total_topics']} syllabus topics.", "success")
        return redirect(url_for('main.syllabus', subject_id=res['subject_id']))
    except PermissionError as pe:
        flash(str(pe), "danger")
        return redirect(url_for('main.syllabus'))
    except Exception as e:
        flash(f"Syllabus extraction failed: {str(e)}", "danger")
        return redirect(url_for('main.syllabus'))

@main_bp.route('/syllabus/upload-general', methods=['POST'])
@login_required
def syllabus_upload_general():
    file = request.files.get('file')
    title = request.form.get('title', '').strip()
    auto_enroll_param = request.form.get('auto_enroll', 'false').lower() in ('true', '1', 'yes')

    if not file or not file.filename:
        flash("Please select a semester or class syllabus document/image (PDF, PNG, JPG).", "danger")
        return redirect(url_for('main.syllabus'))

    if not title:
        title = file.filename.rsplit('.', 1)[0].replace('_', ' ').replace('-', ' ').title()

    try:
        res = current_app.syllabus_service.process_general_syllabus_upload(
            file_stream=file.stream,
            filename=file.filename,
            title=title,
            user_id=current_user.id,
            document_service=current_app.document_service,
            auto_enroll=auto_enroll_param
        )
        subjects = res.get('subjects', [])
        subj_names = [s['name'] for s in subjects]
        total_units = res.get('total_units', 0)
        total_topics = res.get('total_topics', 0)
        
        if auto_enroll_param:
            flash(
                f"Full semester syllabus analyzed & added! {len(subjects)} subjects enrolled: {', '.join(subj_names[:4])}"
                f"{' and more' if len(subj_names) > 4 else ''}. Structured {total_units} units and {total_topics} topics across your curriculum.",
                "success"
            )
        else:
            flash(
                f"Syllabus booklet '{title}' analyzed successfully! Discovered {len(subjects)} subjects: {', '.join(subj_names[:4])}"
                f"{' and more' if len(subj_names) > 4 else ''}. Review each subject below and click 'Add to My Subjects' to include it.",
                "success"
            )

        return redirect(url_for('main.syllabus', booklet=1))
    except Exception as e:
        flash(f"Failed to process semester syllabus: {str(e)}", "danger")
        return redirect(url_for('main.syllabus'))

@main_bp.route('/syllabus/upload', methods=['POST'])
@login_required
def syllabus_upload():
    file = request.files.get('file')
    subject_id_raw = request.form.get('subject_id')
    title = request.form.get('title', '').strip()
    
    if not file or not file.filename:
        flash("Please select a syllabus document or image file (PDF, PNG, JPG).", "danger")
        return redirect(url_for('main.syllabus', subject_id=subject_id_raw if subject_id_raw else None))
    
    subject_id = int(subject_id_raw) if subject_id_raw and subject_id_raw.isdigit() else None
    
    # If no subject was selected, delegate to general syllabus upload
    if not subject_id:
        return syllabus_upload_general()

    if not title:
        title = file.filename.rsplit('.', 1)[0].replace('_', ' ').replace('-', ' ').title()
    
    try:
        mat = current_app.document_service.upload_document(
            file_stream=file.stream,
            user_id=current_user.id,
            subject_id=subject_id,
            filename=file.filename,
            title=title,
            document_type='syllabus'
        )
        target_subject_id = mat.get('subject_id') or subject_id
        
        try:
            s_res = current_app.syllabus_service.extract_syllabus_from_material(mat['id'], current_user.id)
            subj = current_app.db_adapter.get_subject_by_id(target_subject_id, current_user.id)
            subj_name = subj.get('name') if subj else 'Subject'
            flash(
                f"Syllabus for '{subj_name}' processed successfully! Detected {s_res.get('total_units', 0)} units and {s_res.get('total_topics', 0)} topics.",
                "success"
            )
            target_subject_id = s_res.get('subject_id') or target_subject_id
        except Exception as ex:
            flash(f"Syllabus uploaded, but auto-extraction had a notice: {str(ex)}", "warning")
            
        return redirect(url_for('main.syllabus', subject_id=target_subject_id))
    except DuplicateDocumentError as dde:
        flash(str(dde), "warning")
        return redirect(url_for('main.syllabus', subject_id=subject_id))
    except DocumentProcessingError as dpe:
        flash(str(dpe), "danger")
        return redirect(url_for('main.syllabus', subject_id=subject_id))
    except PermissionError as pe:
        flash(str(pe), "danger")
        return redirect(url_for('main.syllabus'))
    except Exception as e:
        flash(f"Upload failed: {str(e)}", "danger")
        return redirect(url_for('main.syllabus', subject_id=subject_id))

@main_bp.route('/syllabus/topics/<int:topic_id>/edit', methods=['POST'])
@login_required
def syllabus_topic_edit(topic_id: int):
    title = request.form.get('title', '').strip()
    description = request.form.get('description', '').strip()
    difficulty = request.form.get('difficulty_level', 'medium').strip()
    est_hours = request.form.get('estimated_hours', '2.0').strip()
    
    if not title:
        flash("Topic title cannot be empty.", "danger")
        return redirect(request.referrer or url_for('main.syllabus'))
    
    try:
        updates = {
            'title': title,
            'description': description,
            'difficulty_level': difficulty,
            'estimated_hours': float(est_hours) if est_hours else 2.0
        }
        current_app.syllabus_service.update_topic(topic_id, current_user.id, updates)
        flash(f"Topic '{title}' updated successfully.", "success")
    except PermissionError as pe:
        flash(str(pe), "danger")
    except Exception as e:
        flash(f"Could not update topic: {str(e)}", "danger")
        
    return redirect(request.referrer or url_for('main.syllabus'))

# =============================================================================
# Phase 3: PYQ Intelligence & Important Topic Analysis
# =============================================================================
@main_bp.route('/pyq')
@login_required
def pyq():
    user_subjects = current_app.subject_service.get_user_subjects(current_user.id)
    subj_filter = request.args.get('subject_id')
    
    selected_subject_id = None
    selected_subject = None
    if subj_filter and subj_filter.isdigit():
        candidate_id = int(subj_filter)
        for s in user_subjects:
            if s['id'] == candidate_id:
                selected_subject_id = candidate_id
                selected_subject = s
                break
    
    if not selected_subject_id and user_subjects:
        selected_subject_id = user_subjects[0]['id']
        selected_subject = user_subjects[0]

    dashboard_data = {
        "subject": selected_subject,
        "total_papers": 0,
        "total_questions": 0,
        "total_mapped": 0,
        "total_topics": 0,
        "completion_pct": 0.0,
        "important_topics": [],
        "review_questions": [],
        "charts": {"frequency": {"labels": [], "data": []}, "marks": {"labels": [], "data": []}, "units": {"labels": [], "data": []}, "years": {"labels": [], "data": []}},
        "has_data": False
    }
    all_topics = []
    pyq_materials = []

    if selected_subject_id:
        try:
            dashboard_data = current_app.pyq_service.get_pyq_analysis_dashboard(selected_subject_id, current_user.id)
            all_topics = current_app.syllabus_service.get_all_topics_flat(selected_subject_id, current_user.id)
            pyq_materials = current_app.document_service.get_user_materials(
                user_id=current_user.id,
                subject_id=selected_subject_id,
                document_type='pyq'
            )
        except Exception as e:
            flash(f"Error loading PYQ analysis: {str(e)}", "danger")

    return render_template(
        'pyq.html',
        subjects=user_subjects,
        selected_subject_id=selected_subject_id,
        selected_subject=selected_subject,
        dashboard=dashboard_data,
        all_topics=all_topics,
        pyq_materials=pyq_materials,
        active_nav='pyq'
    )

@main_bp.route('/pyq/extract/<int:material_id>', methods=['POST'])
@login_required
def pyq_extract(material_id: int):
    try:
        q_res = current_app.pyq_service.extract_questions_from_pyq(material_id, current_user.id)
        subject_id = q_res['subject_id']
        current_app.pyq_service.map_questions_to_topics(subject_id, current_user.id)
        current_app.pyq_service.calculate_topic_importance(subject_id, current_user.id)
        flash(f"Extracted {q_res['total_questions']} questions from '{q_res.get('exam_year') or 'document'}' and mapped to syllabus topics.", "success")
        return redirect(url_for('main.pyq', subject_id=subject_id))
    except PermissionError as pe:
        flash(str(pe), "danger")
        return redirect(url_for('main.pyq'))
    except Exception as e:
        flash(f"PYQ Question extraction failed: {str(e)}", "danger")
        return redirect(url_for('main.pyq'))

@main_bp.route('/pyq/remap/<int:subject_id>', methods=['POST'])
@login_required
def pyq_remap(subject_id: int):
    try:
        map_res = current_app.pyq_service.map_questions_to_topics(subject_id, current_user.id)
        imp_res = current_app.pyq_service.calculate_topic_importance(subject_id, current_user.id)
        flash(f"Semantic mapping refreshed: {map_res.get('mapped_count', 0)} questions re-evaluated across {len(imp_res)} topics.", "info")
    except PermissionError as pe:
        flash(str(pe), "danger")
    except Exception as e:
        flash(f"Remapping failed: {str(e)}", "danger")
    return redirect(url_for('main.pyq', subject_id=subject_id))

@main_bp.route('/pyq/questions/<int:question_id>/remap', methods=['POST'])
@login_required
def pyq_question_remap(question_id: int):
    topic_id_raw = request.form.get('topic_id', '').strip()
    topic_id = int(topic_id_raw) if topic_id_raw and topic_id_raw.isdigit() and int(topic_id_raw) > 0 else None
    
    sec_topic_id_raw = request.form.get('secondary_topic_id', '').strip()
    secondary_topic_id = int(sec_topic_id_raw) if sec_topic_id_raw and sec_topic_id_raw.isdigit() and int(sec_topic_id_raw) > 0 else None

    marks_raw = request.form.get('marks', '').strip()
    marks = int(marks_raw) if marks_raw and marks_raw.isdigit() else None

    try:
        current_app.pyq_service.manually_map_question(
            question_id=question_id,
            user_id=current_user.id,
            topic_id=topic_id,
            secondary_topic_id=secondary_topic_id,
            marks=marks
        )
        flash("Question mapping updated successfully.", "success")
    except PermissionError as pe:
        flash(str(pe), "danger")
    except Exception as e:
        flash(f"Could not update question mapping: {str(e)}", "danger")

    return redirect(request.referrer or url_for('main.pyq'))

@main_bp.route('/pyq/topics/<int:topic_id>')
@login_required
def pyq_topic_details(topic_id: int):
    try:
        details = current_app.pyq_service.get_topic_details(topic_id, current_user.id)
        return render_template('topic_details.html', details=details, active_nav='pyq')
    except PermissionError as pe:
        flash(str(pe), "danger")
        return redirect(url_for('main.pyq'))
    except Exception as e:
        flash(f"Could not retrieve topic details: {str(e)}", "danger")
        return redirect(url_for('main.pyq'))

@main_bp.route('/api/pyq/dashboard/<int:subject_id>')
@login_required
def pyq_dashboard_api(subject_id: int):
    try:
        data = current_app.pyq_service.get_pyq_analysis_dashboard(subject_id, current_user.id)
        return jsonify({"success": True, "data": data})
    except PermissionError as pe:
        return jsonify({"success": False, "error": str(pe)}), 403
    except Exception as e:
        return jsonify({"success": False, "error": str(e)}), 500

# =============================================================================
# Phase 2: RAG AI Tutor Module
# =============================================================================
@main_bp.route('/tutor')
@login_required
def tutor():
    user_subjects = current_app.subject_service.get_user_subjects(current_user.id)
    conversations = current_app.tutor_service.get_user_conversations(current_user.id)
    
    # Active conversation determination
    req_conv_id = request.args.get('conversation_id')
    active_conv = None
    messages = []
    
    if req_conv_id and req_conv_id.isdigit():
        active_conv = current_app.tutor_service.get_conversation(int(req_conv_id), current_user.id)
    elif conversations:
        active_conv = conversations[0]

    if active_conv:
        messages = current_app.tutor_service.get_conversation_history(active_conv['id'], current_user.id)

    selected_subject_id = request.args.get('subject_id', '')

    return render_template(
        'tutor.html',
        active_nav='tutor',
        subjects=user_subjects,
        conversations=conversations,
        active_conversation=active_conv,
        messages=messages,
        selected_subject_id=selected_subject_id
    )

@main_bp.route('/api/tutor/ask', methods=['POST'])
@login_required
def tutor_ask_api():
    data = request.get_json(silent=True) or {}
    question = (data.get('question') or '').strip()
    if not question:
        return jsonify({"success": False, "error": "Question text is required."}), 400

    conv_id = data.get('conversation_id')
    subj_id = data.get('subject_id')
    lang_override = data.get('language')

    try:
        result = current_app.tutor_service.ask_question(
            user_id=current_user.id,
            question=question,
            conversation_id=int(conv_id) if conv_id else None,
            subject_id=int(subj_id) if subj_id else None,
            language_override=lang_override
        )
        return jsonify({"success": True, "data": result})
    except PermissionError as pe:
        return jsonify({"success": False, "error": str(pe)}), 403
    except Exception as e:
        return jsonify({"success": False, "error": str(e)}), 500

@main_bp.route('/api/tutor/conversations', methods=['GET', 'POST'])
@login_required
def tutor_conversations_api():
    if request.method == 'POST':
        data = request.get_json(silent=True) or {}
        title = data.get('title', 'New Academic Session')
        subj_id = data.get('subject_id')
        conv = current_app.tutor_service.create_conversation(
            user_id=current_user.id,
            title=title,
            subject_id=int(subj_id) if subj_id else None
        )
        return jsonify({"success": True, "conversation": conv})
    
    convs = current_app.tutor_service.get_user_conversations(current_user.id)
    return jsonify({"success": True, "conversations": convs})

@main_bp.route('/api/tutor/conversations/<int:conversation_id>', methods=['DELETE'])
@login_required
def tutor_delete_conversation_api(conversation_id: int):
    success = current_app.tutor_service.delete_conversation(conversation_id, current_user.id)
    return jsonify({"success": success})

@main_bp.route('/api/tutor/conversations/<int:conversation_id>/clear', methods=['POST'])
@login_required
def tutor_clear_conversation_api(conversation_id: int):
    success = current_app.tutor_service.clear_conversation(conversation_id, current_user.id)
    return jsonify({"success": success})

# =============================================================================
# Phase 4: Personalised Notes Generation, Visual Learning & Video Recommendations
# =============================================================================

@main_bp.route('/api/subjects/<int:subject_id>/syllabus-tree')
@login_required
def api_subject_syllabus_tree(subject_id: int):
    """Retrieve full syllabus hierarchy of units and topics for interactive dropdowns."""
    if not current_app.db_adapter.validate_ownership(current_user.id, subject_id=subject_id):
        return jsonify({"success": False, "error": "Access denied"}), 403
    tree = current_app.db_adapter.get_subject_syllabus_tree(subject_id)
    return jsonify({"success": True, "units": tree})

@main_bp.route('/notes')
@login_required
def notes():
    """Student notes library with search, filtering by subject, style and language."""
    user_subjects = current_app.subject_service.get_user_subjects(current_user.id)
    subject_id = request.args.get('subject_id', type=int)
    unit_id = request.args.get('unit_id', type=int)
    topic_id = request.args.get('topic_id', type=int)
    search_query = request.args.get('search', '').strip()
    selected_style = request.args.get('style', '').strip()
    selected_lang = request.args.get('language', '').strip()

    notes_list = current_app.notes_service.get_user_notes(
        user_id=current_user.id,
        subject_id=subject_id,
        unit_id=unit_id,
        topic_id=topic_id,
        search=search_query if search_query else None
    )

    if selected_style:
        notes_list = [n for n in notes_list if n.get('notes_style') == selected_style]
    if selected_lang:
        notes_list = [n for n in notes_list if n.get('language') == selected_lang]

    return render_template(
        'notes/index.html',
        notes=notes_list,
        subjects=user_subjects,
        selected_subject_id=subject_id,
        selected_unit_id=unit_id,
        selected_topic_id=topic_id,
        search_query=search_query,
        selected_style=selected_style,
        selected_language=selected_lang,
        active_nav='notes'
    )

@main_bp.route('/notes/generate')
@login_required
def notes_generate():
    """Interactive wizard to synthesize grounded study notes."""
    user_subjects = current_app.subject_service.get_user_subjects(current_user.id)
    subject_id = request.args.get('subject_id', type=int)
    topic_id = request.args.get('topic_id', type=int)
    unit_id = request.args.get('unit_id', type=int)
    scope = request.args.get('scope', 'topic')

    # If subject selected, prefetch units
    units = []
    if subject_id and current_app.db_adapter.validate_ownership(current_user.id, subject_id=subject_id):
        units = current_app.db_adapter.get_subject_syllabus_tree(subject_id)

    return render_template(
        'notes/generate.html',
        subjects=user_subjects,
        selected_subject_id=subject_id,
        selected_topic_id=topic_id,
        selected_unit_id=unit_id,
        selected_scope=scope,
        units=units,
        user=current_user,
        active_nav='notes'
    )

@main_bp.route('/api/notes/generate', methods=['POST'])
@login_required
def api_notes_generate():
    """API endpoint to synthesize notes grounded in curriculum materials."""
    data = request.get_json(silent=True) or request.form.to_dict()
    subject_id = data.get('subject_id')
    if not subject_id:
        return jsonify({"success": False, "error": "Subject ID is required"}), 400

    try:
        subject_id = int(subject_id)
        scope = data.get('scope', 'topic')
        topic_id = int(data['topic_id']) if data.get('topic_id') else None
        unit_id = int(data['unit_id']) if data.get('unit_id') else None
        source_filter = data.get('source_filter', 'all')
        language = data.get('language') or None
        notes_style = data.get('notes_style') or None
        learning_level = data.get('learning_level') or None
        include_diagram = str(data.get('include_diagram', 'true')).lower() in ('true', '1', 'yes')

        selected_topic_ids = None
        if scope == 'custom' and data.get('selected_topic_ids'):
            raw_tids = data.get('selected_topic_ids')
            if isinstance(raw_tids, str):
                try:
                    selected_topic_ids = [int(x.strip()) for x in raw_tids.split(',') if x.strip()]
                except Exception:
                    selected_topic_ids = []
            elif isinstance(raw_tids, list):
                selected_topic_ids = [int(x) for x in raw_tids]

        note_data = current_app.notes_service.generate_notes(
            user_id=current_user.id,
            subject_id=subject_id,
            scope=scope,
            topic_id=topic_id,
            unit_id=unit_id,
            selected_topic_ids=selected_topic_ids,
            source_filter=source_filter,
            language=language,
            notes_style=notes_style,
            learning_level=learning_level,
            include_diagram=include_diagram
        )

        return jsonify({"success": True, "notes": note_data})
    except PermissionError as pe:
        return jsonify({"success": False, "error": str(pe)}), 403
    except ValueError as ve:
        return jsonify({"success": False, "error": str(ve)}), 400
    except Exception as e:
        current_app.logger.error(f"Error generating notes: {e}", exc_info=True)
        return jsonify({"success": False, "error": f"Failed to generate notes: {str(e)}"}), 500

@main_bp.route('/api/notes/save', methods=['POST'])
@login_required
def api_notes_save():
    """Save generated study notes into the student library."""
    data = request.get_json(silent=True) or request.form.to_dict()
    if not data or not data.get('subject_id'):
        return jsonify({"success": False, "error": "Invalid payload: subject_id is required"}), 400

    try:
        saved_note = current_app.notes_service.save_note(current_user.id, data)
        return jsonify({"success": True, "note_id": saved_note['id'], "note": saved_note})
    except PermissionError as pe:
        return jsonify({"success": False, "error": str(pe)}), 403
    except Exception as e:
        current_app.logger.error(f"Error saving notes: {e}", exc_info=True)
        return jsonify({"success": False, "error": f"Failed to save notes: {str(e)}"}), 500

@main_bp.route('/notes/<int:note_id>')
@login_required
def notes_view(note_id: int):
    """View saved note workspace with diagram, verified citations, and PYQs."""
    note = current_app.notes_service.get_note_by_id(note_id, current_user.id)
    if not note:
        flash("Study note not found or access denied.", "danger")
        return redirect(url_for('main.notes'))

    # Retrieve related PYQ questions if topic is assigned
    pyqs = []
    if note.get('topic_id'):
        try:
            pyqs = current_app.db_adapter.get_topic_mapped_questions(note['topic_id'], current_user.id)
        except Exception:
            pyqs = []

    return render_template(
        'notes/view.html',
        note=note,
        pyqs=pyqs,
        active_nav='notes'
    )

@main_bp.route('/notes/<int:note_id>/edit', methods=['GET', 'POST'])
@login_required
def notes_edit(note_id: int):
    """Edit student notes title, content markdown, and diagrams."""
    note = current_app.notes_service.get_note_by_id(note_id, current_user.id)
    if not note:
        flash("Study note not found or access denied.", "danger")
        return redirect(url_for('main.notes'))

    if request.method == 'POST':
        data = request.get_json(silent=True) or request.form.to_dict()
        updates = {}
        if 'title' in data and data['title'].strip():
            updates['title'] = data['title'].strip()
        if 'content_markdown' in data:
            updates['content_markdown'] = data['content_markdown']
        if 'diagram_code' in data:
            updates['diagram_code'] = data['diagram_code']
        if 'notes_style' in data:
            updates['notes_style'] = data['notes_style']
        if 'learning_level' in data:
            updates['learning_level'] = data['learning_level']
        if 'language' in data:
            updates['language'] = data['language']

        try:
            current_app.notes_service.update_note(note_id, current_user.id, updates)
            if request.is_json:
                return jsonify({"success": True})
            flash("Note updated successfully.", "success")
            return redirect(url_for('main.notes_view', note_id=note_id))
        except Exception as e:
            if request.is_json:
                return jsonify({"success": False, "error": str(e)}), 400
            flash(f"Failed to update note: {str(e)}", "danger")

    return render_template('notes/edit.html', note=note, active_nav='notes')

@main_bp.route('/notes/<int:note_id>/regenerate', methods=['POST'])
@login_required
def notes_regenerate(note_id: int):
    """Regenerate an existing note while updating version number."""
    note = current_app.notes_service.get_note_by_id(note_id, current_user.id)
    if not note:
        if request.is_json:
            return jsonify({"success": False, "error": "Note not found"}), 404
        flash("Study note not found or access denied.", "danger")
        return redirect(url_for('main.notes'))

    options = request.get_json(silent=True) or request.form.to_dict()

    try:
        updated = current_app.notes_service.regenerate_and_save_note(note_id, current_user.id, options)
        if request.is_json:
            return jsonify({"success": True, "note": updated})
        flash(f"Note '{updated['title']}' regenerated to Version {updated['version']}.", "success")
        return redirect(url_for('main.notes_view', note_id=note_id))
    except Exception as e:
        current_app.logger.error(f"Error regenerating note {note_id}: {e}", exc_info=True)
        if request.is_json:
            return jsonify({"success": False, "error": str(e)}), 500
        flash(f"Failed to regenerate note: {str(e)}", "danger")
        return redirect(url_for('main.notes_view', note_id=note_id))

@main_bp.route('/notes/<int:note_id>/delete', methods=['POST'])
@login_required
def notes_delete(note_id: int):
    """Delete a note with ownership validation."""
    try:
        success = current_app.notes_service.delete_note(note_id, current_user.id)
        if request.is_json:
            return jsonify({"success": success})
        if success:
            flash("Note deleted from your library.", "info")
        else:
            flash("Note could not be deleted.", "warning")
        return redirect(url_for('main.notes'))
    except PermissionError:
        if request.is_json:
            return jsonify({"success": False, "error": "Access denied"}), 403
        flash("Access denied: You do not own this note.", "danger")
        return redirect(url_for('main.notes'))

@main_bp.route('/notes/<int:note_id>/export')
@login_required
def notes_export(note_id: int):
    """Print / PDF export friendly view."""
    note = current_app.notes_service.get_note_by_id(note_id, current_user.id)
    if not note:
        flash("Study note not found.", "danger")
        return redirect(url_for('main.notes'))
    return render_template('notes/print.html', note=note)

@main_bp.route('/notes/visual')
@login_required
def notes_visual():
    """Visual Learning Explorer for syllabus topics."""
    user_subjects = current_app.subject_service.get_user_subjects(current_user.id)
    subject_id = request.args.get('subject_id', type=int)
    topic_id = request.args.get('topic_id', type=int)

    return render_template(
        'notes/visual.html',
        subjects=user_subjects,
        selected_subject_id=subject_id,
        selected_topic_id=topic_id,
        active_nav='notes'
    )

@main_bp.route('/api/topics/<int:topic_id>/visual')
@login_required
def api_topic_visual(topic_id: int):
    """Generate or retrieve visual learning diagram for a syllabus topic."""
    topic = current_app.db_adapter.get_topic_by_id(topic_id)
    if not topic:
        return jsonify({"success": False, "error": "Topic not found"}), 404

    # Verify student ownership via subject
    if not current_app.db_adapter.validate_ownership(current_user.id, subject_id=topic['subject_id']):
        return jsonify({"success": False, "error": "Access denied"}), 403

    diagram_type = request.args.get('type', 'flowchart')
    all_chunks = current_app.db_adapter.get_user_document_chunks(
        user_id=current_user.id,
        subject_id=topic['subject_id']
    )
    relevant = current_app.ai_adapter.retrieve_context(topic['title'], all_chunks, top_k=5)

    visual = current_app.ai_adapter.generate_visual_diagram(
        topic_title=topic['title'],
        context_chunks=relevant,
        diagram_type=diagram_type
    )

    return jsonify({
        "success": True,
        "topic_id": topic_id,
        "topic_title": topic['title'],
        "diagram_code": visual['diagram_code'],
        "explanation": visual['explanation'],
        "key_elements": visual['key_elements']
    })

# =============================================================================
# Phase 4: Educational Video Recommendations & Tracking
# =============================================================================

@main_bp.route('/videos')
@login_required
def videos():
    """Video learning recommendations portal with bookmarks, watch tracking, and filters."""
    user_subjects = current_app.subject_service.get_user_subjects(current_user.id)
    subject_id = request.args.get('subject_id', type=int)
    topic_id = request.args.get('topic_id', type=int)
    active_tab = request.args.get('tab', 'all')
    selected_lang = request.args.get('language', '').strip()
    selected_duration = request.args.get('duration', '').strip()
    selected_diff = request.args.get('difficulty', '').strip()
    selected_sort = request.args.get('sort', 'relevance').strip()

    if not subject_id and user_subjects:
        subject_id = user_subjects[0]['id']

    videos_list = []
    if active_tab == 'bookmarked':
        videos_list = current_app.video_service.get_bookmarked_videos(current_user.id)
        if subject_id:
            videos_list = [v for v in videos_list if v.get('subject_id') == subject_id]
        if selected_lang and selected_lang != 'all':
            videos_list = [v for v in videos_list if v.get('language') == selected_lang]
        if selected_diff and selected_diff != 'all':
            videos_list = [v for v in videos_list if v.get('difficulty_level') == selected_diff]
    else:
        if subject_id:
            videos_list = current_app.video_service.get_recommendations(
                user_id=current_user.id,
                subject_id=subject_id,
                topic_id=topic_id,
                language=selected_lang if selected_lang and selected_lang != 'all' else None,
                duration_filter=selected_duration if selected_duration and selected_duration != 'all' else None,
                difficulty_filter=selected_diff if selected_diff and selected_diff != 'all' else None,
                sort_by=selected_sort or 'relevance'
            )
        if active_tab == 'watched':
            videos_list = [v for v in videos_list if v.get('is_watched')]

    # Fetch topics for selected subject if available
    topics = []
    if subject_id:
        syllabus_tree = current_app.db_adapter.get_subject_syllabus_tree(subject_id)
        for u in syllabus_tree:
            for t in u.get('topics', []):
                topics.append(t)

    is_api_configured = current_app.video_service.is_api_configured()

    return render_template(
        'videos/index.html',
        videos=videos_list,
        subjects=user_subjects,
        topics=topics,
        selected_subject_id=subject_id,
        selected_topic_id=topic_id,
        active_tab=active_tab,
        selected_language=selected_lang,
        selected_duration=selected_duration,
        selected_difficulty=selected_diff,
        selected_sort=selected_sort,
        is_api_configured=is_api_configured,
        active_nav='videos'
    )

@main_bp.route('/api/videos/<int:video_id>/bookmark', methods=['POST'])
@login_required
def api_video_bookmark(video_id: int):
    """Toggle bookmark state on a video recommendation."""
    is_bookmarked = current_app.video_service.toggle_bookmark(current_user.id, video_id)
    return jsonify({"success": True, "is_bookmarked": is_bookmarked})

@main_bp.route('/api/videos/<int:video_id>/watch', methods=['POST'])
@login_required
def api_video_watch(video_id: int):
    """Toggle watched state on a video recommendation."""
    is_watched = current_app.video_service.toggle_watched(current_user.id, video_id)
    return jsonify({"success": True, "is_watched": is_watched})

@main_bp.route('/api/videos/<int:video_id>/rate', methods=['POST'])
@login_required
def api_video_rate(video_id: int):
    """Rate an educational video recommendation (1-5 stars)."""
    data = request.get_json(silent=True) or request.form
    try:
        rating = int(data.get('rating', 5))
        if rating < 1 or rating > 5:
            return jsonify({"success": False, "error": "Rating must be between 1 and 5"}), 400
        current_app.video_service.rate_video(current_user.id, video_id, rating)
        return jsonify({"success": True, "rating": rating})
    except Exception as e:
        return jsonify({"success": False, "error": str(e)}), 400

# =============================================================================
# Phase 5: Smart Quiz System, Topic Mastery & Personalised Study Planner
# =============================================================================

@main_bp.route('/quiz')
@login_required
def quiz():
    """Smart Quiz System: library of generated quizzes, recent attempts, and subject filter."""
    subject_id = request.args.get('subject_id', type=int)
    user_subjects = current_app.subject_service.get_user_subjects(current_user.id)
    quizzes = current_app.quiz_service.get_user_quizzes(current_user.id, subject_id=subject_id)
    recent_attempts = current_app.quiz_service.get_user_quiz_attempts(current_user.id, limit=5)

    return render_template(
        'quiz/index.html',
        active_nav='quiz',
        quizzes=quizzes,
        recent_attempts=recent_attempts,
        subjects=user_subjects,
        selected_subject_id=subject_id
    )

@main_bp.route('/quiz/create', methods=['GET', 'POST'])
@login_required
def quiz_create():
    """Create and synthesize a custom quiz grounded in syllabus and materials."""
    user_subjects = current_app.subject_service.get_user_subjects(current_user.id)

    if request.method == 'GET':
        prefill_subject = request.args.get('subject_id', type=int)
        prefill_topic = request.args.get('topic_id', type=int)
        return render_template(
            'quiz/create.html',
            active_nav='quiz',
            subjects=user_subjects,
            prefill_subject=prefill_subject,
            prefill_topic=prefill_topic
        )

    # POST handling
    subject_id = request.form.get('subject_id', type=int)
    unit_id = request.form.get('unit_id', type=int)
    topic_id = request.form.get('topic_id', type=int)
    title = request.form.get('title', '').strip()
    difficulty = request.form.get('difficulty', 'medium').strip()
    language = request.form.get('language', current_user.content_language or 'en').strip()
    num_questions = request.form.get('num_questions', default=5, type=int)
    question_type = request.form.get('question_type', 'all').strip()
    time_limit_mins = request.form.get('time_limit_mins', default=0, type=int)

    if not subject_id:
        flash("Please select a subject to generate a quiz.", "warning")
        return redirect(url_for('main.quiz_create'))

    if not current_app.db_adapter.validate_ownership(current_user.id, subject_id=subject_id):
        flash("Access denied: Invalid subject selection.", "danger")
        return redirect(url_for('main.quiz_create'))

    try:
        new_quiz = current_app.quiz_service.create_and_generate_quiz(
            user_id=current_user.id,
            subject_id=subject_id,
            unit_id=unit_id if unit_id and unit_id > 0 else None,
            topic_id=topic_id if topic_id and topic_id > 0 else None,
            title=title,
            difficulty=difficulty,
            language=language,
            num_questions=num_questions,
            question_type=question_type,
            time_limit_mins=time_limit_mins
        )
        flash(f"Quiz '{new_quiz.get('title', 'Smart Quiz')}' generated successfully with {len(new_quiz.get('questions', []))} questions!", "success")
        return redirect(url_for('main.quiz_take', quiz_id=new_quiz['id']))
    except Exception as e:
        flash(f"Quiz generation failed: {str(e)}", "danger")
        return redirect(url_for('main.quiz_create'))

@main_bp.route('/quiz/<int:quiz_id>/take')
@login_required
def quiz_take(quiz_id: int):
    """Take quiz interface: questions have correct answers strictly stripped."""
    quiz_data = current_app.quiz_service.get_quiz_for_taking(quiz_id, current_user.id)
    if not quiz_data:
        flash("Quiz not found or unauthorized.", "danger")
        return redirect(url_for('main.quiz'))

    if not quiz_data.get('questions'):
        flash("This quiz currently has no questions.", "warning")
        return redirect(url_for('main.quiz'))

    return render_template(
        'quiz/take.html',
        active_nav='quiz',
        quiz=quiz_data
    )

@main_bp.route('/api/quiz/<int:quiz_id>/submit', methods=['POST'])
@login_required
def api_quiz_submit(quiz_id: int):
    """Server-side quiz evaluation endpoint. Anti-tampering: scores are never trusted from client."""
    is_json = request.is_json
    data = request.get_json(silent=True) if is_json else request.form

    if not data:
        return jsonify({"success": False, "error": "No submission data received"}), 400

    responses = data.get('responses') or {}
    # If sent as form encoded with q_{id}
    if not responses and not is_json:
        responses = {}
        for key in request.form:
            if key.startswith('q_'):
                qid_str = key[2:]
                responses[qid_str] = request.form[key]

    time_spent_seconds = int(data.get('time_spent_seconds') or 0)

    try:
        attempt = current_app.quiz_service.submit_quiz(
            quiz_id=quiz_id,
            user_id=current_user.id,
            responses=responses,
            time_spent_seconds=time_spent_seconds
        )
        redirect_url = url_for('main.quiz_attempt_review', attempt_id=attempt['id'])
        if is_json:
            return jsonify({
                "success": True,
                "attempt_id": attempt['id'],
                "score": attempt['score'],
                "percentage": attempt['percentage'],
                "redirect_url": redirect_url
            })
        flash(f"Quiz submitted! You scored {attempt['score']}/{attempt['total_possible']} ({attempt['percentage']}%).", "success")
        return redirect(redirect_url)
    except PermissionError:
        if is_json:
            return jsonify({"success": False, "error": "Unauthorized"}), 403
        flash("Unauthorized access to quiz submission.", "danger")
        return redirect(url_for('main.quiz'))
    except Exception as e:
        if is_json:
            return jsonify({"success": False, "error": str(e)}), 400
        flash(f"Submission evaluation failed: {str(e)}", "danger")
        return redirect(url_for('main.quiz_take', quiz_id=quiz_id))

@main_bp.route('/quiz/<int:quiz_id>/submit', methods=['POST'])
@login_required
def quiz_submit(quiz_id: int):
    """Standard form submission handler for quiz evaluation."""
    return api_quiz_submit(quiz_id)

@main_bp.route('/quiz/attempt/<int:attempt_id>')
@login_required
def quiz_attempt_review(attempt_id: int):
    """Comprehensive attempt results & question-by-question review with model answers."""
    review = current_app.quiz_service.get_attempt_review(attempt_id, current_user.id)
    if not review:
        flash("Attempt review not found or unauthorized.", "danger")
        return redirect(url_for('main.quiz'))

    return render_template(
        'quiz/result.html',
        active_nav='quiz',
        review=review
    )

@main_bp.route('/quiz/history')
@login_required
def quiz_history():
    """Full chronological audit of student's quiz attempts."""
    attempts = current_app.quiz_service.get_user_quiz_attempts(current_user.id, limit=50)
    return render_template(
        'quiz/history.html',
        active_nav='quiz',
        attempts=attempts
    )

@main_bp.route('/quiz/<int:quiz_id>/delete', methods=['POST'])
@login_required
def quiz_delete(quiz_id: int):
    """Safely delete a quiz created by the student."""
    success = current_app.quiz_service.delete_quiz(quiz_id, current_user.id)
    if success:
        flash("Quiz deleted successfully.", "info")
    else:
        flash("Could not delete quiz or unauthorized.", "danger")
    return redirect(url_for('main.quiz'))

# =============================================================================
# Topic Mastery & Weak Topics Radar
# =============================================================================

@main_bp.route('/weak-topics')
@login_required
def weak_topics():
    """Weak Topics Radar: priority-ordered review recommendations and unassessed topics."""
    subject_id = request.args.get('subject_id', type=int)
    user_subjects = current_app.subject_service.get_user_subjects(current_user.id)
    weak_list = current_app.mastery_service.get_weak_topics_radar(current_user.id, subject_id=subject_id)
    unassessed_list = current_app.mastery_service.get_unassessed_syllabus_topics(current_user.id, subject_id=subject_id)

    return render_template(
        'weak_topics/index.html',
        active_nav='weak_topics',
        weak_topics=weak_list,
        unassessed_topics=unassessed_list,
        subjects=user_subjects,
        selected_subject_id=subject_id
    )

@main_bp.route('/api/mastery/self-assess', methods=['POST'])
@login_required
def api_mastery_self_assess():
    """Endpoint for self-assessment (Know it: 100, Partially know it: 50, Don't know it: 0)."""
    data = request.get_json(silent=True) or request.form
    topic_id = int(data.get('topic_id', 0))
    assessment_level = data.get('assessment_level', '').strip()

    if not topic_id or assessment_level not in ['know_it', 'partial', 'dont_know']:
        return jsonify({"success": False, "error": "Invalid self-assessment parameters"}), 400

    try:
        record = current_app.mastery_service.record_self_assessment(
            user_id=current_user.id,
            topic_id=topic_id,
            assessment_level=assessment_level
        )
        return jsonify({
            "success": True,
            "mastery_score": record['mastery_score'],
            "is_weak_topic": record['is_weak_topic'],
            "category": current_app.mastery_service._get_mastery_category(record['mastery_score'])
        })
    except PermissionError:
        return jsonify({"success": False, "error": "Unauthorized"}), 403
    except Exception as e:
        return jsonify({"success": False, "error": str(e)}), 400

# =============================================================================
# Adaptive Personalised Study Planner
# =============================================================================

@main_bp.route('/planner')
@login_required
def planner():
    """Adaptive Study Planner view: active plan, today's schedule, weekly calendar and progress."""
    active_plan = current_app.planner_service.get_active_study_plan(current_user.id)
    plan_details = None
    if active_plan:
        plan_details = current_app.planner_service.get_plan_details(active_plan['id'], current_user.id)

    today_tasks = current_app.planner_service.get_today_tasks(current_user.id)
    upcoming_tasks = current_app.db_adapter.get_user_tasks(
        current_user.id,
        start_date=datetime.date.today().isoformat()
    )
    for t in upcoming_tasks:
        t['action_url'] = current_app.planner_service._get_task_action_url(t)
    weekly_schedule = current_app.planner_service.get_weekly_tasks(current_user.id)
    all_plans = current_app.db_adapter.get_user_study_plans(current_user.id)
    user_subjects = current_app.subject_service.get_user_subjects(current_user.id)
    
    # Phase 6: Planner dashboard meta & missed task catch-up
    planner_meta = current_app.planner_service.get_planner_dashboard_meta(current_user.id)
    missed_tasks = current_app.db_adapter.get_missed_study_tasks(current_user.id, plan_id=active_plan['id'] if active_plan else None)
    for t in missed_tasks:
        t['action_url'] = current_app.planner_service._get_task_action_url(t)

    return render_template(
        'planner/index.html',
        active_nav='planner',
        active_plan=active_plan,
        plan_details=plan_details,
        today_tasks=today_tasks,
        weekly_tasks=upcoming_tasks,
        weekly_schedule=weekly_schedule,
        all_plans=all_plans,
        subjects=user_subjects,
        planner_meta=planner_meta,
        missed_tasks=missed_tasks
    )

@main_bp.route('/planner/create', methods=['GET', 'POST'])
@login_required
def planner_create():
    """Create a new adaptive study plan respecting daily constraints and high-priority topics."""
    user_subjects = current_app.subject_service.get_user_subjects(current_user.id)

    if request.method == 'GET':
        return render_template(
            'planner/create.html',
            active_nav='planner',
            subjects=user_subjects
        )

    # POST handling
    subject_raw = request.form.get('subject_id', '').strip()
    title = request.form.get('title', '').strip()
    exam_date = request.form.get('exam_date', '').strip()
    daily_hours = request.form.get('daily_hours', type=float)
    study_days = request.form.getlist('study_days')
    plan_strategy = request.form.get('plan_strategy', 'balanced').strip()

    if not exam_date:
        flash("Target exam date is required.", "warning")
        return redirect(url_for('main.planner_create'))

    # Determine scope and validate subject selection
    if subject_raw in ('', 'all', '0'):
        scope_type = 'all_subjects'
        subject_id = None
        if not user_subjects:
            flash("You do not have any enrolled subjects. Please add a subject before creating a comprehensive study plan.", "warning")
            return redirect(url_for('main.planner_create'))
    else:
        try:
            subject_id = int(subject_raw)
            if subject_id <= 0:
                raise ValueError()
        except (ValueError, TypeError):
            flash(f"Invalid subject selection '{subject_raw}'. Please select a valid subject or choose 'All Subjects'.", "danger")
            return redirect(url_for('main.planner_create'))

        if not current_app.db_adapter.validate_ownership(current_user.id, subject_id=subject_id):
            flash("Invalid subject selection. Subject does not belong to your account.", "danger")
            return redirect(url_for('main.planner_create'))
        scope_type = 'single_subject'

    try:
        plan = current_app.planner_service.create_study_plan(
            user_id=current_user.id,
            subject_id=subject_id,
            scope_type=scope_type,
            title=title or "Exam Preparation Sprint",
            exam_date=exam_date,
            daily_hours=daily_hours or getattr(current_user, 'study_hours_per_day', 2.0) or 2.0,
            study_days=study_days if study_days else None,
            plan_strategy=plan_strategy
        )
        task_count = len(plan.get('tasks', []))
        flash(f"Personalised study plan '{plan['title']}' created with {task_count} structured tasks!", "success")
        return redirect(url_for('main.planner'))
    except (ValueError, PermissionError) as e:
        flash(str(e), "danger")
        return redirect(url_for('main.planner_create'))
    except Exception as e:
        flash(f"Plan generation failed: {str(e)}", "danger")
        return redirect(url_for('main.planner_create'))

@main_bp.route('/planner/rebalance', methods=['POST'])
@login_required
def planner_rebalance():
    """Catch up and rebalance missed study tasks across upcoming days."""
    res = current_app.planner_service.rebalance_missed_tasks(current_user.id)
    flash(res.get('message', 'Timetable rebalanced successfully.'), "success" if res.get('rebalanced_count', 0) > 0 else "info")
    return redirect(url_for('main.planner'))

@main_bp.route('/api/planner/rebalance', methods=['POST'])
@login_required
def api_planner_rebalance():
    """API endpoint to rebalance missed study tasks."""
    try:
        res = current_app.planner_service.rebalance_missed_tasks(current_user.id)
        return jsonify(res)
    except Exception as e:
        return jsonify({"status": "error", "message": str(e)}), 400

@main_bp.route('/api/planner/task/<int:task_id>/toggle', methods=['POST'])
@login_required
def api_planner_task_toggle(task_id: int):
    """Toggle completion status of a study task."""
    try:
        updated = current_app.planner_service.toggle_task_completion(task_id, current_user.id)
        return jsonify({"success": True, "task": updated})
    except PermissionError:
        return jsonify({"success": False, "error": "Unauthorized"}), 403
    except Exception as e:
        return jsonify({"success": False, "error": str(e)}), 400

@main_bp.route('/planner/task/<int:task_id>/toggle', methods=['POST'])
@login_required
def planner_task_toggle(task_id: int):
    """Standard form POST toggle for study task."""
    try:
        current_app.planner_service.toggle_task_completion(task_id, current_user.id)
    except Exception as e:
        flash(f"Failed to toggle task: {str(e)}", "danger")
    return redirect(url_for('main.planner'))

@main_bp.route('/api/planner/task/<int:task_id>/reschedule', methods=['POST'])
@login_required
def api_planner_task_reschedule(task_id: int):
    """Reschedule a study task to a new target date."""
    data = request.get_json(silent=True) or request.form
    new_date = data.get('scheduled_date', '').strip()
    if not new_date:
        return jsonify({"success": False, "error": "Missing scheduled_date"}), 400

    try:
        updated = current_app.planner_service.reschedule_task(task_id, current_user.id, new_date)
        return jsonify({"success": True, "task": updated})
    except PermissionError:
        return jsonify({"success": False, "error": "Unauthorized"}), 403
    except Exception as e:
        return jsonify({"success": False, "error": str(e)}), 400

# =============================================================================
# Progress & Analytics Dashboard
# =============================================================================

@main_bp.route('/analytics')
@login_required
def analytics():
    """In-depth student study velocity, quiz score trends, and mastery analytics."""
    subject_id = request.args.get('subject_id', type=int)
    user_subjects = current_app.subject_service.get_user_subjects(current_user.id)
    metrics = current_app.db_adapter.get_user_analytics_metrics(current_user.id, subject_id=subject_id)
    radar_data = current_app.db_adapter.get_mastery_radar_data(current_user.id, subject_id=subject_id)
    score_trends = current_app.db_adapter.get_quiz_score_trend(current_user.id, limit=10)
    recent_attempts = current_app.quiz_service.get_user_quiz_attempts(current_user.id, limit=5)
    
    # Phase 6: Study streak, hours breakdown, syllabus overview
    streak = current_app.db_adapter.get_study_streak(current_user.id)
    hours_breakdown = current_app.db_adapter.get_study_hours_breakdown(current_user.id, days=14)
    syllabus_overview = current_app.db_adapter.get_syllabus_completion_overview(current_user.id)

    return render_template(
        'analytics/index.html',
        active_nav='analytics',
        metrics=metrics,
        radar_data=radar_data,
        score_trends=score_trends,
        recent_attempts=recent_attempts,
        subjects=user_subjects,
        selected_subject_id=subject_id,
        streak=streak,
        hours_breakdown=hours_breakdown,
        syllabus_overview=syllabus_overview
    )

@main_bp.route('/api/analytics/hours')
@login_required
def api_analytics_hours():
    """Daily planned vs completed study hours breakdown."""
    data = current_app.db_adapter.get_study_hours_breakdown(current_user.id, days=14)
    return jsonify(data)

@main_bp.route('/api/analytics/syllabus')
@login_required
def api_analytics_syllabus():
    """Syllabus completion overview by enrolled subject."""
    data = current_app.db_adapter.get_syllabus_completion_overview(current_user.id)
    return jsonify(data)

@main_bp.route('/api/analytics/trend')
@login_required
def api_analytics_trend():
    """Quiz score trend data for Chart.js line graph."""
    trends = current_app.db_adapter.get_quiz_score_trend(current_user.id, limit=15)
    return jsonify(trends)

@main_bp.route('/api/analytics/mastery')
@login_required
def api_analytics_mastery():
    """Mastery radar/bar data for Chart.js."""
    subject_id = request.args.get('subject_id', type=int)
    data = current_app.db_adapter.get_mastery_radar_data(current_user.id, subject_id=subject_id)
    return jsonify(data)

@main_bp.route('/settings')
@login_required
def settings():
    return redirect(url_for('auth.profile'))

