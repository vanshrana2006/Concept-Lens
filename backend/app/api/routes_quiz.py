"""Student-owned Azure-generated quizzes persisted in the database."""

import json
import uuid
from datetime import datetime
from typing import Optional, List

from fastapi import APIRouter, HTTPException, Depends
from pydantic import BaseModel, Field
from sqlmodel import Session, select, desc

from app.db import get_session
from app.core.auth import get_current_student_id
from app.models.quiz import QuizSession, QuizQuestion, QuizAttempt
from app.services.rag_pipeline import rag_pipeline
from app.services.foundry_client import foundry_client, AIServiceUnavailable
from app.core.config import settings


router = APIRouter(prefix="/quiz", tags=["Quiz"])


class GenerateQuizRequest(BaseModel):
    topic: str = Field(max_length=200)
    num_questions: int = Field(default=5, ge=1, le=10)
    difficulty: str = "medium"
    subject: Optional[str] = Field(default=None, max_length=120)


class EvaluateAnswerRequest(BaseModel):
    quiz_id: str
    question_index: int = Field(ge=0)
    student_answer: str = Field(min_length=1, max_length=5000)


@router.post("/generate")
def generate_quiz(
    payload: GenerateQuizRequest,
    student_id: str = Depends(get_current_student_id),
    session: Session = Depends(get_session),
):
    """Generate a quiz from the student's uploaded material (or course material if none uploaded)."""

    topic = payload.topic.strip()

    if not topic or payload.difficulty not in {"easy", "medium", "hard"}:
        raise HTTPException(
            status_code=400,
            detail="Provide a topic and an easy, medium, or hard difficulty.",
        )

    try:
        chunks = rag_pipeline.retrieve_grounding_chunks(
            f"{topic} {payload.subject or ''}",
            student_id=student_id,
            top_k=6,
        )
    except RuntimeError as exc:
        raise HTTPException(
            status_code=503,
            detail=str(exc),
        ) from exc

    # Prefer student's own material; fall back to global course material
    student_chunks = [
        chunk
        for chunk in chunks
        if chunk.get("student_id") == student_id
    ]

    effective_chunks = (
        student_chunks
        if student_chunks
        else chunks
    )

    if not effective_chunks:
        raise HTTPException(
            status_code=422,
            detail=(
                f"I couldn't find any material about '{topic}'. "
                "Upload your notes on this topic first, then generate a quiz."
            ),
        )

    used_student_material = bool(student_chunks)

    try:
        questions = _generate_questions(
            topic,
            effective_chunks,
            payload.num_questions,
            payload.difficulty,
        )
    except AIServiceUnavailable as exc:
        raise HTTPException(
            status_code=503,
            detail=str(exc),
        ) from exc

    if len(questions) == 0:
        raise HTTPException(
            status_code=502,
            detail="The AI could not generate questions. Please try again.",
        )

    # Trim to requested count if AI returned more
    questions = questions[:payload.num_questions]

    quiz = QuizSession(
        id=f"quiz_{uuid.uuid4().hex[:16]}",
        student_id=student_id,
        topic=topic,
        subject=payload.subject,
        difficulty=payload.difficulty,
        total_questions=len(questions),
    )

    session.add(quiz)

    for index, item in enumerate(questions):
        session.add(
            QuizQuestion(
                id=f"qq_{uuid.uuid4().hex[:16]}",
                quiz_id=quiz.id,
                position=index,
                question=item["question"],
                ideal_answer=item["ideal_answer"],
                question_type=item.get("type", "short_answer"),
                options_json=(
                    json.dumps(item.get("options"))
                    if item.get("options")
                    else None
                ),
                source_references_json=json.dumps(
                    [c["doc_id"] for c in effective_chunks[:3]]
                ),
            )
        )

    session.commit()

    payload_out = _quiz_payload(quiz, session)
    payload_out["used_student_material"] = used_student_material

    return payload_out


