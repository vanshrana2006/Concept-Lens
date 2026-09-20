import json
import uuid
from datetime import datetime
from typing import Dict, Any, Optional
from sqlmodel import Session, select
from app.db import engine
from app.models.attempt import Attempt
from app.models.concept import Concept
from app.models.misconception import Misconception
from app.models.intervention import Intervention
from app.services.rag_pipeline import rag_pipeline
from app.services.foundry_client import foundry_client


class InterventionEngine:
    """
    Targeted Remediation & Reassessment Engine.
    Generates grounded micro-interventions, worked examples, and validates misconception resolution.
    """

    def generate_intervention_for_attempt(self, attempt_id: str, student_id: str) -> Dict[str, Any]:
        with Session(engine) as session:
            attempt = session.get(Attempt, attempt_id)
            if not attempt:
                raise ValueError(f"Attempt with ID {attempt_id} not found.")
            if attempt.student_id != student_id:
                raise PermissionError("You can only use interventions created from your own answers.")

            # Check if an intervention already exists for this attempt
            statement = select(Intervention).where(Intervention.attempt_id == attempt_id)
            existing = session.exec(statement).first()
            if existing:
                return self._format_intervention(existing, attempt)

            concept = session.get(Concept, attempt.concept_id)
            concept_name = concept.name if concept else "Core Programming Concept"

            misconception = None
            remediation_strategy = None
            if attempt.misconception_id:
                misconception = session.get(Misconception, attempt.misconception_id)
                if misconception:
                    remediation_strategy = misconception.remediation_strategy

            # Retrieve grounding chunks
            grounding_chunks = rag_pipeline.retrieve_grounding_chunks(
                query=f"{concept_name} {attempt.misconception_label or ''}",
                concept_id=attempt.concept_id,
                top_k=2
            )

            # Generate remediation + worked example
            remediation_data = foundry_client.generate_intervention(
                concept_name=concept_name,
                misconception_label=attempt.misconception_label,
                grounding_chunks=grounding_chunks,
                remediation_strategy=remediation_strategy
            )

            # Generate reassessment question
            reassess_data = foundry_client.generate_reassessment(
                concept_name=concept_name,
                misconception_label=attempt.misconception_label
            )

            intervention_id = f"intv_{uuid.uuid4().hex[:10]}"
            intervention = Intervention(
                id=intervention_id,
                attempt_id=attempt.id,
                concept_id=attempt.concept_id,
                misconception_id=attempt.misconception_id,
                explanation=remediation_data.get("explanation", ""),
                worked_example=remediation_data.get("worked_example", ""),
                grounding_references=json.dumps([c.get("title") for c in grounding_chunks]),
                follow_up_question=reassess_data.get("question", ""),
                is_resolved=False
            )
            session.add(intervention)
            session.commit()
            session.refresh(intervention)

            return self._format_intervention(intervention, attempt)

    def evaluate_reassessment(self, intervention_id: str, student_answer: str, student_id: str) -> Dict[str, Any]:
        with Session(engine) as session:
            intervention = session.get(Intervention, intervention_id)
            if not intervention:
                raise ValueError(f"Intervention with ID {intervention_id} not found.")

            attempt = session.get(Attempt, intervention.attempt_id)
            if not attempt or attempt.student_id != student_id:
                raise PermissionError("You can only answer your own reassessment.")
            
            result = foundry_client.grade_reassessment(
                question=intervention.follow_up_question,
                student_answer=student_answer,
                misconception_label=attempt.misconception_label if attempt else None
            )

            intervention.reassessment_answer = student_answer
            intervention.is_resolved = result.get("is_resolved", False)
            if intervention.is_resolved:
                intervention.resolved_at = datetime.utcnow()
            
            session.add(intervention)
            session.commit()
            session.refresh(intervention)

            return {
                "intervention_id": intervention.id,
                "attempt_id": intervention.attempt_id,
                "is_resolved": intervention.is_resolved,
                "feedback": result.get("feedback", ""),
                "score": result.get("score", 1.0 if intervention.is_resolved else 0.5),
                "resolved_at": intervention.resolved_at.isoformat() if intervention.resolved_at else None
            }

    def _format_intervention(self, intervention: Intervention, attempt: Attempt) -> Dict[str, Any]:
        return {
            "intervention_id": intervention.id,
            "attempt_id": intervention.attempt_id,
            "concept_id": intervention.concept_id,
            "misconception_id": intervention.misconception_id,
            "misconception_label": attempt.misconception_label if attempt else None,
            "explanation": intervention.explanation,
            "worked_example": intervention.worked_example,
            "grounding_references": json.loads(intervention.grounding_references) if intervention.grounding_references else [],
            "follow_up_question": intervention.follow_up_question,
            "reassessment_answer": intervention.reassessment_answer,
            "is_resolved": intervention.is_resolved,
            "resolved_at": intervention.resolved_at.isoformat() if intervention.resolved_at else None,
            "created_at": intervention.created_at.isoformat()
        }


intervention_engine = InterventionEngine()
