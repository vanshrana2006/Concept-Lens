"""
End-to-end pipeline verification script.
Tests real backend functionality without hardcoded demo data.
Skips Azure-dependent steps gracefully when Azure is not configured.

Usage: python -m pytest tests/test_e2e_pipeline.py -v -s
"""
import sys
import os
import uuid
import pytest

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from app.db import init_db, engine
from sqlmodel import Session
from app.models.student import Student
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
def test_student_id():
    """Create a fresh test student in the database."""
    student_id = f"e2e_{uuid.uuid4().hex[:8]}"
    with Session(engine) as session:
        session.add(Student(
            id=student_id,
            name="E2E Test Student",
            email=f"{student_id}@e2e.conceptlens.internal",
            hashed_password=hash_password("TestPassword123!")
        ))
        session.commit()
    yield student_id
    with Session(engine) as session:
        s = session.get(Student, student_id)
        if s:
            session.delete(s)
            session.commit()

def test_database_initializes():
    """Database should initialize without errors."""
    init_db()  # Should not raise

def test_rag_index_builds():
    """RAG local index should build without errors."""
    from app.services.rag_pipeline import rag_pipeline
    rag_pipeline._build_local_index()
    # May be empty if no course material files are present — that's fine
    assert hasattr(rag_pipeline, 'chunks')

@pytest.mark.skipif(not AZURE_AVAILABLE, reason="Azure AI not configured")
def test_misconception_detection_roundtrip(test_student_id):
    """Misconception detection should return a structured result without errors."""
    from app.services.misconception_engine import misconception_engine

    # Create a concept in the DB for the test
    from app.models.concept import Concept
    concept_id = f"e2e_concept_{uuid.uuid4().hex[:6]}"
    with Session(engine) as session:
        session.add(Concept(
            id=concept_id,
            name="E2E Test Concept",
            subject="Test",
            description="Basic concept for E2E testing",
            default_question="Explain this concept in your own words."
        ))
        session.commit()

    result = misconception_engine.analyze_student_submission(
        student_id=test_student_id,
        concept_id=concept_id,
        student_answer="I'm not sure what this concept means.",
    )
    assert "attempt_id" in result
    assert "is_correct" in result
    assert "confidence" in result
    assert isinstance(result["is_correct"], bool)
    assert 0.0 <= result["confidence"] <= 1.0

    # Clean up the concept
    with Session(engine) as session:
        c = session.get(Concept, concept_id)
        if c:
            session.delete(c)
            session.commit()
