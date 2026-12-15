"""
Intervention generation API for ConceptLens AI.
Generates targeted explanations, worked examples, and reassessment questions.
"""

import json
import uuid

from fastapi import APIRouter, HTTPException, Depends
from pydantic import BaseModel

from app.core.auth import get_current_student_id
from app.services.intervention_engine import intervention_engine
from app.services.foundry_client import (
    foundry_client,
    AIServiceUnavailable,
)
from app.services.rag_pipeline import rag_pipeline
from app.core.config import settings


router = APIRouter(
    prefix="/intervention",
    tags=["Intervention"],
)


class QuizInterventionRequest(BaseModel):
    """Request a direct intervention for a wrong quiz answer."""

    topic: str
    question: str
    student_answer: str
    ideal_answer: str
    misconception_label: str | None = None
    misconception_explanation: str | None = None


@router.post("/generate/{attempt_id}")
def generate_intervention(
    attempt_id: str,
    student_id: str = Depends(get_current_student_id),
):
    """
    Generate a targeted explanation, worked micro-example,
    and follow-up question for an attempt.
    """

    try:
        data = intervention_engine.generate_intervention_for_attempt(
            attempt_id,
            student_id,
        )

        return {
            "status": "success",
            "data": data,
        }

    except ValueError as exc:
        raise HTTPException(
            status_code=404,
            detail=str(exc),
        ) from exc

    except PermissionError as exc:
        raise HTTPException(
            status_code=403,
            detail=str(exc),
        ) from exc

    except AIServiceUnavailable as exc:
        raise HTTPException(
            status_code=503,
            detail=str(exc),
        ) from exc

    except Exception as exc:
        print(
            f"[INTERVENTION ERROR] "
            f"{type(exc).__name__}: {exc}"
        )

        raise HTTPException(
            status_code=500,
            detail="Failed to generate intervention. Please try again.",
        ) from exc


