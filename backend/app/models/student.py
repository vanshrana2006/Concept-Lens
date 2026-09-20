from datetime import datetime
from typing import Optional
from sqlmodel import SQLModel, Field


class Student(SQLModel, table=True):
    """Represents an authenticated student user."""
    __tablename__ = "students"

    id: str = Field(primary_key=True)
    name: str = Field(index=True)
    email: str = Field(unique=True, index=True)
    password_hash: str = Field(default="")
    created_at: datetime = Field(default_factory=datetime.utcnow)
