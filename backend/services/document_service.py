import uuid
import re
import hashlib
from typing import Dict, Any, List, Optional, Tuple, BinaryIO
import pdfplumber
from werkzeug.utils import secure_filename
from backend.adapters.database.base import BaseDatabaseAdapter
from backend.adapters.storage.base import BaseStorageAdapter
from backend.utils.validators import sanitize_text

MAX_FILE_SIZE_BYTES = 25 * 1024 * 1024  # 25 MB
ALLOWED_DOCUMENT_TYPES = {
    'syllabus': 'Syllabus',
    'notes': 'Class Notes',
    'pyq': 'Previous Year Question Paper (PYQ)',
    'reference': 'Reference Material / Textbook',
    'other': 'Other Academic PDF'
}

class DocumentProcessingError(Exception):
    """Custom exception raised during PDF validation or extraction failures."""
    pass

class DuplicateDocumentError(Exception):
    """Custom exception raised when identical PDF content is uploaded to the same subject."""
    pass

class DocumentService:
    """Service layer coordinating secure PDF uploads, pdfplumber extraction, chunking, and storage."""

    def __init__(self, db_adapter: BaseDatabaseAdapter, storage_adapter: BaseStorageAdapter, ai_adapter=None):
        self.db = db_adapter
        self.storage = storage_adapter
        self.ai_adapter = ai_adapter

    def upload_document(
        self,
        user_id: int,
        subject_id: int,
        file_stream: BinaryIO,
        filename: str,
        title: str,
        document_type: str = 'notes',
        academic_year: str = ''
    ) -> Dict[str, Any]:
        """Validate, store, extract, and index a PDF document."""
        # 1. Subject Ownership Verification
        subject = self.db.get_subject_by_id(subject_id, user_id)
        if not subject:
            raise PermissionError("Access denied: Selected subject does not belong to your account.")

        # 2. File Validation
        clean_original_name = sanitize_text(filename, 150)
        clean_title = sanitize_text(title, 150) or clean_original_name.rsplit('.', 1)[0]
        clean_doc_type = document_type if document_type in ALLOWED_DOCUMENT_TYPES else 'notes'
        clean_academic_year = sanitize_text(academic_year, 20)

        lower_name = clean_original_name.lower()
        allowed_extensions = ('.pdf', '.png', '.jpg', '.jpeg', '.webp')
        if not filename or not any(lower_name.endswith(ext) for ext in allowed_extensions):
            raise DocumentProcessingError("Invalid file format. Only PDF documents and image files (.pdf, .png, .jpg, .jpeg) are supported.")

        # Read content to check file size and magic bytes
        file_bytes = file_stream.read()
        file_size = len(file_bytes)
        if file_size == 0:
            raise DocumentProcessingError("The uploaded file is empty (0 bytes).")
        if file_size > MAX_FILE_SIZE_BYTES:
            raise DocumentProcessingError(f"File size exceeds maximum allowed limit of {MAX_FILE_SIZE_BYTES // (1024 * 1024)}MB.")

        # Convert image to standardized PDF if uploaded as image
        if any(lower_name.endswith(img_ext) for img_ext in ('.png', '.jpg', '.jpeg', '.webp')):
            try:
                import io
                from PIL import Image
                image = Image.open(io.BytesIO(file_bytes))
                pdf_buffer = io.BytesIO()
                image.convert('RGB').save(pdf_buffer, format='PDF')
                file_bytes = pdf_buffer.getvalue()
                file_size = len(file_bytes)
            except Exception as img_err:
                raise DocumentProcessingError(f"Could not process image document: {str(img_err)}")

        # Verify PDF header magic bytes '%PDF'
        if not file_bytes.startswith(b'%PDF'):
            raise DocumentProcessingError("Security validation failed: File content does not match standard PDF binary signature.")

        # 3. Duplicate PDF Detection via SHA-256 Content Hash
        file_hash = hashlib.sha256(file_bytes).hexdigest()
        existing_doc = self.db.find_study_material_by_hash(user_id, subject_id, file_hash)
        if existing_doc:
            raise DuplicateDocumentError("This PDF has already been uploaded to this subject.")

        # 4. Secure Unique Storage Path
        unique_id = uuid.uuid4().hex[:12]
        safe_base_name = secure_filename(clean_original_name) or "document.pdf"
        unique_filename = f"{unique_id}_{safe_base_name}"
        relative_storage_path = f"materials/{user_id}/{unique_filename}"

        # Persist through storage adapter
        saved_path = self.storage.save_file(file_bytes, relative_storage_path)

        # 5. Create Initial Database Record
        material_data = {
            "user_id": user_id,
            "subject_id": subject_id,
            "filename": unique_filename,
            "original_name": clean_original_name,
            "file_type": "pdf",
            "file_size": file_size,
            "storage_path": saved_path,
            "file_hash": file_hash,
            "processed_status": "processing",
            "title": clean_title,
            "document_type": clean_doc_type,
            "academic_year": clean_academic_year,
            "ocr_needed": 0,
            "error_message": ""
        }
        material = self.db.create_study_material(material_data)
        material_id = material['id']

        # 6. Extract Text & Chunking
        try:
            self._process_pdf_and_chunk(material_id, user_id, subject_id, file_bytes)
            return self.db.get_study_material_by_id(material_id, user_id)
        except Exception as e:
            self.db.update_study_material(material_id, {
                "processed_status": "failed",
                "error_message": str(e)
            })
            raise

    def _process_pdf_and_chunk(self, material_id: int, user_id: int, subject_id: int, file_bytes: bytes) -> None:
        """Extract text with pdfplumber, assess text density for OCR, create chunks, and index."""
        import io
        pdf_stream = io.BytesIO(file_bytes)
        
        pages_data: List[Dict[str, Any]] = []
        total_extracted_chars = 0

        try:
            with pdfplumber.open(pdf_stream) as pdf:
                page_count = len(pdf.pages)
                if page_count == 0:
                    self.db.update_study_material(material_id, {
                        "processed_status": "failed",
                        "page_count": 0,
                        "chunk_count": 0,
                        "error_message": "PDF contains no readable pages."
                    })
                    return

                for page_idx, page in enumerate(pdf.pages, start=1):
                    page_text = page.extract_text() or ""
                    clean_text = self._clean_text(page_text)
                    char_count = len(clean_text)
                    total_extracted_chars += char_count

                    pages_data.append({
                        "page_number": page_idx,
                        "text": clean_text,
                        "char_count": char_count
                    })
        except Exception as err:
            self.db.update_study_material(material_id, {
                "processed_status": "failed",
                "page_count": 0,
                "chunk_count": 0,
                "error_message": f"Corrupted or unreadable PDF: {str(err)}"
            })
            return

        # Scanned / Image-only PDF Detection (OCR requirement)
        avg_chars_per_page = total_extracted_chars / max(1, len(pages_data))
        if total_extracted_chars < 50 or avg_chars_per_page < 20:
            self.db.update_study_material(material_id, {
                "processed_status": "failed",
                "page_count": len(pages_data),
                "chunk_count": 0,
                "ocr_needed": 1,
                "error_message": "This document contains scanned images with little or no extractable text. OCR is required to read this document."
            })
            return

        # 6. Chunking
        chunks = self._generate_chunks(pages_data)
        # Clear any prior chunks for this material (safe for retry/reprocessing)
        self.db.delete_chunks_by_material(material_id)
        saved_chunk_count = self.db.save_document_chunks(material_id, user_id, subject_id, chunks)

        # 7. Update status to completed
        self.db.update_study_material(material_id, {
            "processed_status": "completed",
            "page_count": len(pages_data),
            "chunk_count": saved_chunk_count,
            "ocr_needed": 0,
            "error_message": ""
        })

    def _clean_text(self, text: str) -> str:
        """Normalize line breaks, strip repeated whitespace, and clean unicode artifacts."""
        if not text:
            return ""
        # Replace non-breaking spaces and tabs
        text = text.replace('\xa0', ' ').replace('\t', ' ')
        # Collapse multiple blank lines to at most two
        text = re.sub(r'\n{3,}', '\n\n', text)
        # Collapse multiple spaces to single space
        text = re.sub(r'[ ]{2,}', ' ', text)
        return text.strip()

    def _generate_chunks(self, pages_data: List[Dict[str, Any]], target_words: int = 350, overlap_words: int = 50) -> List[Dict[str, Any]]:
        """
        Divide document text into meaningful chunks targeting 300-500 words per chunk.
        Preserves page numbers, chunk order, and sliding overlap.
        """
        chunks: List[Dict[str, Any]] = []
        chunk_idx = 0

        for page_info in pages_data:
            page_num = page_info['page_number']
            page_text = page_info['text']
            if not page_text:
                continue

            words = page_text.split()
            if not words:
                continue

            # If page text is under 450 words, preserve as a cohesive single chunk
            if len(words) <= 450:
                chunks.append({
                    "page_number": page_num,
                    "chunk_index": chunk_idx,
                    "content": page_text
                })
                chunk_idx += 1
                continue

            # Otherwise, use sliding window over words
            start = 0
            while start < len(words):
                end = min(start + target_words, len(words))
                chunk_words = words[start:end]
                chunk_content = " ".join(chunk_words)

                chunks.append({
                    "page_number": page_num,
                    "chunk_index": chunk_idx,
                    "content": chunk_content
                })
                chunk_idx += 1

                if end >= len(words):
                    break
                start += (target_words - overlap_words)

        return chunks

    def get_user_materials(
        self,
        user_id: int,
        subject_id: Optional[int] = None,
        document_type: Optional[str] = None,
        search_query: Optional[str] = None
    ) -> List[Dict[str, Any]]:
        """Retrieve user's uploaded materials with optional filters."""
        return self.db.get_user_study_materials(
            user_id=user_id,
            subject_id=subject_id,
            document_type=document_type,
            search=search_query
        )

    def get_material_detail(self, material_id: int, user_id: int) -> Optional[Dict[str, Any]]:
        return self.db.get_study_material_by_id(material_id, user_id)

    def delete_material(self, material_id: int, user_id: int) -> bool:
        """Verify ownership, delete file from storage, remove chunks, and delete DB record."""
        material = self.db.get_study_material_by_id(material_id, user_id)
        if not material:
            return False

        # 1. Delete physical file via storage adapter
        try:
            self.storage.delete_file(material['storage_path'])
        except Exception:
            pass  # Even if file was missing on disk, proceed with DB cleanup

        # 2. Delete document chunks
        self.db.delete_chunks_by_material(material_id)

        # 3. Delete database record
        return self.db.delete_study_material(material_id, user_id)

    def get_material_file_content(self, material_id: int, user_id: int) -> Tuple[bytes, str]:
        """Fetch raw PDF binary for download or preview while asserting tenant ownership."""
        material = self.db.get_study_material_by_id(material_id, user_id)
        if not material:
            raise PermissionError("Access denied: Document does not exist or belongs to another student.")

        file_bytes = self.storage.retrieve_file(material['storage_path'])
        return file_bytes, material['original_name']
