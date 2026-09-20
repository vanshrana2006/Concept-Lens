"""
AI Study Plan generation API for ConceptLens AI.
Generates a personalized day-by-day study plan based on the student's actual weak areas,
uploaded material, and available time.
"""
import json
import re
import uuid
from datetime import datetime
from typing import Optional
from fastapi import APIRouter, HTTPException, Depends
from pydantic import BaseModel
from sqlmodel import Session, select
from app.db import get_session
from app.core.auth import get_current_student_id
from app.models.attempt import Attempt
from app.models.concept import Concept
from app.models.document import Document
from app.models.study_plan import StudyPlan, StudyPlanTask
from app.services.foundry_client import foundry_client
from app.core.config import settings
from app.services.foundry_client import AIServiceUnavailable

router = APIRouter(prefix="/studyplan", tags=["Study Plan"])


class StudyPlanRequest(BaseModel):
    exam_date: Optional[str] = None          # "2026-10-15" format
    available_hours_per_day: float = 2.0     # Hours student can study per day
    subjects: Optional[list] = None          # List of subjects to focus on


@router.post("/generate")
def generate_study_plan(
    payload: StudyPlanRequest,
    student_id: str = Depends(get_current_student_id),
    session: Session = Depends(get_session),
):
    """
    Generate a personalized study plan based on the student's actual performance data.
    Uses real mastery scores to identify weak areas and prioritize study topics.
    """
    # 1. Get real mastery data from attempts
    concepts = session.exec(select(Concept)).all()
    attempts = session.exec(
        select(Attempt).where(Attempt.student_id == student_id)
    ).all()

    # Group attempts by concept
    concept_performance = {}
    for attempt in attempts:
        cid = attempt.concept_id
        if cid not in concept_performance:
            concept_performance[cid] = {"correct": 0, "total": 0, "misconceptions": []}
        concept_performance[cid]["total"] += 1
        if attempt.is_correct:
            concept_performance[cid]["correct"] += 1
        elif attempt.misconception_label:
            concept_performance[cid]["misconceptions"].append(attempt.misconception_label)

    # 2. Build weak/strong concept analysis
    weak_concepts = []
    strong_concepts = []
    untested_concepts = []

    for concept in concepts:
        perf = concept_performance.get(concept.id)
        if not perf:
            untested_concepts.append(concept.name)
        else:
            accuracy = perf["correct"] / perf["total"] if perf["total"] > 0 else 0
            if accuracy < 0.6:
                weak_concepts.append({
                    "name": concept.name,
                    "accuracy": round(accuracy * 100, 1),
                    "common_errors": perf["misconceptions"][:2],
                })
            else:
                strong_concepts.append(concept.name)

    # 3. Get uploaded documents
    docs = session.exec(
        select(Document).where(Document.student_id == student_id, Document.status == "ready")
    ).all()
    uploaded_subjects = list(set(d.subject for d in docs if d.subject))

    # 4. Generate plan with Azure OpenAI
    if payload.available_hours_per_day <= 0 or payload.available_hours_per_day > 16:
        raise HTTPException(status_code=400, detail="Daily study time must be between 0 and 16 hours.")
    try:
        plan = _generate_plan_with_ai(
            weak_concepts=weak_concepts, strong_concepts=strong_concepts,
            untested_concepts=untested_concepts, uploaded_subjects=uploaded_subjects,
            exam_date=payload.exam_date, hours_per_day=payload.available_hours_per_day,
            requested_subjects=payload.subjects,
        )
    except AIServiceUnavailable as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc

    stored_plan = StudyPlan(id=f"plan_{uuid.uuid4().hex[:16]}", student_id=student_id, exam_date=payload.exam_date, hours_per_day=payload.available_hours_per_day, summary=str(plan.get("summary", "")))
    session.add(stored_plan)
    for day_number, day in enumerate(plan.get("days", []), 1):
        for activity in day.get("activities", []):
            match = re.search(r"\d+", str(activity.get("time", "")))
            task_id = f"pt_{uuid.uuid4().hex[:16]}"
            activity["id"] = task_id
            activity["completed"] = False
            session.add(StudyPlanTask(id=task_id, plan_id=stored_plan.id, day_number=day_number, focus=str(day.get("focus", "Study")), task=str(activity.get("task", "Study")), duration_minutes=int(match.group()) if match else 0, task_type=str(activity.get("type", "review"))))
    session.commit()

    return {
        "plan_id": stored_plan.id,
        "plan": plan,
        "based_on": {
            "total_attempts": len(attempts),
            "weak_concepts_count": len(weak_concepts),
            "strong_concepts_count": len(strong_concepts),
            "uploaded_documents": len(docs),
        }
    }


