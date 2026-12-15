"""
Document model for tracking student-uploaded study materials.
Each document goes through: pending → processing → ready (or failed).
"""
from datetime import datetime
from typing import Optional
from sqlmodel import SQLModel, Field


class Document(SQLModel, table=True):
    """Tracks an uploaded study document for a student."""
    __tablename__ = "documents"

    id: str = Field(primary_key=True)
    student_id: str = Field(index=True, foreign_key="students.id")
    original_filename: str
    stored_filename: str
    storage_url: Optional[str] = Field(default=None)
    file_type: str  # "pdf", "docx", "pptx", "txt", "md", "image", "audio", "video", "other"
    modality: str = Field(default="document")  # "document" | "image" | "audio" | "video" | "other"
    duration_seconds: Optional[float] = Field(default=None)
    mime_type: Optional[str] = Field(default=None)
    transcript_confidence: Optional[float] = Field(default=None)
    file_size_kb: float = Field(default=0.0)
    status: str = Field(default="pending")  # pending / processing / ready / failed
    chunk_count: int = Field(default=0)
    subject: Optional[str] = Field(default=None)  # student-assigned subject label
    error_message: Optional[str] = Field(default=None)
    created_at: datetime = Field(default_factory=datetime.utcnow)
    processed_at: Optional[datetime] = Field(default=None)
