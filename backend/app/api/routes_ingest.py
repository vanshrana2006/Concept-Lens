"""
Answer ingestion and analysis API routes for ConceptLens AI.
Handles text and multimodal (image) student answer submissions.
All routes require JWT authentication.
"""
import os
import re
import tempfile
import uuid
from typing import Optional
from fastapi import APIRouter, UploadFile, File, Form, HTTPException, Depends
from pydantic import BaseModel
from app.core.config import settings
from app.core.auth import get_current_student_id
from app.services.content_understanding import content_understanding_service
from app.services.misconception_engine import misconception_engine
from app.services.rag_pipeline import rag_pipeline
from app.services.foundry_client import foundry_client, AIServiceUnavailable

router = APIRouter(prefix="/ingest", tags=["Ingestion"])


class TextSubmissionRequest(BaseModel):
    concept_id: str
    text_answer: str
    custom_question: Optional[str] = None


class QuizAnswerAnalysisRequest(BaseModel):
    """Analyze a quiz answer for misconceptions without needing a predefined concept."""
    question: str
    student_answer: str
    ideal_answer: str
    topic: str


@router.post("/text")
async def ingest_text_answer(
    payload: TextSubmissionRequest,
    student_id: str = Depends(get_current_student_id),
):
    """Submit a typed text answer for AI analysis and misconception diagnosis."""
    if not payload.text_answer.strip():
        raise HTTPException(status_code=400, detail="Answer cannot be empty.")
    if len(payload.text_answer) > 5000:
        raise HTTPException(status_code=400, detail="Answer is too long (max 5000 characters).")

    try:
        analysis = misconception_engine.analyze_student_submission(
            student_id=student_id,
            concept_id=payload.concept_id,
            student_answer=payload.text_answer,
            input_type="text",
            raw_content=payload.text_answer,
            custom_question=payload.custom_question
        )
    except AIServiceUnavailable as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc
    except Exception as exc:
        raise HTTPException(status_code=500, detail="Analysis failed. Please try again.") from exc

    return {
        "status": "success",
        "input_type": "text",
        "data": analysis
    }


@router.post("/analyze-quiz-answer")
async def analyze_quiz_answer(
    payload: QuizAnswerAnalysisRequest,
    student_id: str = Depends(get_current_student_id),
):
    """
    Analyze a quiz answer for misconceptions without requiring a predefined concept_id.
    Used by the Quiz page to trigger the Misconception → Intervention flow for wrong answers.
    Returns a structured diagnosis that can be used to generate an intervention.
    """
    if not payload.student_answer.strip():
        raise HTTPException(status_code=400, detail="Answer cannot be empty.")

    if not foundry_client._client:
        raise HTTPException(
            status_code=503,
            detail="AI analysis is not configured. Ask your administrator to configure Azure AI."
        )

    # Retrieve grounding chunks for the topic
    try:
        grounding_chunks = rag_pipeline.retrieve_grounding_chunks(
            query=f"{payload.topic} {payload.question}",
            student_id=student_id,
            top_k=3
        )
    except RuntimeError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc

    import json
    try:
        system_prompt = (
            "You are the ConceptLens AI Cognitive Diagnosis Agent.\n"
            "Analyze whether the student's answer demonstrates correct understanding of the concept.\n"
            "Compare against the ideal answer and identify any specific misconception.\n"
            "Output MUST be valid JSON:\n"
            "{\n"
            '  "is_correct": boolean,\n'
            '  "confidence": number between 0.0 and 1.0,\n'
            '  "misconception_label": "short descriptive label of the error, or null if correct",\n'
            '  "misconception_explanation": "clear explanation of what the student got wrong, or null if correct",\n'
            '  "reasoning_trace": "step-by-step analysis of the student\'s thinking"\n'
            "}"
        )

        user_prompt = (
            f"### Quiz Topic: {payload.topic}\n\n"
            f"### Question: {payload.question}\n\n"
            f"### Ideal Answer: {payload.ideal_answer}\n\n"
            f"### Student Answer: {payload.student_answer}\n\n"
        )
        if grounding_chunks:
            user_prompt += "### Supporting Material:\n"
            user_prompt += "\n\n".join(
                f"[{c['title']}]\n{c['content'][:300]}"
                for c in grounding_chunks[:2]
            )

        response = foundry_client._client.chat.completions.create(
            model=settings.AZURE_OPENAI_DEPLOYMENT_NAME,
            messages=[
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_prompt}
            ],
            response_format={"type": "json_object"},
            max_completion_tokens=600,
        )
        parsed = json.loads(response.choices[0].message.content)

    except Exception as exc:
        raise HTTPException(
            status_code=503,
            detail="The AI service could not analyze your answer. Please try again shortly."
        ) from exc

    # Generate a unique attempt-like ID for intervention reference
    analysis_id = f"qa_{uuid.uuid4().hex[:12]}"

    return {
        "status": "success",
        "analysis_id": analysis_id,
        "topic": payload.topic,
        "question": payload.question,
        "student_answer": payload.student_answer,
        "is_correct": bool(parsed.get("is_correct", False)),
        "confidence": round(float(parsed.get("confidence", 0.8)), 2),
        "misconception_label": parsed.get("misconception_label"),
        "misconception_explanation": parsed.get("misconception_explanation"),
        "reasoning_trace": parsed.get("reasoning_trace", ""),
        "grounding_chunks": grounding_chunks[:2]
    }


