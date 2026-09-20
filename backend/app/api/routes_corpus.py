import os
import glob
import hashlib
from typing import List, Optional

from fastapi import APIRouter, HTTPException, Depends, UploadFile, File
from pydantic import BaseModel
from sqlmodel import Session, select

from app.core.config import settings
from app.core.auth import get_current_student_id
from app.db import get_session
from app.models.student import Student
from app.models.concept import Concept
from app.models.attempt import Attempt
from app.models.intervention import Intervention
from app.models.topic_preference import TopicPreference
from app.services.rag_pipeline import rag_pipeline

router = APIRouter(prefix="/corpus", tags=["Corpus & Concepts"])


class CreateStudentRequest(BaseModel):
    name: str
    email: Optional[str] = None


@router.get("/students")
def list_students(
    student_id: str = Depends(get_current_student_id),
    session: Session = Depends(get_session),
):
    """Return only the authenticated student's profile; never enumerate accounts."""
    student = session.get(Student, student_id)
    return {"students": [student] if student else []}


@router.post("/students")
def create_student(
    student_id: str = Depends(get_current_student_id),
):
    """Legacy endpoint retained only to provide a safe migration message."""
    raise HTTPException(
        status_code=410,
        detail="Use /auth/register to create an account.",
    )


@router.get("/concepts")
def list_concepts(
    student_id: str = Depends(get_current_student_id),
    session: Session = Depends(get_session),
):
    """Fetch all concept modules available in the curriculum."""
    concepts = session.exec(select(Concept)).all()
    return {"concepts": concepts}


@router.get("/mastery")
def get_my_mastery(
    student_id: str = Depends(get_current_student_id),
    session: Session = Depends(get_session),
):
    """
    Computes real-time mastery scores from actual attempt history.
    Uses weighted scoring: recent attempts count more than old ones.

    Topics deleted by the student are excluded from the returned mastery list.
    Deleting a topic here does NOT delete uploaded documents, RAG chunks,
    Azure AI Search data, or quiz history.
    """
    # Topics come only from this student's material and practice history. A
    # global seed curriculum must never appear as the student's progress.
    from app.models.document import Document
    from app.models.quiz import QuizSession, QuizQuestion, QuizAttempt

    documents = session.exec(
        select(Document).where(
            Document.student_id == student_id,
            Document.status == "ready",
        )
    ).all()

    quizzes = session.exec(
        select(QuizSession).where(
            QuizSession.student_id == student_id
        )
    ).all()

    topic_subjects = {
        (
            doc.subject.strip()
            if doc.subject and doc.subject.strip()
            else os.path.splitext(doc.original_filename)[0]
        ): (
            doc.subject.strip()
            if doc.subject and doc.subject.strip()
            else "Your study material"
        )
        for doc in documents
    }

    for quiz in quizzes:
        topic_subjects.setdefault(
            quiz.topic,
            quiz.subject or "Your study material",
        )

    # Load topics that this student has explicitly deleted from the
    # Progress / Mastery list.
    deleted_topics = session.exec(
        select(TopicPreference).where(
            TopicPreference.student_id == student_id,
            TopicPreference.deleted == True,
        )
    ).all()

    deleted_topic_names = {
        item.topic_name
        for item in deleted_topics
    }

    # Do not show deleted topics in the mastery response.
    topic_subjects = {
        topic: subject
        for topic, subject in topic_subjects.items()
        if topic not in deleted_topic_names
    }

    mastery_data, scores = [], []

    for topic, subject in topic_subjects.items():
        topic_quizzes = [
            quiz
            for quiz in quizzes
            if quiz.topic == topic
        ]

        attempts = []

        for quiz in topic_quizzes:
            questions = session.exec(
                select(QuizQuestion).where(
                    QuizQuestion.quiz_id == quiz.id
                )
            ).all()

            for question in questions:
                attempt = session.exec(
                    select(QuizAttempt).where(
                        QuizAttempt.quiz_question_id == question.id,
                        QuizAttempt.student_id == student_id,
                    )
                ).first()

                if attempt:
                    attempts.append(attempt)

        attempts.sort(
            key=lambda item: item.created_at
        )

        if attempts:
            weights = [
                index + 1
                for index in range(len(attempts))
            ]

            score = (
                sum(
                    attempt.score * weight
                    for attempt, weight in zip(
                        attempts,
                        weights,
                    )
                )
                / sum(weights)
            )

            latest = attempts[-1]

            status = (
                "strong"
                if score >= 0.8
                else (
                    "needs_practice"
                    if score >= 0.5
                    else "needs_attention"
                )
            )

            active_misc = (
                "Review the explanations from your recent quiz"
                if status == "needs_attention"
                else None
            )

            last_attempt = latest.created_at.isoformat()

        else:
            score = 0.0
            status = "not_started"
            active_misc = None
            last_attempt = None

        scores.append(score)

        mastery_data.append(
            {
                "concept_id": (
                    f"topic_"
                    f"{hashlib.sha256(topic.encode()).hexdigest()[:12]}"
                ),
                "concept_name": topic,
                "subject": subject,
                "default_question": "",
                "mastery_score": round(score, 2),
                "status": status,
                "total_attempts": len(attempts),
                "last_attempt_at": last_attempt,
                "active_misconception": active_misc,
            }
        )

    active_misconceptions_count = sum(
        1
        for item in mastery_data
        if item["status"] == "needs_attention"
    )

    overall_mastery = (
        round(sum(scores) / len(scores), 2)
        if scores
        else 0.0
    )

    return {
        "student_id": student_id,
        "overall_mastery": overall_mastery,
        "active_misconceptions_count": active_misconceptions_count,
        "orb_state": (
            "turbulent"
            if active_misconceptions_count > 0
            else (
                "calm"
                if overall_mastery >= 0.75
                else "learning"
            )
        ),
        "azure_foundry_active": settings.azure_ai_enabled,
        "azure_search_active": (
            settings.is_azure_search_configured
            and settings.AI_MODE.lower() == "azure"
        ),
        "concepts": mastery_data,
    }


