from datetime import datetime
from typing import Optional
from sqlmodel import SQLModel, Field

class Attempt(SQLModel, table=True):
    __tablename__ = "attempts"
    
    id: str = Field(primary_key=True)
    student_id: str = Field(index=True, foreign_key="students.id")
    concept_id: str = Field(index=True, foreign_key="concepts.id")
    input_type: str = Field(default="text")  # "text", "image", "diagram", "handwritten"
    raw_content: str = Field(default="")
    normalized_text: str = Field(default="")
    is_correct: bool = Field(default=False)
    misconception_id: Optional[str] = Field(default=None, foreign_key="misconceptions.id")
    misconception_label: Optional[str] = Field(default=None)
    confidence: float = Field(default=0.0)
    reasoning_trace: str = Field(default="")
    evidence_quotes: str = Field(default="[]")  # JSON encoded list of strings
    created_at: datetime = Field(default_factory=datetime.utcnow)
