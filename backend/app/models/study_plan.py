"""Persistent student-owned study plans and completion state."""
from datetime import datetime
from typing import Optional
from sqlmodel import SQLModel, Field


class StudyPlan(SQLModel, table=True):
    __tablename__ = "study_plans"

    id: str = Field(primary_key=True)
    student_id: str = Field(index=True, foreign_key="students.id")
    exam_date: Optional[str] = Field(default=None)
    hours_per_day: float = Field(default=2.0)
    summary: str
    created_at: datetime = Field(default_factory=datetime.utcnow)


class StudyPlanTask(SQLModel, table=True):
    __tablename__ = "study_plan_tasks"

    id: str = Field(primary_key=True)
    plan_id: str = Field(index=True, foreign_key="study_plans.id")
    day_number: int = Field(index=True)
    focus: str
    task: str
    duration_minutes: int = Field(default=0)
    task_type: str = Field(default="review")
    completed: bool = Field(default=False)
    completed_at: Optional[datetime] = Field(default=None)