@router.post("/evaluate")
def evaluate_quiz_answer(
    payload: EvaluateAnswerRequest,
    student_id: str = Depends(get_current_student_id),
    session: Session = Depends(get_session),
):
    """Evaluate a student's answer to a quiz question."""

    quiz = session.get(QuizSession, payload.quiz_id)

    if not quiz:
        raise HTTPException(
            status_code=404,
            detail="Quiz session not found.",
        )

    if quiz.student_id != student_id:
        raise HTTPException(
            status_code=403,
            detail="You can only access your own quiz.",
        )

    if quiz.completed:
        raise HTTPException(
            status_code=409,
            detail="This quiz has already been completed.",
        )

    question = session.exec(
        select(QuizQuestion).where(
            QuizQuestion.quiz_id == quiz.id,
            QuizQuestion.position == payload.question_index,
        )
    ).first()

    if not question:
        raise HTTPException(
            status_code=400,
            detail="That quiz question does not exist.",
        )

    # Return cached result if already answered
    prior = session.exec(
        select(QuizAttempt).where(
            QuizAttempt.quiz_question_id == question.id,
            QuizAttempt.student_id == student_id,
        )
    ).first()

    if prior:
        return _answer_payload(
            question,
            prior,
            quiz,
        )

    try:
        evaluation = _evaluate(
            question,
            payload.student_answer.strip(),
        )
    except AIServiceUnavailable as exc:
        raise HTTPException(
            status_code=503,
            detail=str(exc),
        ) from exc

    attempt = QuizAttempt(
        id=f"qat_{uuid.uuid4().hex[:16]}",
        quiz_question_id=question.id,
        student_id=student_id,
        answer=payload.student_answer.strip(),
        is_correct=evaluation["is_correct"],
        score=evaluation["score"],
        feedback=evaluation["feedback"],
        evaluation_json=json.dumps(evaluation),
    )

    session.add(attempt)
    session.flush()

    # Check if quiz is now complete
    attempts = session.exec(
        select(QuizAttempt)
        .join(QuizQuestion)
        .where(
            QuizQuestion.quiz_id == quiz.id,
            QuizAttempt.student_id == student_id,
        )
    ).all()

    if len(attempts) >= quiz.total_questions:
        quiz.completed = True
        quiz.completed_at = datetime.utcnow()
        quiz.final_score = round(
            sum(item.score for item in attempts)
            / quiz.total_questions,
            2,
        )
        session.add(quiz)

    session.commit()

    return _answer_payload(
        question,
        attempt,
        quiz,
    )


@router.get("/history")
def get_quiz_history(
    student_id: str = Depends(get_current_student_id),
    session: Session = Depends(get_session),
):
    """List all quiz sessions for the current student, most recent first."""

    quizzes = session.exec(
        select(QuizSession)
        .where(QuizSession.student_id == student_id)
        .order_by(desc(QuizSession.created_at))
        .limit(20)
    ).all()

    result = []

    for quiz in quizzes:
        attempts = session.exec(
            select(QuizAttempt)
            .join(QuizQuestion)
            .where(
                QuizQuestion.quiz_id == quiz.id,
                QuizAttempt.student_id == student_id,
            )
        ).all()

        answered = len(attempts)

        avg = (
            round(
                sum(a.score for a in attempts) / answered,
                2,
            )
            if answered
            else 0.0
        )

        result.append(
            {
                "quiz_id": quiz.id,
                "topic": quiz.topic,
                "subject": quiz.subject,
                "difficulty": quiz.difficulty,
                "total_questions": quiz.total_questions,
                "answered": answered,
                "average_score": avg,
                "completed": quiz.completed,
                "final_score": quiz.final_score,
                "created_at": quiz.created_at.isoformat(),
                "completed_at": (
                    quiz.completed_at.isoformat()
                    if quiz.completed_at
                    else None
                ),
            }
        )

    return {
        "total": len(result),
        "quizzes": result,
    }


