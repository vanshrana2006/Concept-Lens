"""
Document / Evidence upload and management API routes for ConceptLens AI.
Students upload any learning evidence — documents, images, audio, video, or code.
Heavy jobs (audio, video) are processed in the background; the frontend polls
GET /documents/{id}/status until the record reaches "ready" or "failed".

Status lifecycle:  pending → processing → ready | failed
"""
import mimetypes
import os
import re
import uuid
from datetime import datetime
from typing import Optional

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, Response, UploadFile, File, Form
from sqlmodel import Session, select

from app.core.auth import get_current_student_id
from app.core.config import settings
from app.db import engine, get_session
from app.models.document import Document
from app.services.evidence_processor import evidence_processor
from app.services.rag_pipeline import rag_pipeline
from app.services.storage_service import storage_service

router = APIRouter(prefix="/documents", tags=["Documents"])

# ---------------------------------------------------------------------------
# Per-modality size limits (MB).  Centralised — never scattered in views.
# ---------------------------------------------------------------------------
MODALITY_SIZE_LIMITS_MB: dict = {
    "document": 50,
    "image": 25,
    "audio": 100,
    "video": settings.MAX_FILE_SIZE_MB,  # from config, default 100 MB
    "other": 25,
}


def _size_limit_mb(modality: str) -> int:
    return MODALITY_SIZE_LIMITS_MB.get(modality, 25)


# ---------------------------------------------------------------------------
# Background processing task
# ---------------------------------------------------------------------------

def _process_evidence_in_background(
    document_id: str,
    file_bytes: bytes,
    filename: str,
    stored_filename: str,
    storage_url: Optional[str],
    student_id: str,
) -> None:
    """
    Runs in a FastAPI BackgroundTask.
    Re-opens its own DB session using the shared engine.
    """
    with Session(engine) as session:
        doc = session.get(Document, document_id)
        if not doc:
            return

        try:
            doc.status = "processing"
            session.add(doc)
            session.commit()

            extracted_text, modality, mime_type, confidence, duration_seconds = (
                evidence_processor.process(file_bytes, filename, "")
            )

            if not extracted_text.strip():
                raise ValueError("No content could be extracted from this file.")

            title = filename.rsplit(".", 1)[0].replace("_", " ").replace("-", " ").title()
            chunk_count = rag_pipeline.index_student_document(
                document_id=document_id,
                student_id=student_id,
                text=extracted_text,
                title=title,
            )

            doc.status = "ready"
            doc.modality = modality
            doc.mime_type = mime_type
            doc.transcript_confidence = round(confidence, 3) if confidence else None
            doc.duration_seconds = duration_seconds
            doc.chunk_count = chunk_count
            doc.processed_at = datetime.utcnow()
            doc.error_message = None
            session.add(doc)
            session.commit()

        except Exception as e:
            doc.status = "failed"
            doc.error_message = str(e)[:500]
            session.add(doc)
            session.commit()

            storage_service.delete_file(stored_filename, storage_url)
            rag_pipeline.remove_student_document(
                document_id=document_id, student_id=student_id
            )


# ---------------------------------------------------------------------------
# Routes
# ---------------------------------------------------------------------------