@router.post("/multimodal")
async def ingest_multimodal_answer(
    concept_id: str = Form(...),
    input_type: str = Form("image"),
    custom_question: Optional[str] = Form(None),
    file: Optional[UploadFile] = File(None),
    student_id: str = Depends(get_current_student_id),
):
    """
    Submit a handwritten note image or diagram for analysis.
    Image content is extracted via Azure AI Vision (or a local message if Vision is unavailable).
    """
    if not file:
        raise HTTPException(status_code=400, detail="An image file is required for multimodal submission.")

    raw_name = os.path.basename(file.filename or "uploaded_image.png")
    safe_name = re.sub(r"[^a-zA-Z0-9._-]", "_", raw_name)
    ext = os.path.splitext(safe_name.lower())[1]
    if ext not in {".png", ".jpg", ".jpeg", ".webp", ".bmp", ".gif", ".tiff"}:
        raise HTTPException(status_code=400, detail="Unsupported image format. Accepted: PNG, JPG, JPEG, WEBP, BMP.")

    file_bytes = await file.read()
    if not file_bytes:
        raise HTTPException(status_code=400, detail="Uploaded image is empty.")
    if len(file_bytes) > 25 * 1024 * 1024:
        raise HTTPException(status_code=413, detail="Image is too large. Maximum size is 25 MB.")

    # Extract content from image using a scoped temporary file
    with tempfile.NamedTemporaryFile(suffix=ext, delete=False) as tmp:
        tmp.write(file_bytes)
        saved_path = tmp.name

    try:
        extraction = content_understanding_service.process_multimodal_answer(
            file_path=saved_path,
            file_bytes=file_bytes,
            filename=safe_name,
            input_type=input_type
        )
    except RuntimeError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc
    finally:
        try:
            os.unlink(saved_path)
        except Exception:
            pass

    extracted_text = extraction.get("transcribed_text", "")

    if not extracted_text.strip():
        raise HTTPException(
            status_code=422,
            detail=(
                "Could not extract text from the uploaded image. "
                "Please ensure the image is clear and well-lit. "
                "You can also type your answer using the text input instead."
            )
        )

    # Analyze the extracted text
    try:
        analysis = misconception_engine.analyze_student_submission(
            student_id=student_id,
            concept_id=concept_id,
            student_answer=extracted_text,
            input_type=input_type,
            raw_content=safe_name,
            custom_question=custom_question
        )
    except AIServiceUnavailable as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc
    except Exception as exc:
        raise HTTPException(status_code=500, detail="Multimodal analysis failed. Please try again.") from exc

    return {
        "status": "success",
        "input_type": input_type,
        "extraction": extraction,
        "data": analysis
    }
