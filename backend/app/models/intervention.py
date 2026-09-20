from datetime import datetime
from typing import Optional
from sqlmodel import SQLModel, Field

class Intervention(SQLModel, table=True):
    __tablename__ = "interventions"
    
    id: str = Field(primary_key=True)
    attempt_id: str = Field(index=True, foreign_key="attempts.id")
    concept_id: str = Field(index=True, foreign_key="concepts.id")
    misconception_id: Optional[str] = Field(default=None)
    explanation: str = Field(default="")
    worked_example: str = Field(default="")
    grounding_references: str = Field(default="[]")  # JSON encoded list of source citations
    follow_up_question: str = Field(default="")
    reassessment_answer: Optional[str] = Field(default=None)
    is_resolved: bool = Field(default=False)
    resolved_at: Optional[datetime] = Field(default=None)
    created_at: datetime = Field(default_factory=datetime.utcnow)
