import json
from typing import List, Optional
from fastapi import APIRouter, HTTPException, Depends
from sqlmodel import Session, select, desc
from app.db import get_session
from app.models.attempt import Attempt
from app.models.concept import Concept
from app.models.student import Student
from app.core.auth import get_current_student_id

router = APIRouter(prefix="/analysis", tags=["Analysis"])


@router.get("/attempts/me")
def get_student_attempts(
    student_id: str = Depends(get_current_student_id),
    concept_id: Optional[str] = None,
    session: Session = Depends(get_session)
):
    """Retrieve all attempt diagnostic traces for a student."""
    query = select(Attempt).where(Attempt.student_id == student_id)
    if concept_id:
        query = query.where(Attempt.concept_id == concept_id)
    query = query.order_by(desc(Attempt.created_at))
    
    attempts = session.exec(query).all()
    results = []
    for att in attempts:
        concept = session.get(Concept, att.concept_id)
        results.append({
            "id": att.id,
            "student_id": att.student_id,
            "concept_id": att.concept_id,
            "concept_name": concept.name if concept else "Concept",
            "input_type": att.input_type,
            "normalized_text": att.normalized_text,
            "is_correct": att.is_correct,
            "misconception_id": att.misconception_id,
            "misconception_label": att.misconception_label,
            "confidence": att.confidence,
            "reasoning_trace": att.reasoning_trace,
            "evidence_quotes": json.loads(att.evidence_quotes) if att.evidence_quotes else [],
            "created_at": att.created_at.isoformat()
        })
    return {"attempts": results}


@router.get("/attempt/{attempt_id}")
def get_attempt_detail(attempt_id: str, student_id: str = Depends(get_current_student_id), session: Session = Depends(get_session)):
    """Fetch full diagnosis details for a single attempt."""
    attempt = session.get(Attempt, attempt_id)
    if not attempt:
        raise HTTPException(status_code=404, detail="Attempt not found.")
    if attempt.student_id != student_id:
        raise HTTPException(status_code=403, detail="You can only access your own attempts.")
    
    concept = session.get(Concept, attempt.concept_id)
    return {
        "id": attempt.id,
        "student_id": attempt.student_id,
        "concept_id": attempt.concept_id,
        "concept_name": concept.name if concept else "Concept",
        "input_type": attempt.input_type,
        "normalized_text": attempt.normalized_text,
        "is_correct": attempt.is_correct,
        "misconception_id": attempt.misconception_id,
        "misconception_label": attempt.misconception_label,
        "confidence": attempt.confidence,
        "reasoning_trace": attempt.reasoning_trace,
        "evidence_quotes": json.loads(attempt.evidence_quotes) if attempt.evidence_quotes else [],
        "created_at": attempt.created_at.isoformat()
    }