@router.get("/{quiz_id}/summary")
def get_quiz_summary(
    quiz_id: str,
    student_id: str = Depends(get_current_student_id),
    session: Session = Depends(get_session),
):
    """Get a full summary of a completed quiz."""

    quiz = session.get(
        QuizSession,
        quiz_id,
    )

    if not quiz:
        raise HTTPException(
            status_code=404,
            detail="Quiz not found.",
        )

    if quiz.student_id != student_id:
        raise HTTPException(
            status_code=403,
            detail="You can only access your own quiz.",
        )

    questions = session.exec(
        select(QuizQuestion)
        .where(QuizQuestion.quiz_id == quiz.id)
        .order_by(QuizQuestion.position)
    ).all()

    rows = []

    for question in questions:
        attempt = session.exec(
            select(QuizAttempt).where(
                QuizAttempt.quiz_question_id == question.id,
                QuizAttempt.student_id == student_id,
            )
        ).first()

        rows.append(
            {
                "index": question.position,
                "question": question.question,
                "student_answer": (
                    attempt.answer
                    if attempt
                    else None
                ),
                "score": (
                    attempt.score
                    if attempt
                    else None
                ),
                "is_correct": (
                    attempt.is_correct
                    if attempt
                    else None
                ),
                "feedback": (
                    attempt.feedback
                    if attempt
                    else None
                ),
                "ideal_answer": question.ideal_answer,
            }
        )

    answered = sum(
        1
        for row in rows
        if row["score"] is not None
    )

    average = (
        round(
            sum(
                row["score"]
                for row in rows
                if row["score"] is not None
            )
            / answered,
            2,
        )
        if answered
        else 0
    )

    return {
        "quiz_id": quiz.id,
        "topic": quiz.topic,
        "subject": quiz.subject,
        "difficulty": quiz.difficulty,
        "total_questions": quiz.total_questions,
        "answered": answered,
        "average_score": average,
        "completed": quiz.completed,
        "final_score": quiz.final_score,
        "questions": rows,
    }


def _generate_questions(
    topic: str,
    chunks: List[dict],
    count: int,
    difficulty: str,
) -> List[dict]:
    """Generate quiz questions using Azure OpenAI, grounded in student material."""

    if not foundry_client._client:
        raise AIServiceUnavailable(
            "AI quiz generation is not configured. "
            "Ask your administrator to configure Azure AI before continuing."
        )

    context = "\n\n".join(
        f"[{c['title']}]\n{c['content']}"
        for c in chunks[:4]
    )

    difficulty_instructions = {
        "easy": (
            "Use basic recall questions. "
            "Ask about definitions and simple facts."
        ),
        "medium": (
            "Mix recall with application. "
            "Ask students to explain concepts and apply them."
        ),
        "hard": (
            "Focus on analysis and edge cases. "
            "Ask students to compare, contrast, and reason deeply."
        ),
    }

    prompt = f'''You are an expert educator creating a study quiz. Create exactly {count} {difficulty} quiz questions about "{topic}" using ONLY the supplied student material below.

Difficulty guide: {difficulty_instructions.get(difficulty, "")}

Requirements:
- Each question must test a DISTINCT idea from the material
- Questions must be answerable from the material provided
- ideal_answer must be a complete, correct answer (2-4 sentences)
- type must be "short_answer" (students type their answer)
- Do NOT include options for short_answer questions (set options to null)

Return ONLY valid JSON:
{{"questions":[{{"question":"...","ideal_answer":"...","type":"short_answer","options":null}}]}}

STUDENT MATERIAL:
{context}'''

    try:
        response = foundry_client._client.chat.completions.create(
            model=settings.AZURE_OPENAI_DEPLOYMENT_NAME,
            messages=[
                {
                    "role": "system",
                    "content": (
                        "You generate precise, beginner-friendly study "
                        "quizzes grounded ONLY in the supplied material. "
                        "Always return valid JSON."
                    ),
                },
                {
                    "role": "user",
                    "content": prompt,
                },
            ],
            response_format={"type": "json_object"},
            max_completion_tokens=2500,
        )

        content = response.choices[0].message.content or ""

        if not content.strip():
            raise AIServiceUnavailable(
                "The AI quiz generator returned an empty response. "
                "Please try again."
            )

        data = json.loads(content).get(
            "questions",
            [],
        )

    except AIServiceUnavailable:
        raise

    except Exception as exc:
        print(
            f"[QUIZ GENERATION ERROR] "
            f"{type(exc).__name__}: {exc}"
        )

        raise AIServiceUnavailable(
            "The AI service could not create your quiz. "
            "Please try again shortly."
        ) from exc

    return [
        item
        for item in data
        if isinstance(item, dict)
        and isinstance(item.get("question"), str)
        and isinstance(item.get("ideal_answer"), str)
    ][:count]


