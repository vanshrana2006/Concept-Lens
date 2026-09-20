"""Persistent quiz sessions, generated questions, and evaluated responses."""
from datetime import datetime
from typing import Optional
from sqlmodel import SQLModel, Field


class QuizSession(SQLModel, table=True):
    __tablename__ = "quiz_sessions"

    id: str = Field(primary_key=True)
    student_id: str = Field(index=True, foreign_key="students.id")
    topic: str = Field(index=True)
    subject: Optional[str] = Field(default=None)
    difficulty: str = Field(default="medium")
    total_questions: int = Field(default=0)
    completed: bool = Field(default=False)
    final_score: Optional[float] = Field(default=None)
    created_at: datetime = Field(default_factory=datetime.utcnow)
    completed_at: Optional[datetime] = Field(default=None)


class QuizQuestion(SQLModel, table=True):
    __tablename__ = "quiz_questions"

    id: str = Field(primary_key=True)
    quiz_id: str = Field(index=True, foreign_key="quiz_sessions.id")
    position: int = Field(index=True)
    question: str
    ideal_answer: str
    question_type: str = Field(default="short_answer")
    options_json: Optional[str] = Field(default=None)
    source_references_json: str = Field(default="[]")


class QuizAttempt(SQLModel, table=True):
    __tablename__ = "quiz_attempts"

    id: str = Field(primary_key=True)
    quiz_question_id: str = Field(index=True, foreign_key="quiz_questions.id")
    student_id: str = Field(index=True, foreign_key="students.id")
    answer: str
    is_correct: bool
    score: float
    feedback: str
    evaluation_json: str = Field(default="{}")
    created_at: datetime = Field(default_factory=datetime.utcnow)
