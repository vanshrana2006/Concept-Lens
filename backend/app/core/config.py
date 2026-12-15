import json
import os
from typing import List, Union
from pydantic import field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    PROJECT_NAME: str = "ConceptLens AI"
    ENVIRONMENT: str = "development"
    DEBUG: bool = True
    API_V1_PREFIX: str = "/api/v1"

    # CORS — comma-separated string or JSON array; "*" is stripped in production.
    CORS_ORIGINS: List[str] = [
        "http://localhost:5173",
        "http://localhost:3000",
        "http://127.0.0.1:5173",
        "http://127.0.0.1:3000",
    ]

    # Microsoft Azure AI Foundry / OpenAI Settings
    AZURE_AI_FOUNDRY_PROJECT_CONNECTION_STRING: str = ""
    AZURE_OPENAI_ENDPOINT: str = ""
    AZURE_OPENAI_API_KEY: str = ""
    AZURE_OPENAI_DEPLOYMENT_NAME: str = "gpt-5-mini"
    AZURE_OPENAI_EMBEDDING_DEPLOYMENT: str = "text-embedding-3-small"
    AZURE_OPENAI_API_VERSION: str = "2024-06-01"

    # Azure AI Search (Vector + Hybrid RAG)
    AZURE_AI_SEARCH_ENDPOINT: str = ""
    AZURE_AI_SEARCH_KEY: str = ""
    AZURE_AI_SEARCH_INDEX_NAME: str = "conceptlens-course-material"

    # Azure AI Content Understanding / Document Intelligence
    AZURE_CONTENT_UNDERSTANDING_ENDPOINT: str = ""
    AZURE_CONTENT_UNDERSTANDING_KEY: str = ""

    # Azure AI Speech & Whisper
    AZURE_OPENAI_WHISPER_ENDPOINT: str = ""
    AZURE_OPENAI_WHISPER_API_KEY: str = ""
    AZURE_OPENAI_WHISPER_DEPLOYMENT: str = "whisper"
    AZURE_SPEECH_KEY: str = ""
    AZURE_SPEECH_REGION: str = ""

    # Upload configuration
    MAX_FILE_SIZE_MB: int = 100

    # Persistent Object Storage (Vercel Blob when configured; local disk otherwise)
    BLOB_READ_WRITE_TOKEN: str = ""
    BLOB_ACCESS: str = "private"

    # JWT Authentication. A strong random value (>= 32 chars) must be supplied in production.
    JWT_SECRET_KEY: str = ""

    # AI_MODE is deliberately explicit. Production uses Azure and never
    # substitutes invented answers when a configured service is unavailable.
    AI_MODE: str = "azure"

    # Database (SQLite locally, PostgreSQL in production)
    DATABASE_URL: str = "sqlite:///./conceptlens.db"

    # Upload & Storage Directories
    UPLOAD_DIR: str = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(__file__))), "uploads")
    COURSE_MATERIAL_DIR: str = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(__file__))), "data", "course_material")
    MISCONCEPTIONS_FILE: str = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(__file__))), "data", "misconceptions.json")

    model_config = SettingsConfigDict(
        env_file=os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(__file__))), ".env"),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    @field_validator("CORS_ORIGINS", mode="before")
    @classmethod
    def parse_cors_origins(cls, value: Union[str, List[str]]) -> List[str]:
        if isinstance(value, str):
            raw = value.strip()
            if not raw:
                return []
            if raw.startswith("["):
                parsed = json.loads(raw)
                return [str(o).strip().rstrip("/") for o in parsed if str(o).strip()]
            return [o.strip().rstrip("/") for o in raw.split(",") if o.strip()]
        if isinstance(value, list):
            return [str(o).strip().rstrip("/") for o in value if str(o).strip()]
        return []

    @field_validator("DATABASE_URL", mode="before")
    @classmethod
    def normalize_database_url(cls, value: str) -> str:
        url = (value or "").strip()
        if url.startswith("postgres://"):
            return "postgresql://" + url[len("postgres://"):]
        return url or "sqlite:///./conceptlens.db"

    @property
    def is_production(self) -> bool:
        return self.ENVIRONMENT.strip().lower() == "production"

    @property
    def allowed_cors_origins(self) -> List[str]:
        origins = [o for o in self.CORS_ORIGINS if o]
        if self.is_production:
            return [o for o in origins if o != "*"]
        return origins

    @property
    def is_blob_configured(self) -> bool:
        return bool(self.BLOB_READ_WRITE_TOKEN.strip())

    @property
    def database_dialect(self) -> str:
        return "postgresql" if self.DATABASE_URL.startswith("postgresql") else "sqlite"

    @property
    def clean_azure_openai_endpoint(self) -> str:
        """Strips /openai/v1 or trailing slashes from endpoint so AzureOpenAI SDK does not duplicate routes."""
        ep = self.AZURE_OPENAI_ENDPOINT.strip()
        if not ep:
            return ""
        ep = ep.rstrip("/")
        if ep.endswith("/openai/v1"):
            ep = ep[:-len("/openai/v1")].rstrip("/")
        elif ep.endswith("/openai"):
            ep = ep[:-len("/openai")].rstrip("/")
        return ep

    @property
    def is_azure_foundry_configured(self) -> bool:
        return bool(
            (self.AZURE_AI_FOUNDRY_PROJECT_CONNECTION_STRING or (self.AZURE_OPENAI_ENDPOINT and self.AZURE_OPENAI_API_KEY))
        )

    @property
    def is_azure_search_configured(self) -> bool:
        return bool(
            self.AZURE_AI_SEARCH_ENDPOINT
            and self.AZURE_AI_SEARCH_KEY
        )

    @property
    def is_azure_content_understanding_configured(self) -> bool:
        return bool(
            self.AZURE_CONTENT_UNDERSTANDING_ENDPOINT
            and self.AZURE_CONTENT_UNDERSTANDING_KEY
        )

    @property
    def is_azure_speech_configured(self) -> bool:
        return bool(
            self.AZURE_SPEECH_KEY and self.AZURE_SPEECH_REGION
        )

    @property
    def azure_ai_enabled(self) -> bool:
        return self.AI_MODE.lower() == "azure" and self.is_azure_foundry_configured


settings = Settings()

# Ensure directories exist
os.makedirs(settings.UPLOAD_DIR, exist_ok=True)
os.makedirs(settings.COURSE_MATERIAL_DIR, exist_ok=True)
os.makedirs(os.path.dirname(settings.MISCONCEPTIONS_FILE), exist_ok=True)
