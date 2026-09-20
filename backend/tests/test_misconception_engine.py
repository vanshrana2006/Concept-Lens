"""
Tests for the misconception analysis engine.
These tests create temporary data dynamically — no hardcoded student/concept IDs.
Tests are skipped if Azure AI is not configured.
"""
import os
import uuid
import pytest
from app.db import init_db, engine
from sqlmodel import Session
from app.models.student import Student
from app.models.concept import Concept
from app.models.misconception import Misconception
from app.core.auth import hash_password
from app.core.config import settings

AZURE_AVAILABLE = bool(
    settings.AZURE_OPENAI_ENDPOINT and
    settings.AZURE_OPENAI_API_KEY and
    settings.AZURE_OPENAI_DEPLOYMENT_NAME
)

@pytest.fixture(autouse=True)
def setup_db():
    init_db()

@pytest.fixture()
def test_student():
    """Create a temporary test student for the duration of each test."""
    student_id = f"test_{uuid.uuid4().hex[:8]}"
    with Session(engine) as session:
        student = Student(
            id=student_id,
            name="Test Student",
            email=f"{student_id}@test.conceptlens.internal",
            hashed_password=hash_password("TestPassword123!")
        )
        session.add(student)
        session.commit()
    yield student_id
    # Cleanup
    with Session(engine) as session:
        s = session.get(Student, student_id)
        if s:
            session.delete(s)
            session.commit()

@pytest.fixture()
def test_concept():
    """Create a temporary test concept for the duration of each test."""
    concept_id = f"test_concept_{uuid.uuid4().hex[:8]}"
    with Session(engine) as session:
        concept = Concept(
            id=concept_id,
            name="Test Concept: Method Dispatch",
            subject="Computer Science",
            description="How method calls are resolved at compile time vs runtime in OOP.",
            default_question="Explain the difference between static and dynamic dispatch."
        )
        session.add(concept)
        session.commit()
    yield concept_id
    # Cleanup
    with Session(engine) as session:
        c = session.get(Concept, concept_id)
        if c:
            session.delete(c)
            session.commit()


@pytest.mark.skipif(not AZURE_AVAILABLE, reason="Azure AI not configured")
def test_misconception_detection_clearly_wrong(test_student, test_concept):
    """A clearly wrong answer should be flagged as incorrect with reasonable confidence."""
    from app.services.misconception_engine import misconception_engine
    result = misconception_engine.analyze_student_submission(
        student_id=test_student,
        concept_id=test_concept,
        student_answer="Method overloading happens at runtime because Java has to decide which method to call when the program actually runs.",
    )
    assert result["is_correct"] is False
    assert result["confidence"] >= 0.5
    assert len(result["reasoning_trace"]) > 10

@pytest.mark.skipif(not AZURE_AVAILABLE, reason="Azure AI not configured")
def test_misconception_detection_correct_answer(test_student, test_concept):
    """A clearly correct answer should be marked as correct."""
    from app.services.misconception_engine import misconception_engine
    result = misconception_engine.analyze_student_submission(
        student_id=test_student,
        concept_id=test_concept,
        student_answer=(
            "Method overloading is resolved at compile time (static dispatch) based on parameter types. "
            "Method overriding is resolved at runtime (dynamic dispatch) via the virtual method table, "
            "allowing polymorphic behavior based on the actual object type."
        ),
    )
    assert result["is_correct"] is True
    assert result["confidence"] >= 0.6

@pytest.mark.skipif(not AZURE_AVAILABLE, reason="Azure AI not configured")
def test_misconception_detection_ambiguous_answer(test_student, test_concept):
    """An incomplete answer should be flagged as incorrect."""
    from app.services.misconception_engine import misconception_engine
    result = misconception_engine.analyze_student_submission(
        student_id=test_student,
        concept_id=test_concept,
        student_answer="Methods do things when you call them.",
    )
    assert result["is_correct"] is False
    assert "reasoning_trace" in result
    assert result["confidence"] > 0