@router.delete("/topics/{topic_name}")
def delete_topic_from_list(
    topic_name: str,
    student_id: str = Depends(get_current_student_id),
    session: Session = Depends(get_session),
):
    """
    Permanently remove a topic from this student's mastery/topic list.

    This does NOT delete:
    - uploaded documents
    - RAG chunks
    - Azure AI Search data
    - quiz history
    - learning material

    It only records that this student does not want the topic
    displayed in the mastery list.
    """

    existing = session.exec(
        select(TopicPreference).where(
            TopicPreference.student_id == student_id,
            TopicPreference.topic_name == topic_name,
        )
    ).first()

    if existing:
        existing.deleted = True
    else:
        existing = TopicPreference(
            student_id=student_id,
            topic_name=topic_name,
            deleted=True,
        )
        session.add(existing)

    session.commit()

    return {
        "status": "deleted",
        "topic_name": topic_name,
    }


@router.post("/sync-azure")
def sync_azure_search(
    student_id: str = Depends(get_current_student_id),
):
    """Explicitly triggers indexing of all curriculum course notes into Azure AI Search."""
    result = rag_pipeline.sync_to_azure_search()
    return result


@router.post("/upload")
async def upload_course_material(
    file: UploadFile = File(...),
    student_id: str = Depends(get_current_student_id),
):
    """Upload a new course note (.md or .txt) and re-index the RAG pipeline."""
    raise HTTPException(
        status_code=410,
        detail="Upload personal study material through /documents/upload.",
    )

    if not (file.filename.endswith(".md") or file.filename.endswith(".txt")):
        raise HTTPException(
            status_code=400,
            detail="Only .md and .txt notes supported currently.",
        )

    save_path = os.path.join(
        settings.COURSE_MATERIAL_DIR,
        file.filename,
    )

    contents = await file.read()

    with open(save_path, "wb") as f:
        f.write(contents)

    # Re-index locally and on Azure Search if available
    rag_pipeline._build_local_index()

    if settings.is_azure_search_configured:
        rag_pipeline.sync_to_azure_search()

    return {
        "status": "success",
        "message": f"Successfully indexed {file.filename}",
        "total_indexed_chunks": len(rag_pipeline.chunks),
    }


@router.get("/documents")
def list_course_documents(
    student_id: str = Depends(get_current_student_id),
):
    """List all course notes currently indexed in the RAG corpus."""
    files = glob.glob(
        os.path.join(
            settings.COURSE_MATERIAL_DIR,
            "*.md",
        )
    )

    doc_list = []

    for fp in files:
        fname = os.path.basename(fp)
        size_kb = round(
            os.path.getsize(fp) / 1024,
            1,
        )

        doc_list.append(
            {
                "filename": fname,
                "size_kb": size_kb,
                "title": (
                    fname
                    .replace(".md", "")
                    .replace("_", " ")
                    .title()
                ),
            }
        )

    return {
        "total_documents": len(doc_list),
        "total_chunks": (
            len(rag_pipeline.chunks)
            if rag_pipeline._is_indexed
            else 0
        ),
        "azure_search_synced": rag_pipeline._azure_indexed,
        "documents": doc_list,
    }