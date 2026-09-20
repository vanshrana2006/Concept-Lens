import os
import json
from sqlmodel import SQLModel, create_engine, Session, select
from app.core.config import settings
from app.models.student import Student
from app.models.concept import Concept
from app.models.misconception import Misconception
from app.models.document import Document  # noqa: F401 — ensures table is registered
from app.models.quiz import QuizSession, QuizQuestion, QuizAttempt  # noqa: F401
from app.models.study_plan import StudyPlan, StudyPlanTask  # noqa: F401
from app.models.rag_chunk import RAGChunk  # noqa: F401
from app.models.topic_preference import TopicPreference

# Database Engine
connect_args = {"check_same_thread": False} if "sqlite" in settings.DATABASE_URL else {}
engine = create_engine(settings.DATABASE_URL, echo=False, connect_args=connect_args)


def get_session():
    with Session(engine) as session:
        yield session


def init_db():
    """Initialize database tables. Students register through the authenticated API."""
    SQLModel.metadata.create_all(engine)
    
    # Auto-migration for SQLite: ensure newly added columns exist on documents table
    try:
        from sqlalchemy import text
        with engine.connect() as conn:
            if "sqlite" in settings.DATABASE_URL:
                cursor = conn.execute(text("PRAGMA table_info(documents);"))
                existing_cols = {row[1] for row in cursor.fetchall()}
                if "modality" not in existing_cols:
                    conn.execute(text("ALTER TABLE documents ADD COLUMN modality VARCHAR DEFAULT 'document';"))
                if "duration_seconds" not in existing_cols:
                    conn.execute(text("ALTER TABLE documents ADD COLUMN duration_seconds FLOAT;"))
                if "mime_type" not in existing_cols:
                    conn.execute(text("ALTER TABLE documents ADD COLUMN mime_type VARCHAR;"))
                if "transcript_confidence" not in existing_cols:
                    conn.execute(text("ALTER TABLE documents ADD COLUMN transcript_confidence FLOAT;"))
                conn.commit()
    except Exception as e:
        print(f"[init_db] Column migration check note: {e}")
    
    with Session(engine) as session:
        # Seed Concepts and Misconceptions from taxonomy file if available
        # These are subject-area templates; real student questions use any uploaded material.
        if os.path.exists(settings.MISCONCEPTIONS_FILE):
            try:
                with open(settings.MISCONCEPTIONS_FILE, "r", encoding="utf-8") as f:
                    tax_data = json.load(f)
                    
                for c_data in tax_data.get("concepts", []):
                    existing_concept = session.get(Concept, c_data["id"])
                    if not existing_concept:
                        concept = Concept(
                            id=c_data["id"],
                            name=c_data["name"],
                            subject=c_data.get("subject", "General"),
                            description=c_data.get("description", ""),
                            default_question=c_data.get("default_question", "")
                        )
                        session.add(concept)

                for m_data in tax_data.get("misconceptions", []):
                    existing_m = session.get(Misconception, m_data["id"])
                    if not existing_m:
                        misconception = Misconception(
                            id=m_data["id"],
                            concept_id=m_data["concept_id"],
                            label=m_data["label"],
                            description=m_data["description"],
                            remediation_strategy=m_data["remediation_strategy"],
                            trigger_phrases=json.dumps(m_data.get("common_trigger_phrases", []))
                        )
                        session.add(misconception)
            except Exception as e:
                print(f"[init_db] Warning loading taxonomy: {e}")

        session.commit()
    print("[init_db] Database initialized.")
