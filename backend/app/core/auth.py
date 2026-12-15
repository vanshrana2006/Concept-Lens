"""
JWT Authentication Service for ConceptLens AI.
Handles password hashing, token generation, and token verification.
"""
import bcrypt
from datetime import datetime, timedelta, timezone
from typing import Optional, Dict, Any
from jose import JWTError, jwt
from fastapi import HTTPException, Security
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from app.core.config import settings

# --- JWT Bearer Security ---
security_scheme = HTTPBearer(auto_error=False)

ALGORITHM = "HS256"
ACCESS_TOKEN_EXPIRE_MINUTES = 60 * 24 * 7  # 7 days
MIN_PRODUCTION_SECRET_LENGTH = 32


def _get_secret_key() -> str:
    return (settings.JWT_SECRET_KEY or "").strip()


def require_jwt_configuration() -> None:
    secret = _get_secret_key()
    if not secret:
        raise HTTPException(
            status_code=503,
            detail="Sign-in is not configured yet. Ask your administrator to set JWT_SECRET_KEY.",
        )
    if settings.is_production and len(secret) < MIN_PRODUCTION_SECRET_LENGTH:
        raise HTTPException(
            status_code=503,
            detail="Sign-in security configuration is incomplete. JWT_SECRET_KEY must be at least 32 characters in production.",
        )


def hash_password(password: str) -> str:
    return bcrypt.hashpw(password.encode("utf-8"), bcrypt.gensalt()).decode("utf-8")


def verify_password(plain_password: str, hashed_password: str) -> bool:
    if not hashed_password:
        return False
    return bcrypt.checkpw(plain_password.encode("utf-8"), hashed_password.encode("utf-8"))


def create_access_token(data: Dict[str, Any]) -> str:
    require_jwt_configuration()
    to_encode = data.copy()
    expire = datetime.now(timezone.utc) + timedelta(minutes=ACCESS_TOKEN_EXPIRE_MINUTES)
    to_encode.update({"exp": expire})
    return jwt.encode(to_encode, _get_secret_key(), algorithm=ALGORITHM)


def decode_token(token: str) -> Optional[Dict[str, Any]]:
    secret = _get_secret_key()
    if not secret:
        return None
    if settings.is_production and len(secret) < MIN_PRODUCTION_SECRET_LENGTH:
        return None
    try:
        payload = jwt.decode(token, secret, algorithms=[ALGORITHM])
        return payload
    except JWTError:
        return None


def get_current_student_id(
    credentials: Optional[HTTPAuthorizationCredentials] = Security(security_scheme),
) -> str:
    """FastAPI dependency: extracts and validates the JWT, returns student_id."""
    if not credentials:
        raise HTTPException(status_code=401, detail="Not authenticated. Please log in.")

    payload = decode_token(credentials.credentials)
    if not payload:
        raise HTTPException(status_code=401, detail="Token is invalid or expired. Please log in again.")

    student_id = payload.get("sub")
    if not student_id:
        raise HTTPException(status_code=401, detail="Token payload missing student identity.")

    return student_id
