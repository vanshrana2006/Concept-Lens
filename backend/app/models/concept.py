from datetime import datetime
from typing import Optional
from sqlmodel import SQLModel, Field

class Concept(SQLModel, table=True):
    __tablename__ = "concepts"
    
    id: str = Field(primary_key=True)
    name: str = Field(index=True)
    subject: str = Field(default="Object-Oriented Programming & Systems", index=True)
    description: str = Field(default="")
    mastery_threshold: float = Field(default=0.85)
    default_question: str = Field(default="")
    created_at: datetime = Field(default_factory=datetime.utcnow)