def _evaluate(
    question: QuizQuestion,
    answer: str,
) -> dict:
    """Evaluate a student's answer using Azure OpenAI."""

    if not foundry_client._client:
        raise AIServiceUnavailable(
            "AI answer checking is not configured. "
            "Ask your administrator to configure Azure AI before continuing."
        )

    prompt = f'''You are a fair and encouraging educational assessor evaluating a student's answer.

Be generous: if the student demonstrates genuine understanding (even if not word-perfect), mark it correct.

Scoring:
- 1.0 = fully correct
- 0.7 = mostly correct
- 0.4 = partially correct
- 0.0 = incorrect or missing

Keep feedback concise.

Return ONLY valid JSON in exactly this structure:
{{"is_correct": true, "score": 0.0, "feedback": "specific encouraging feedback", "misconception": "specific error or null"}}

Question: {question.question}
Ideal answer: {question.ideal_answer}
Student answer: {answer}'''

    try:
        response = foundry_client._client.chat.completions.create(
            model=settings.AZURE_OPENAI_DEPLOYMENT_NAME,
            messages=[
                {
                    "role": "system",
                    "content": (
                        "You are a fair educational assessor. "
                        "Return ONLY valid JSON. "
                        "Keep the response concise."
                    ),
                },
                {
                    "role": "user",
                    "content": prompt,
                },
            ],
            response_format={"type": "json_object"},
            max_completion_tokens=1600,
        )

        choice = response.choices[0]

        content = choice.message.content or ""
        finish_reason = choice.finish_reason

        print(
            f"[QUIZ EVALUATION RAW RESPONSE] "
            f"{content!r}"
        )

        print(
            f"[QUIZ EVALUATION FINISH REASON] "
            f"{finish_reason}"
        )

        # Azure can return an empty response when the
        # completion limit is reached. Never pass an empty
        # string directly to json.loads().
        if not content.strip():
            print(
                "[QUIZ EVALUATION ERROR] "
                "Azure returned an empty response."
            )

            raise AIServiceUnavailable(
                "The AI answer evaluator returned an empty response. "
                "Please try again."
            )

        if finish_reason == "length":
            print(
                "[QUIZ EVALUATION WARNING] "
                "Response reached completion limit."
            )

        try:
            data = json.loads(content)

        except json.JSONDecodeError as exc:
            print(
                "[QUIZ EVALUATION JSON ERROR] "
                f"Could not parse model response: {content!r}"
            )

            raise AIServiceUnavailable(
                "The AI answer evaluator returned an invalid response. "
                "Please try again."
            ) from exc

        try:
            score = float(
                data.get(
                    "score",
                    0,
                )
            )
        except (TypeError, ValueError):
            score = 0.0

        score = round(
            max(
                0.0,
                min(
                    1.0,
                    score,
                ),
            ),
            2,
        )

        return {
            "is_correct": bool(
                data.get(
                    "is_correct",
                    score >= 0.7,
                )
            ),
            "score": score,
            "feedback": str(
                data.get(
                    "feedback",
                    "Your answer was checked against the study material.",
                )
            ),
            "misconception": data.get(
                "misconception"
            ),
        }

    except AIServiceUnavailable:
        raise

    except Exception as exc:
        print(
            f"[QUIZ EVALUATION ERROR] "
            f"{type(exc).__name__}: {exc}"
        )

        raise AIServiceUnavailable(
            "The AI service could not check your answer. "
            "Please try again shortly."
        ) from exc


def _quiz_payload(
    quiz: QuizSession,
    session: Session,
) -> dict:
    """Build the quiz response payload."""

    questions = session.exec(
        select(QuizQuestion)
        .where(QuizQuestion.quiz_id == quiz.id)
        .order_by(QuizQuestion.position)
    ).all()

    return {
        "quiz_id": quiz.id,
        "topic": quiz.topic,
        "subject": quiz.subject,
        "difficulty": quiz.difficulty,
        "total_questions": quiz.total_questions,
        "questions": [
            {
                "index": q.position,
                "question": q.question,
                "type": q.question_type,
                "options": (
                    json.loads(q.options_json)
                    if q.options_json
                    else None
                ),
            }
            for q in questions
        ],
    }


def _answer_payload(
    question: QuizQuestion,
    attempt: QuizAttempt,
    quiz: QuizSession,
) -> dict:
    """Build a single-question answer evaluation payload."""

    eval_data = {}

    try:
        eval_data = (
            json.loads(attempt.evaluation_json)
            if attempt.evaluation_json
            else {}
        )
    except Exception:
        pass

    return {
        "question_index": question.position,
        "question": question.question,
        "student_answer": attempt.answer,
        "is_correct": attempt.is_correct,
        "score": attempt.score,
        "feedback": attempt.feedback,
        "ideal_answer": question.ideal_answer,
        "misconception": eval_data.get(
            "misconception"
        ),
        "quiz_completed": quiz.completed,
        "final_score": quiz.final_score,
    }