@router.post("/upload")
async def upload_evidence(
    background_tasks: BackgroundTasks,
    file: UploadFile = File(...),
    subject: Optional[str] = Form(None),
    student_id: str = Depends(get_current_student_id),
    session: Session = Depends(get_session),
):
    """
    Upload any learning evidence: document, image, audio, video, or code file.

    Documents return immediately as "ready".
    Audio and video are accepted instantly (status: "pending") and processed in
    the background — poll GET /documents/{id}/status until ready.
    """
    if not file.filename:
        raise HTTPException(status_code=400, detail="No file provided.")

    fname_lower = file.filename.lower()
    ext = os.path.splitext(fname_lower)[1]

    if not evidence_processor.is_supported(file.filename):
        raise HTTPException(
            status_code=400,
            detail=(
                f"File type '{ext}' is not supported. "
                "Accepted: PDF, DOCX, PPTX, TXT, MD, "
                "PNG, JPG, WEBP (images), "
                "MP3, WAV, M4A, OGG, WEBM (audio), "
                "MP4, MOV, MKV, AVI (video), "
                "and common code/data files (.py, .js, .ts, .csv, .json…)."
            ),
        )

    # Read file bytes
    file_bytes = await file.read()
    if not file_bytes:
        raise HTTPException(status_code=400, detail="Uploaded file is empty.")

    file_size_kb = len(file_bytes) / 1024
    modality_hint = evidence_processor.detect_modality(file.filename)
    size_limit_mb = _size_limit_mb(modality_hint)

    if file_size_kb > size_limit_mb * 1024:
        raise HTTPException(
            status_code=400,
            detail=f"File is too large. Maximum size for {modality_hint} files is {size_limit_mb} MB.",
        )

    # Persist file (Vercel Blob in production if configured, or local UPLOAD_DIR)
    document_id = f"doc_{uuid.uuid4().hex[:12]}"
    safe_name = re.sub(r"[^a-zA-Z0-9._-]", "_", os.path.basename(file.filename))
    stored_filename = f"{document_id}_{safe_name}"
    guessed_mime = file.content_type or mimetypes.guess_type(file.filename)[0] or "application/octet-stream"

    try:
        storage_url = storage_service.save_file(
            stored_filename=stored_filename,
            file_bytes=file_bytes,
            student_id=student_id,
            content_type=guessed_mime,
        )
    except Exception as exc:
        raise HTTPException(
            status_code=503,
            detail="Could not store uploaded file. Please try again shortly.",
        ) from exc

    # Create DB record
    file_type = ext.lstrip(".")
    doc_record = Document(
        id=document_id,
        student_id=student_id,
        original_filename=os.path.basename(file.filename),
        stored_filename=stored_filename,
        storage_url=storage_url,
        file_type=file_type,
        modality=modality_hint,
        mime_type=guessed_mime,
        file_size_kb=round(file_size_kb, 1),
        status="pending",
        subject=subject,
    )
    session.add(doc_record)
    session.commit()
    session.refresh(doc_record)

    # Decide: synchronous (documents/images/other) vs background (audio/video)
    is_heavy = modality_hint in ("audio", "video")

    if is_heavy:
        background_tasks.add_task(
            _process_evidence_in_background,
            document_id=document_id,
            file_bytes=file_bytes,
            filename=file.filename,
            stored_filename=stored_filename,
            storage_url=storage_url,
            student_id=student_id,
        )
        return {
            "status": "pending",
            "document_id": document_id,
            "filename": doc_record.original_filename,
            "file_type": file_type,
            "modality": modality_hint,
            "file_size_kb": round(file_size_kb, 1),
            "subject": subject,
            "message": (
                f"✓ Your {modality_hint} file has been received and is being transcribed. "
                "Poll GET /documents/{id}/status to check progress."
            ),
        }
    else:
        try:
            extracted_text, modality, mime_type, confidence, duration_seconds = (
                evidence_processor.process(file_bytes, file.filename, "")
            )

            if not extracted_text.strip():
                raise ValueError("No content could be extracted from this file.")

            title = doc_record.original_filename.rsplit(".", 1)[0].replace("_", " ").replace("-", " ").title()
            chunk_count = rag_pipeline.index_student_document(
                document_id=document_id,
                student_id=student_id,
                text=extracted_text,
                title=title,
            )

            doc_record.status = "ready"
            doc_record.modality = modality
            doc_record.mime_type = mime_type
            doc_record.transcript_confidence = round(confidence, 3) if confidence else None
            doc_record.duration_seconds = duration_seconds
            doc_record.chunk_count = chunk_count
            doc_record.processed_at = datetime.utcnow()
            session.add(doc_record)
            session.commit()
            session.refresh(doc_record)

            return {
                "status": "ready",
                "document_id": document_id,
                "filename": doc_record.original_filename,
                "file_type": file_type,
                "modality": modality,
                "file_size_kb": round(file_size_kb, 1),
                "chunks_indexed": chunk_count,
                "subject": subject,
                "message": (
                    f"✓ Your {modality} has been processed and is ready. "
                    f"{chunk_count} sections were indexed into your AI knowledge base."
                ),
            }

        except Exception as e:
            doc_record.status = "failed"
            doc_record.error_message = str(e)[:500]
            session.add(doc_record)
            session.commit()

            storage_service.delete_file(stored_filename, storage_url)
            rag_pipeline.remove_student_document(document_id=document_id, student_id=student_id)

            raise HTTPException(
                status_code=422,
                detail=str(e),
            )


