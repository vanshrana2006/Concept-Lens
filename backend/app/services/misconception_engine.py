import json
import uuid
from typing import Dict, Any, List, Optional
from sqlmodel import Session, select
from app.db import engine
from app.models.concept import Concept
from app.models.misconception import Misconception
from app.models.attempt import Attempt
from app.services.rag_pipeline import rag_pipeline
from app.services.foundry_client import foundry_client


class MisconceptionEngine:
    """
    Core Cognitive Diagnosis Engine.
    Coordinates RAG grounding, taxonomy retrieval, Azure AI Foundry reasoning, and attempt persistence.
    """

    def analyze_student_submission(
        self,
        student_id: str,
        concept_id: str,
        student_answer: str,
        input_type: str = "text",
        raw_content: str = "",
        custom_question: Optional[str] = None
    ) -> Dict[str, Any]:
        with Session(engine) as session:
            # 1. Fetch Concept details
            concept = session.get(Concept, concept_id)
            concept_name = concept.name if concept else "Object-Oriented Programming"
            question = custom_question or (concept.default_question if concept else "Explain the core mechanism of this concept.")

            # 2. Fetch known misconceptions for this concept
            statement = select(Misconception).where(Misconception.concept_id == concept_id)
            misconceptions_db = session.exec(statement).all()
            known_misconceptions = [
                {
                    "id": m.id,
                    "concept_id": m.concept_id,
                    "label": m.label,
                    "description": m.description,
                    "remediation_strategy": m.remediation_strategy,
                    "trigger_phrases": m.trigger_phrases
                }
                for m in misconceptions_db
            ]

            # 3. Retrieve grounding course material chunks via RAG
            grounding_chunks = rag_pipeline.retrieve_grounding_chunks(
                query=f"{concept_name} {question} {student_answer}",
                concept_id=concept_id,
                top_k=3
            )

            # 4. Diagnose with Foundry / AI Reasoning Engine
            diagnosis = foundry_client.analyze_attempt(
                question=question,
                student_answer=student_answer,
                grounding_chunks=grounding_chunks,
                known_misconceptions=known_misconceptions
            )

            # 5. Persist Attempt to SQLite
            attempt_id = f"att_{uuid.uuid4().hex[:10]}"
            attempt = Attempt(
                id=attempt_id,
                student_id=student_id,
                concept_id=concept_id,
                input_type=input_type,
                raw_content=raw_content or student_answer,
                normalized_text=student_answer,
                is_correct=diagnosis.get("is_correct", False),
                misconception_id=diagnosis.get("misconception_id"),
                misconception_label=diagnosis.get("misconception_label"),
                confidence=diagnosis.get("confidence", 0.9),
                reasoning_trace=diagnosis.get("reasoning_trace", ""),
                evidence_quotes=json.dumps(diagnosis.get("evidence_quotes", []))
            )
            session.add(attempt)
            session.commit()
            session.refresh(attempt)

            return {
                "attempt_id": attempt.id,
                "student_id": attempt.student_id,
                "concept_id": attempt.concept_id,
                "concept_name": concept_name,
                "question": question,
                "normalized_text": attempt.normalized_text,
                "input_type": attempt.input_type,
                "is_correct": attempt.is_correct,
                "misconception_id": attempt.misconception_id,
                "misconception_label": attempt.misconception_label,
                "confidence": attempt.confidence,
                "reasoning_trace": attempt.reasoning_trace,
                "evidence_quotes": json.loads(attempt.evidence_quotes) if attempt.evidence_quotes else [],
                "grounding_chunks": grounding_chunks,
                "created_at": attempt.created_at.isoformat()
            }


misconception_engine = MisconceptionEngine()