@router.post("/generate-for-quiz-answer")
def generate_intervention_for_quiz_answer(
    payload: QuizInterventionRequest,
    student_id: str = Depends(get_current_student_id),
):
    """
    Generate a targeted intervention directly for a quiz answer.

    Does NOT require a stored attempt — works inline with quiz results.

    Returns:
    - explanation
    - worked example
    - follow-up reassessment question
    - grounding references
    """

    if not foundry_client._client:
        raise HTTPException(
            status_code=503,
            detail=(
                "AI interventions are not configured. "
                "Ask your administrator to configure Azure AI."
            ),
        )

    topic = payload.topic.strip()
    question = payload.question.strip()
    student_answer = payload.student_answer.strip()
    ideal_answer = payload.ideal_answer.strip()

    if not topic:
        raise HTTPException(
            status_code=400,
            detail="Topic is required.",
        )

    if not question:
        raise HTTPException(
            status_code=400,
            detail="Question is required.",
        )

    if not student_answer:
        raise HTTPException(
            status_code=400,
            detail="Student answer is required.",
        )

    if not ideal_answer:
        raise HTTPException(
            status_code=400,
            detail="Ideal answer is required.",
        )

    # ---------------------------------------------------------
    # Retrieve grounding material
    # ---------------------------------------------------------

    try:
        grounding_chunks = rag_pipeline.retrieve_grounding_chunks(
            query=f"{topic} {question}",
            student_id=student_id,
            top_k=3,
        )

    except RuntimeError as exc:
        print(
            f"[INTERVENTION RAG WARNING] "
            f"Could not retrieve grounding material: {exc}"
        )
        grounding_chunks = []

    except Exception as exc:
        print(
            f"[INTERVENTION RAG WARNING] "
            f"Unexpected RAG error: {type(exc).__name__}: {exc}"
        )
        grounding_chunks = []

    effective_chunks = grounding_chunks[:2]

    # ---------------------------------------------------------
    # Build intervention prompt
    # ---------------------------------------------------------

    intervention_prompt = (
        "You are the ConceptLens AI Remediation Coach.\n"
        "A student answered a quiz question incorrectly.\n"
        "Your job is to teach the student what went wrong and "
        "help them understand the concept.\n\n"

        "IMPORTANT:\n"
        "- Be accurate and beginner-friendly.\n"
        "- Do not simply repeat the correct answer.\n"
        "- Explain the specific mistake.\n"
        "- Connect the explanation to the student's answer.\n"
        "- Use the supplied study material when available.\n"
        "- Keep the response concise.\n"
        "- Return ONLY valid JSON.\n\n"

        f"Topic: {topic}\n"
        f"Question: {question}\n"
        f"Student's Answer: {student_answer}\n"
        f"Correct Answer: {ideal_answer}\n"
        f"Specific Error: "
        f"{payload.misconception_label or 'General misunderstanding'}\n"
        f"Error Explanation: "
        f"{payload.misconception_explanation or 'Not provided'}\n"
    )

    if effective_chunks:
        intervention_prompt += (
            "\nRelevant Study Material:\n"
        )

        intervention_prompt += "\n\n".join(
            (
                f"[{c.get('title', 'Study Material')}]\n"
                f"{str(c.get('content', ''))[:600]}"
            )
            for c in effective_chunks
        )

    intervention_prompt += """

Return ONLY this JSON object:

{
  "explanation": "2-3 clear sentences explaining the mistake and the correct concept",
  "worked_example": "one simple concrete example demonstrating the correct idea",
  "follow_up_question": "one new question testing the same concept"
}

Do not include markdown.
Do not include ```json.
Do not include any text outside the JSON object.
"""

    # ---------------------------------------------------------
    # Call Azure OpenAI
    # ---------------------------------------------------------

    parsed = None
    last_error = None

    # We allow a second attempt because Azure can occasionally
    # return an empty/truncated response.
    for attempt_number in range(1, 3):

        try:
            print(
                f"[INTERVENTION AI] "
                f"Generating explanation "
                f"(attempt {attempt_number}/2)"
            )

            response = foundry_client._client.chat.completions.create(
                model=settings.AZURE_OPENAI_DEPLOYMENT_NAME,
                messages=[
                    {
                        "role": "system",
                        "content": (
                            "You are a patient, encouraging study tutor. "
                            "Return ONLY valid JSON matching the requested "
                            "schema. Keep the response concise."
                        ),
                    },
                    {
                        "role": "user",
                        "content": intervention_prompt,
                    },
                ],
                response_format={
                    "type": "json_object"
                },
                max_completion_tokens=1200,
            )

            choice = response.choices[0]

            content = choice.message.content or ""
            finish_reason = choice.finish_reason

            print(
                f"[INTERVENTION AI RAW RESPONSE] "
                f"{content!r}"
            )

            print(
                f"[INTERVENTION AI FINISH REASON] "
                f"{finish_reason}"
            )

            # Empty response
            if not content.strip():
                last_error = (
                    "Azure returned an empty intervention response."
                )

                print(
                    f"[INTERVENTION AI WARNING] "
                    f"{last_error}"
                )

                continue

            # Model stopped because it hit the completion limit.
            if finish_reason == "length":
                print(
                    "[INTERVENTION AI WARNING] "
                    "Response reached completion limit."
                )

            # Parse JSON safely
            try:
                parsed = json.loads(content)

            except json.JSONDecodeError as exc:
                last_error = (
                    "Azure returned invalid JSON for the intervention."
                )

                print(
                    f"[INTERVENTION JSON ERROR] "
                    f"{type(exc).__name__}: {exc}"
                )

                continue

            # Ensure we actually received an object.
            if not isinstance(parsed, dict):
                last_error = (
                    "Azure returned an invalid intervention object."
                )

                print(
                    "[INTERVENTION JSON ERROR] "
                    "Response was not a JSON object."
                )

                parsed = None
                continue

            break

        except AIServiceUnavailable:
            raise

        except Exception as exc:
            last_error = str(exc)

            print(
                f"[INTERVENTION AI ERROR] "
                f"{type(exc).__name__}: {exc}"
            )

            parsed = None

    # ---------------------------------------------------------
    # Verify successful AI response
    # ---------------------------------------------------------

    if not parsed:
        raise HTTPException(
            status_code=503,
            detail=(
                "The AI service could not create an explanation. "
                "Please try again shortly."
            ),
        )

    explanation = parsed.get("explanation")
    worked_example = parsed.get("worked_example")
    follow_up_question = parsed.get("follow_up_question")

    # Do not return an apparently successful intervention
    # if the model omitted the actual educational content.
    if not isinstance(explanation, str) or not explanation.strip():
        print(
            "[INTERVENTION VALIDATION ERROR] "
            "Missing explanation."
        )

        raise HTTPException(
            status_code=503,
            detail=(
                "The AI generated an incomplete explanation. "
                "Please try again."
            ),
        )

    if not isinstance(worked_example, str):
        worked_example = ""

    if not isinstance(follow_up_question, str):
        follow_up_question = ""

    intervention_id = (
        f"qi_{uuid.uuid4().hex[:12]}"
    )

    return {
        "status": "success",
        "intervention_id": intervention_id,
        "topic": topic,
        "original_question": question,
        "student_answer": student_answer,
        "ideal_answer": ideal_answer,
        "misconception_label": payload.misconception_label,
        "explanation": explanation.strip(),
        "worked_example": worked_example.strip(),
        "follow_up_question": follow_up_question.strip(),
        "grounding_references": [
            c.get("title", "")
            for c in effective_chunks
        ],
    }


@router.post("/evaluate-quiz-reassessment")
def evaluate_quiz_reassessment(
    payload: dict,
    student_id: str = Depends(get_current_student_id),
):
    """
    Evaluate a student's answer to the intervention follow-up question.
    Used in the inline quiz intervention flow.
    """

    question = payload.get(
        "question",
        "",
    )

    student_answer = payload.get(
        "student_answer",
        "",
    )

    misconception_label = payload.get(
        "misconception_label"
    )

    topic = payload.get(
        "topic",
        "",
    )

    if not question:
        raise HTTPException(
            status_code=400,
            detail="Question and answer are required.",
        )

    if not student_answer:
        raise HTTPException(
            status_code=400,
            detail="Question and answer are required.",
        )

    if not student_answer.strip():
        raise HTTPException(
            status_code=400,
            detail="Answer cannot be empty.",
        )

    try:
        result = foundry_client.grade_reassessment(
            question=question,
            student_answer=student_answer,
            misconception_label=misconception_label,
        )

        return {
            "status": "success",
            "is_resolved": result["is_resolved"],
            "feedback": result["feedback"],
            "score": result["score"],
        }

    except AIServiceUnavailable as exc:
        raise HTTPException(
            status_code=503,
            detail=str(exc),
        ) from exc

    except Exception as exc:
        print(
            f"[REASSESSMENT ERROR] "
            f"{type(exc).__name__}: {exc}"
        )

        raise HTTPException(
            status_code=500,
            detail="Evaluation failed. Please try again.",
        ) from exc