@router.get("/{document_id}/status")
def get_document_status(
    document_id: str,
    student_id: str = Depends(get_current_student_id),
    session: Session = Depends(get_session),
):
    """
    Poll the processing status of an evidence record.
    Returns the current status and, when ready, the chunk count.
    """
    doc = session.get(Document, document_id)
    if not doc:
        raise HTTPException(status_code=404, detail="Document not found.")
    if doc.student_id != student_id:
        raise HTTPException(status_code=403, detail="You can only access your own documents.")

    return {
        "document_id": doc.id,
        "filename": doc.original_filename,
        "modality": doc.modality,
        "status": doc.status,
        "chunk_count": doc.chunk_count,
        "duration_seconds": doc.duration_seconds,
        "transcript_confidence": doc.transcript_confidence,
        "error_message": doc.error_message,
        "processed_at": doc.processed_at.isoformat() if doc.processed_at else None,
    }


@router.get("/")
def list_documents(
    student_id: str = Depends(get_current_student_id),
    session: Session = Depends(get_session),
):
    """List all uploaded evidence for the current student."""
    docs = session.exec(
        select(Document)
        .where(Document.student_id == student_id)
        .order_by(Document.created_at.desc())
    ).all()

    return {
        "total_documents": len(docs),
        "documents": [
            {
                "document_id": d.id,
                "filename": d.original_filename,
                "file_type": d.file_type,
                "modality": d.modality,
                "mime_type": d.mime_type,
                "duration_seconds": d.duration_seconds,
                "transcript_confidence": d.transcript_confidence,
                "file_size_kb": d.file_size_kb,
                "status": d.status,
                "chunk_count": d.chunk_count,
                "subject": d.subject,
                "error_message": d.error_message,
                "uploaded_at": d.created_at.isoformat(),
                "processed_at": d.processed_at.isoformat() if d.processed_at else None,
            }
            for d in docs
        ],
    }


@router.get("/{document_id}/preview")
def preview_document(
    document_id: str,
    student_id: str = Depends(get_current_student_id),
    session: Session = Depends(get_session),
):
    """Serve an uploaded document for authenticated owner-only preview."""
    doc = session.get(Document, document_id)

    if not doc:
        raise HTTPException(status_code=404, detail="Document not found.")

    if doc.student_id != student_id:
        raise HTTPException(
            status_code=403,
            detail="You can only preview your own documents.",
        )

    try:
        file_bytes = storage_service.read_file(doc.stored_filename, doc.storage_url)
    except FileNotFoundError as exc:
        raise HTTPException(status_code=404, detail="Uploaded file not found.") from exc
    except Exception as exc:
        raise HTTPException(status_code=503, detail="Unable to retrieve uploaded file.") from exc

    safe_disp_name = re.sub(r'["\\\r\n]', "_", doc.original_filename)
    return Response(
        content=file_bytes,
        media_type=doc.mime_type or "application/octet-stream",
        headers={
            "Content-Disposition": f'inline; filename="{safe_disp_name}"',
            "Cache-Control": "private, no-store",
        },
    )


@router.delete("/{document_id}")
def delete_document(
    document_id: str,
    student_id: str = Depends(get_current_student_id),
    session: Session = Depends(get_session),
):
    """Delete an uploaded evidence record and remove it from the AI knowledge base."""
    doc = session.get(Document, document_id)
    if not doc:
        raise HTTPException(status_code=404, detail="Document not found.")
    if doc.student_id != student_id:
        raise HTTPException(status_code=403, detail="You can only delete your own documents.")

    rag_pipeline.remove_student_document(document_id=document_id, student_id=student_id)
    storage_service.delete_file(doc.stored_filename, doc.storage_url)

    session.delete(doc)
    session.commit()
    return {"status": "deleted", "document_id": document_id}
