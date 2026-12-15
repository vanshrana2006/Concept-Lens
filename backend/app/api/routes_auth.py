"""
Authentication API routes for ConceptLens AI.
Handles student registration, login, and profile retrieval.
"""
import re
import uuid
from fastapi import APIRouter, HTTPException, Depends
from pydantic import BaseModel
from sqlmodel import Session, select
from app.db import get_session
from app.models.student import Student
from app.core.auth import (
    hash_password, verify_password, create_access_token, get_current_student_id, require_jwt_configuration
)

router = APIRouter(prefix="/auth", tags=["Authentication"])


class RegisterRequest(BaseModel):
    name: str
    email: str
    password: str


class LoginRequest(BaseModel):
    email: str
    password: str


@router.post("/register")
def register(payload: RegisterRequest, session: Session = Depends(get_session)):
    """Register a new student account."""
    require_jwt_configuration()
    name = payload.name.strip()
    email = payload.email.strip().lower()
    
    if not name or len(name) < 2 or len(name) > 100:
        raise HTTPException(status_code=400, detail="Name must be between 2 and 100 characters.")
    if not email or not re.match(r"^[^@\s]+@[^@\s]+\.[^@\s]+$", email) or len(email) > 254:
        raise HTTPException(status_code=400, detail="Please provide a valid email address.")
    if not payload.password or len(payload.password) < 6:
        raise HTTPException(status_code=400, detail="Password must be at least 6 characters.")
    if len(payload.password) > 128:
        raise HTTPException(status_code=400, detail="Password must be 128 characters or fewer.")
    
    # Check if email already in use
    existing = session.exec(select(Student).where(Student.email == email)).first()
    if existing:
        raise HTTPException(status_code=400, detail="An account with this email already exists. Please log in.")
    
    student_id = f"stu_{uuid.uuid4().hex[:12]}"
    student = Student(
        id=student_id,
        name=name,
        email=email,
        password_hash=hash_password(payload.password)
    )
    session.add(student)
    session.commit()
    session.refresh(student)
    
    token = create_access_token({"sub": student.id, "email": student.email, "name": student.name})
    return {
        "access_token": token,
        "token_type": "bearer",
        "student": {
            "id": student.id,
            "name": student.name,
            "email": student.email,
            "created_at": student.created_at.isoformat()
        }
    }


@router.post("/login")
def login(payload: LoginRequest, session: Session = Depends(get_session)):
    """Log in with email and password."""
    require_jwt_configuration()
    email = payload.email.strip().lower()
    student = session.exec(select(Student).where(Student.email == email)).first()
    
    if not student or not verify_password(payload.password, student.password_hash):
        raise HTTPException(
            status_code=401,
            detail="Incorrect email or password. Please check your credentials."
        )
    
    token = create_access_token({"sub": student.id, "email": student.email, "name": student.name})
    return {
        "access_token": token,
        "token_type": "bearer",
        "student": {
            "id": student.id,
            "name": student.name,
            "email": student.email,
            "created_at": student.created_at.isoformat()
        }
    }


@router.get("/me")
def get_me(
    student_id: str = Depends(get_current_student_id),
    session: Session = Depends(get_session)
):
    """Get current authenticated student's profile."""
    student = session.get(Student, student_id)
    if not student:
        raise HTTPException(status_code=404, detail="Student profile not found.")
    return {
        "id": student.id,
        "name": student.name,
        "email": student.email,
        "created_at": student.created_at.isoformat()
    }
