"""
Authentication API tests — register, login, protected route.
These tests hit the FastAPI app directly without needing an external HTTP server.
"""
import uuid
import pytest
from fastapi.testclient import TestClient
from app.main import app
from app.db import init_db
from app.core.config import settings

JWT_CONFIGURED = bool(settings.JWT_SECRET_KEY)

@pytest.fixture(autouse=True)
def setup_db():
    init_db()

@pytest.fixture()
def client():
    with TestClient(app) as c:
        yield c

def unique_email():
    return f"test_{uuid.uuid4().hex[:8]}@conceptlens.test"


@pytest.mark.skipif(not JWT_CONFIGURED, reason="JWT_SECRET_KEY not configured")
class TestAuth:
    def test_register(self, client):
        """A new user should be able to register and receive a JWT."""
        email = unique_email()
        res = client.post("/api/v1/auth/register", json={
            "name": "Test User",
            "email": email,
            "password": "SecurePass123!"
        })
        assert res.status_code == 200, res.text
        data = res.json()
        assert "access_token" in data
        assert data["student"]["email"] == email

    def test_register_duplicate_email(self, client):
        """Registering with the same email twice should fail with a 4xx error."""
        email = unique_email()
        client.post("/api/v1/auth/register", json={
            "name": "First User",
            "email": email,
            "password": "SecurePass123!"
        })
        res = client.post("/api/v1/auth/register", json={
            "name": "Second User",
            "email": email,
            "password": "DifferentPass123!"
        })
        assert res.status_code in (400, 409), f"Expected 400 or 409, got {res.status_code}: {res.text}"

    def test_login_success(self, client):
        """Registered user can log in and receive a JWT."""
        email = unique_email()
        client.post("/api/v1/auth/register", json={
            "name": "Login Test",
            "email": email,
            "password": "SecurePass123!"
        })
        res = client.post("/api/v1/auth/login", json={"email": email, "password": "SecurePass123!"})
        assert res.status_code == 200
        assert "access_token" in res.json()

    def test_login_wrong_password(self, client):
        """Wrong password should return 401."""
        email = unique_email()
        client.post("/api/v1/auth/register", json={
            "name": "Wrong Pass Test",
            "email": email,
            "password": "CorrectPass123!"
        })
        res = client.post("/api/v1/auth/login", json={"email": email, "password": "WrongPassword!"})
        assert res.status_code == 401

    def test_protected_route_without_token(self, client):
        """Accessing a protected route without a token should return 401."""
        res = client.get("/api/v1/auth/me")
        assert res.status_code == 401

    def test_protected_route_with_valid_token(self, client):
        """Accessing /auth/me with a valid token should return the student profile."""
        email = unique_email()
        reg = client.post("/api/v1/auth/register", json={
            "name": "Me Test",
            "email": email,
            "password": "SecurePass123!"
        })
        token = reg.json()["access_token"]
        res = client.get("/api/v1/auth/me", headers={"Authorization": f"Bearer {token}"})
        assert res.status_code == 200
        assert res.json()["email"] == email

    def test_student_isolation(self, client):
        """Two students should not see each other's documents."""
        # Register two students
        email_a = unique_email()
        email_b = unique_email()
        
        reg_a = client.post("/api/v1/auth/register", json={"name": "Alice", "email": email_a, "password": "Pass123!"})
        reg_b = client.post("/api/v1/auth/register", json={"name": "Bob", "email": email_b, "password": "Pass123!"})
        
        token_a = reg_a.json()["access_token"]
        token_b = reg_b.json()["access_token"]

        # Both should see 0 documents
        docs_a = client.get("/api/v1/documents/", headers={"Authorization": f"Bearer {token_a}"})
        docs_b = client.get("/api/v1/documents/", headers={"Authorization": f"Bearer {token_b}"})
        
        assert docs_a.status_code == 200
        assert docs_b.status_code == 200
        assert docs_a.json()["total_documents"] == 0
        assert docs_b.json()["total_documents"] == 0
