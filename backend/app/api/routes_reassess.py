from fastapi import APIRouter, HTTPException, Depends
from pydantic import BaseModel
from app.services.intervention_engine import intervention_engine
from app.core.auth import get_current_student_id

router = APIRouter(prefix="/reassess", tags=["Reassessment"])


class ReassessmentSubmission(BaseModel):
    intervention_id: str
    answer: str


@router.post("/evaluate")
def evaluate_reassessment(payload: ReassessmentSubmission, student_id: str = Depends(get_current_student_id)):
    """Evaluate a student's answer to the follow-up reassessment question to confirm misconception resolution."""
    if not payload.answer.strip():
        raise HTTPException(status_code=400, detail="Answer cannot be empty.")
        
    try:
        result = intervention_engine.evaluate_reassessment(
            intervention_id=payload.intervention_id,
            student_answer=payload.answer,
            student_id=student_id,
        )
        return {
            "status": "success",
            "data": result
        }
    except ValueError as e:
        raise HTTPException(status_code=404, detail=str(e))
    except PermissionError as e:
        raise HTTPException(status_code=403, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=500, detail="Evaluation failed. Please try again.") from e