@router.get("/{plan_id}")
def get_study_plan(plan_id: str, student_id: str = Depends(get_current_student_id), session: Session = Depends(get_session)):
    plan = session.get(StudyPlan, plan_id)
    if not plan:
        raise HTTPException(status_code=404, detail="Study plan not found.")
    if plan.student_id != student_id:
        raise HTTPException(status_code=403, detail="You can only access your own study plan.")
    tasks = session.exec(select(StudyPlanTask).where(StudyPlanTask.plan_id == plan_id).order_by(StudyPlanTask.day_number)).all()
    return {"plan_id": plan.id, "summary": plan.summary, "exam_date": plan.exam_date, "hours_per_day": plan.hours_per_day, "tasks": [{"id": t.id, "day_number": t.day_number, "focus": t.focus, "task": t.task, "duration_minutes": t.duration_minutes, "type": t.task_type, "completed": t.completed} for t in tasks]}


@router.post("/tasks/{task_id}/complete")
def set_task_completion(task_id: str, completed: bool = True, student_id: str = Depends(get_current_student_id), session: Session = Depends(get_session)):
    task = session.get(StudyPlanTask, task_id)
    if not task:
        raise HTTPException(status_code=404, detail="Study task not found.")
    plan = session.get(StudyPlan, task.plan_id)
    if not plan or plan.student_id != student_id:
        raise HTTPException(status_code=403, detail="You can only update your own study tasks.")
    task.completed, task.completed_at = completed, datetime.utcnow() if completed else None
    session.add(task)
    session.commit()
    return {"task_id": task.id, "completed": task.completed}


def _generate_plan_with_ai(
    weak_concepts, strong_concepts, untested_concepts,
    uploaded_subjects, exam_date, hours_per_day, requested_subjects
) -> dict:
    """Generate personalized study plan using Azure OpenAI."""
    client = foundry_client._client

    if client:
        try:
            weak_summary = "\n".join([
                f"- {c['name']} (accuracy: {c['accuracy']}%, issues: {', '.join(c['common_errors']) or 'general confusion'})"
                for c in weak_concepts
            ]) or "None identified yet"

            strong_summary = ", ".join(strong_concepts) or "None yet"
            untested_summary = ", ".join(untested_concepts) or "None"
            docs_summary = ", ".join(uploaded_subjects) or "General study material uploaded"

            prompt = (
                f"You are a personalized academic study planner for a student.\n\n"
                f"Student Performance Analysis:\n"
                f"WEAK AREAS (need most attention):\n{weak_summary}\n"
                f"STRONG AREAS (good understanding): {strong_summary}\n"
                f"NOT STUDIED YET: {untested_summary}\n"
                f"UPLOADED STUDY MATERIAL: {docs_summary}\n"
                f"STUDY TIME: {hours_per_day} hours per day\n"
                f"EXAM DATE: {exam_date or 'Not specified — plan for next 2 weeks'}\n"
                f"FOCUS SUBJECTS: {', '.join(requested_subjects) if requested_subjects else 'All available'}\n\n"
                "Create a realistic, day-by-day study plan for the next 7 days. "
                "Prioritize weak areas. Include specific activities (review, practice, quiz). "
                "Keep each day's plan achievable within the available hours.\n\n"
                "Output JSON:\n"
                '{"summary": "1-2 sentence overview", "days": [{"day": "Day 1 — Monday", "focus": "topic", '
                '"activities": [{"time": "30 min", "task": "...", "type": "review|practice|quiz"}], '
                '"tip": "motivational tip"}]}'
            )

            response = client.chat.completions.create(
                model=settings.AZURE_OPENAI_DEPLOYMENT_NAME,
                messages=[{"role": "user", "content": prompt}],
                response_format={"type": "json_object"},
                max_completion_tokens=4000,
            )
            return json.loads(response.choices[0].message.content)
        except Exception as e:
            print(f"[STUDY PLAN ERROR] {type(e).__name__}: {e}")
            raise AIServiceUnavailable("The AI service could not create your study plan. Please try again shortly.") from e
    raise AIServiceUnavailable("AI study plans are not configured. Ask your administrator to configure Azure AI before continuing.")
