
import uuid
import secrets
from datetime import datetime, timezone
from typing import Literal

from fastapi import APIRouter, Depends, HTTPException
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from pydantic import BaseModel, EmailStr, Field
from sqlalchemy.orm import Session

from Backend.database import get_db
from Backend.models import User, AuthToken
from Backend.auth import (
    hash_password,
    verify_password,
    create_access_token,
    hash_access_token,
    get_token_expiry,
)

router = APIRouter(tags=["Authentication"])

security = HTTPBearer(auto_error=False)


# -----------------------------
# Request schemas
# -----------------------------

class RegisterRequest(BaseModel):
    name: str
    email: EmailStr
    password: str = Field(min_length=8)
    address: str
    city: str
    diet: Literal["veg", "jain", "eggetarian", "nonveg"] = "veg"
    allergens: list[str] = Field(default_factory=list)
    default_budget: int = 500
    latitude: float | None = None
    longitude: float | None = None


class LoginRequest(BaseModel):
    email: EmailStr
    password: str


class EvaluationTokenRequest(BaseModel):
    diet: Literal["veg", "jain", "eggetarian", "nonveg"]
    allergens: list[str] = Field(default_factory=list)
    city: str
    budget: int = 500
    latitude: float | None = None
    longitude: float | None = None


# -----------------------------
# Token helper
# -----------------------------

def save_token(db: Session, user: User):
    raw_token, token_hash = create_access_token()

    auth_token = AuthToken(
        id=uuid.uuid4().hex,
        user_id=user.id,
        token_hash=token_hash,
        expires_at=get_token_expiry(),
    )

    db.add(auth_token)
    db.commit()

    return raw_token


# -----------------------------
# Protected user dependency
# -----------------------------

def get_current_user(
    credentials: HTTPAuthorizationCredentials = Depends(security),
    db: Session = Depends(get_db),
):
    if credentials is None:
        raise HTTPException(
            status_code=401,
            detail="Authentication token is required",
        )

    token_hash = hash_access_token(credentials.credentials)

    auth_token = (
        db.query(AuthToken)
        .filter(AuthToken.token_hash == token_hash)
        .first()
    )

    if auth_token is None or auth_token.revoked_at is not None:
        raise HTTPException(status_code=401, detail="Invalid authentication token")

    expiry = auth_token.expires_at

    # SQLite may return a datetime without timezone information.
    if expiry.tzinfo is None:
        expiry = expiry.replace(tzinfo=timezone.utc)

    if expiry <= datetime.now(timezone.utc):
        raise HTTPException(status_code=401, detail="Authentication token expired")

    user = db.query(User).filter(User.id == auth_token.user_id).first()

    if user is None or not user.is_active:
        raise HTTPException(status_code=401, detail="User account is inactive")

    return user


# -----------------------------
# Register
# -----------------------------

@router.post("/api/auth/register")
def register(
    request: RegisterRequest,
    db: Session = Depends(get_db),
):
    email = str(request.email).lower()

    existing_user = (
        db.query(User)
        .filter(User.email == email)
        .first()
    )

    if existing_user:
        raise HTTPException(status_code=400, detail="Email already registered")

    if request.default_budget < 1:
        raise HTTPException(status_code=400, detail="Budget must be positive")

    user = User(
        id=uuid.uuid4().hex,
        name=request.name,
        email=email,
        password_hash=hash_password(request.password),
        address=request.address,
        city=request.city,
        diet=request.diet,
        allergens=request.allergens,
        default_budget=request.default_budget,
        latitude=request.latitude,
        longitude=request.longitude,
    )

    db.add(user)
    db.commit()
    db.refresh(user)

    token = save_token(db, user)

    return {
        "message": "Registration successful",
        "token": token,
        "user": {
            "id": user.id,
            "name": user.name,
            "email": user.email,
            "city": user.city,
            "diet": user.diet,
            "allergens": user.allergens,
            "default_budget": user.default_budget,
        },
    }


# -----------------------------
# Login
# -----------------------------

@router.post("/api/auth/login")
def login(
    request: LoginRequest,
    db: Session = Depends(get_db),
):
    email = str(request.email).lower()

    user = (
        db.query(User)
        .filter(User.email == email)
        .first()
    )

    if user is None or not verify_password(
        request.password,
        user.password_hash,
    ):
        raise HTTPException(status_code=401, detail="Incorrect email or password")

    if not user.is_active:
        raise HTTPException(status_code=401, detail="User account is inactive")

    token = save_token(db, user)

    return {
        "message": "Login successful",
        "token": token,
    }


# -----------------------------
# Get logged-in user profile
# -----------------------------

@router.get("/api/auth/me")
def get_my_profile(
    current_user: User = Depends(get_current_user),
):
    return {
        "id": current_user.id,
        "name": current_user.name,
        "email": current_user.email,
        "address": current_user.address,
        "city": current_user.city,
        "diet": current_user.diet,
        "allergens": current_user.allergens,
        "default_budget": current_user.default_budget,
        "latitude": current_user.latitude,
        "longitude": current_user.longitude,
    }


# -----------------------------
# Evaluation token endpoint
# -----------------------------

@router.post("/api/eval/token")
def create_evaluation_token(
    request: EvaluationTokenRequest,
    db: Session = Depends(get_db),
):
    if request.budget < 1:
        raise HTTPException(status_code=400, detail="Budget must be positive")

    # A new user is created for every evaluation-token request.
    user = User(
        id=uuid.uuid4().hex,
        name="Evaluation User",
        email=f"eval-{uuid.uuid4().hex}@twiggy.local",
        password_hash=hash_password(secrets.token_urlsafe(24)),
        address=f"{request.city}, India",
        city=request.city,
        diet=request.diet,
        allergens=request.allergens,
        default_budget=request.budget,
        latitude=request.latitude,
        longitude=request.longitude,
    )

    db.add(user)
    db.commit()
    db.refresh(user)

    token = save_token(db, user)

    return {"token": token}
