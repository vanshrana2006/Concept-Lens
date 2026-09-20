from datetime import datetime
from typing import Optional
from sqlmodel import SQLModel, Field

class Misconception(SQLModel, table=True):
    __tablename__ = "misconceptions"
    
    id: str = Field(primary_key=True)
    concept_id: str = Field(index=True, foreign_key="concepts.id")
    label: str = Field(index=True)
    description: str
    remediation_strategy: str
    trigger_phrases: str = Field(default="[]")  # JSON encoded list of trigger phrases
    created_at: datetime = Field(default_factory=datetime.utcnow)
