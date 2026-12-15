"""
Deployment readiness, security hardening, storage, and isolation tests.
"""
import uuid
from unittest.mock import MagicMock, patch

import pytest
from fastapi.testclient import TestClient

from app.core.config import Settings, settings
from app.db import init_db
from app.main import app
from app.services.storage_service import StorageService


@pytest.fixture(autouse=True)
def setup_db():
    init_db()


@pytest.fixture()
def client():
    with TestClient(app) as c:
        yield c


def _register_student(client: TestClient, name: str) -> tuple[str, str]:
    email = f"sec_{uuid.uuid4().hex[:8]}@conceptlens.test"
    res = client.post(
        "/api/v1/auth/register",
        json={"name": name, "email": email, "password": "StrongPassword123!"},
    )
    assert res.status_code == 200, res.text
    data = res.json()
    return data["access_token"], data["student"]["id"]


def test_health_and_security_headers(client: TestClient):
    res = client.get("/api/health")
    assert res.status_code == 200
    body = res.json()
    assert body["status"] == "healthy"
    assert "database" in body
    assert "storage" in body
    assert "authentication_configured" in body

    assert res.headers.get("x-content-type-options") == "nosniff"
    assert res.headers.get("x-frame-options") == "DENY"
    assert res.headers.get("referrer-policy") == "strict-origin-when-cross-origin"


def test_unauthenticated_uploads_mount_removed(client: TestClient):
    res = client.get("/uploads/nonexistent.txt")
    assert res.status_code == 404


def test_corpus_students_does_not_expose_password_hash(client: TestClient):
    token, sid = _register_student(client, "Safe Profile")
    res = client.get("/api/v1/corpus/students", headers={"Authorization": f"Bearer {token}"})
    assert res.status_code == 200
    students = res.json()["students"]
    assert len(students) == 1
    assert students[0]["id"] == sid
    assert "password_hash" not in students[0]


def test_document_upload_preview_isolation_and_delete(client: TestClient, monkeypatch):
    # Force local RAG + local storage for deterministic offline testing
    monkeypatch.setattr(settings, "AZURE_AI_SEARCH_ENDPOINT", "")
    monkeypatch.setattr(settings, "BLOB_READ_WRITE_TOKEN", "")

    token_a, _ = _register_student(client, "Owner A")
    token_b, _ = _register_student(client, "Intruder B")

    upload_res = client.post(
        "/api/v1/documents/upload",
        headers={"Authorization": f"Bearer {token_a}"},
        files={"file": ("notes.txt", b"Binary search runs in O(log n) time.", "text/plain")},
        data={"subject": "Algorithms"},
    )
    assert upload_res.status_code == 200, upload_res.text
    doc_id = upload_res.json()["document_id"]

    # Owner can list and preview
    list_a = client.get("/api/v1/documents/", headers={"Authorization": f"Bearer {token_a}"})
    assert list_a.status_code == 200
    assert any(d["document_id"] == doc_id for d in list_a.json()["documents"])

    prev_a = client.get(f"/api/v1/documents/{doc_id}/preview", headers={"Authorization": f"Bearer {token_a}"})
    assert prev_a.status_code == 200
    assert b"Binary search" in prev_a.content

    # Student B cannot list, preview, or delete Student A's document
    list_b = client.get("/api/v1/documents/", headers={"Authorization": f"Bearer {token_b}"})
    assert list_b.status_code == 200
    assert not any(d["document_id"] == doc_id for d in list_b.json()["documents"])

    prev_b = client.get(f"/api/v1/documents/{doc_id}/preview", headers={"Authorization": f"Bearer {token_b}"})
    assert prev_b.status_code == 403

    del_b = client.delete(f"/api/v1/documents/{doc_id}", headers={"Authorization": f"Bearer {token_b}"})
    assert del_b.status_code == 403

    # Owner deletes cleanly
    del_a = client.delete(f"/api/v1/documents/{doc_id}", headers={"Authorization": f"Bearer {token_a}"})
    assert del_a.status_code == 200

    prev_after = client.get(f"/api/v1/documents/{doc_id}/preview", headers={"Authorization": f"Bearer {token_a}"})
    assert prev_after.status_code == 404


def test_storage_service_path_traversal_blocked():
    svc = StorageService()
    with pytest.raises(ValueError, match="Invalid storage filename path"):
        svc._safe_local_path("../../etc/passwd")


def test_storage_service_vercel_blob_roundtrip(monkeypatch):
    monkeypatch.setattr(settings, "BLOB_READ_WRITE_TOKEN", "vercel_blob_rw_test_token")
    monkeypatch.setattr(settings, "BLOB_ACCESS", "private")

    put_result = MagicMock()
    put_result.url = "https://example.private.blob.vercel-storage.com/uploads/s1/doc.txt"
    get_result = MagicMock()
    get_result.body = b"persisted content"

    with patch("vercel.blob.sync.put_blob", return_value=put_result) as mock_put, \
         patch("vercel.blob.sync.get_blob", return_value=get_result) as mock_get, \
         patch("vercel.blob.sync.delete_blob") as mock_del:
        svc = StorageService()
        url = svc.save_file("doc.txt", b"persisted content", "s1", "text/plain")
        assert url == put_result.url
        mock_put.assert_called_once()

        data = svc.read_file("doc.txt", url)
        assert data == b"persisted content"
        mock_get.assert_called_once()

        svc.delete_file("doc.txt", url)
        mock_del.assert_called_once()


def test_production_config_sanitization():
    cfg = Settings(
        ENVIRONMENT="production",
        CORS_ORIGINS="https://app.example.com/, *",
        DATABASE_URL="postgres://user:pass@host/db?sslmode=require",
        JWT_SECRET_KEY="x" * 40,
    )
    assert cfg.allowed_cors_origins == ["https://app.example.com"]
    assert cfg.DATABASE_URL == "postgresql://user:pass@host/db?sslmode=require"
    assert cfg.database_dialect == "postgresql"
