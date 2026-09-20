"""Persisted, student-scoped source chunks used for retrieval after restarts."""
from datetime import datetime
from typing import Optional
from sqlmodel import SQLModel, Field


class RAGChunk(SQLModel, table=True):
    __tablename__ = "rag_chunks"

    id: str = Field(primary_key=True)
    student_id: str = Field(index=True, foreign_key="students.id")
    document_id: str = Field(index=True, foreign_key="documents.id")
    position: int = Field(index=True)
    title: str
    content: str
    created_at: datetime = Field(default_factory=datetime.utcnow)
