import os
import json
from sqlalchemy import text
from sqlmodel import SQLModel, create_engine, Session
from app.core.config import settings
from app.models.student import Student  # noqa: F401
from app.models.concept import Concept
from app.models.misconception import Misconception
from app.models.attempt import Attempt  # noqa: F401
from app.models.intervention import Intervention  # noqa: F401
from app.models.document import Document  # noqa: F401
from app.models.quiz import QuizSession, QuizQuestion, QuizAttempt  # noqa: F401
from app.models.study_plan import StudyPlan, StudyPlanTask  # noqa: F401
from app.models.rag_chunk import RAGChunk  # noqa: F401
from app.models.topic_preference import TopicPreference  # noqa: F401

# Database Engine — supports SQLite locally and PostgreSQL (with connection pooling) in production.
is_sqlite = settings.DATABASE_URL.startswith("sqlite")
engine_kwargs = (
    {"connect_args": {"check_same_thread": False}}
    if is_sqlite
    else {"pool_pre_ping": True, "pool_recycle": 300}
)
engine = create_engine(settings.DATABASE_URL, echo=False, **engine_kwargs)


def get_session():
    with Session(engine) as session:
        yield session


def check_db_connection() -> bool:
    """Verify the database responds to a lightweight query."""
    try:
        with engine.connect() as conn:
            conn.execute(text("SELECT 1"))
        return True
    except Exception:
        return False


def init_db():
    """Initialize database tables and safely apply additive column migrations."""
    SQLModel.metadata.create_all(engine)

    # Safe additive column migrations for existing SQLite and PostgreSQL databases
    try:
        with engine.connect() as conn:
            if is_sqlite:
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
                if "storage_url" not in existing_cols:
                    conn.execute(text("ALTER TABLE documents ADD COLUMN storage_url VARCHAR;"))
            else:
                conn.execute(text("ALTER TABLE documents ADD COLUMN IF NOT EXISTS modality VARCHAR DEFAULT 'document';"))
                conn.execute(text("ALTER TABLE documents ADD COLUMN IF NOT EXISTS duration_seconds DOUBLE PRECISION;"))
                conn.execute(text("ALTER TABLE documents ADD COLUMN IF NOT EXISTS mime_type VARCHAR;"))
                conn.execute(text("ALTER TABLE documents ADD COLUMN IF NOT EXISTS transcript_confidence DOUBLE PRECISION;"))
                conn.execute(text("ALTER TABLE documents ADD COLUMN IF NOT EXISTS storage_url VARCHAR;"))
            conn.commit()
    except Exception as e:
        print(f"[init_db] Column migration check note: {e}")

    with Session(engine) as session:
        # Seed Concepts and Misconceptions from taxonomy file if available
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
                            default_question=c_data.get("default_question", ""),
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
                            trigger_phrases=json.dumps(m_data.get("common_trigger_phrases", [])),
                        )
                        session.add(misconception)
            except Exception as e:
                print(f"[init_db] Warning loading taxonomy: {e}")

        session.commit()
    print(f"[init_db] Database initialized ({settings.database_dialect}).")
