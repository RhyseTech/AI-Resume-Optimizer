from datetime import UTC, datetime, timedelta
from uuid import UUID

import jwt
from fastapi.middleware.cors import CORSMiddleware
from ai_resume_c11.config import settings as c11_settings
from fastapi import Depends, FastAPI, Header, HTTPException, status
from pydantic import BaseModel, EmailStr, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from ai_resume_c11.db import get_db
from ai_resume_c11 import models as c11_models  # noqa: F401

from ..config import settings
from ..models import RefreshToken, User
from ..rate_limit import login_limiter
from ..security import decode_token, hash_password, issue_token, verify_password

app = FastAPI(title="AI Resume Optimizer C9 Auth", version="0.1.0")

app.add_middleware(
    CORSMiddleware,
    allow_origins=c11_settings.get_cors_origins_list(),
    allow_methods=["*"],
    allow_headers=["*"],
)



class Credentials(BaseModel):
    email: EmailStr
    password: str = Field(min_length=12, max_length=128)


class RefreshRequest(BaseModel):
    refresh_token: str


class TokenPair(BaseModel):
    access_token: str
    refresh_token: str
    token_type: str = "bearer"


def _tokens(db: Session, user: User) -> TokenPair:
    access, _ = issue_token(user.id, "access", timedelta(minutes=settings.access_token_minutes))
    refresh, jti = issue_token(user.id, "refresh", timedelta(days=settings.refresh_token_days))
    db.add(RefreshToken(user_id=user.id, token_jti=jti, expires_at=datetime.now(UTC) + timedelta(days=settings.refresh_token_days)))
    db.commit()
    return TokenPair(access_token=access, refresh_token=refresh)


@app.get("/health")
def health() -> dict[str, str]:
    return {"service": "c9-auth", "status": "ok"}


@app.post("/api/v1/auth/signup", response_model=TokenPair, status_code=status.HTTP_201_CREATED)
def signup(payload: Credentials, db: Session = Depends(get_db)) -> TokenPair:
    email = payload.email.lower()
    if db.scalar(select(User).where(User.email == email)):
        raise HTTPException(status_code=409, detail="email already registered")
    user = User(email=email, password_hash=hash_password(payload.password))
    db.add(user)
    db.flush()
    return _tokens(db, user)


@app.post("/api/v1/auth/login", response_model=TokenPair)
def login(payload: Credentials, db: Session = Depends(get_db)) -> TokenPair:
    email = payload.email.lower()
    if not login_limiter.allow(email):
        raise HTTPException(status_code=429, detail="too many login attempts")
    user = db.scalar(select(User).where(User.email == email))
    if not user or not user.is_active or not verify_password(payload.password, user.password_hash):
        raise HTTPException(status_code=401, detail="invalid credentials")
    return _tokens(db, user)


@app.post("/api/v1/auth/refresh", response_model=TokenPair)
def refresh(payload: RefreshRequest, db: Session = Depends(get_db)) -> TokenPair:
    try:
        claims = decode_token(payload.refresh_token, "refresh")
        user_id = UUID(claims["sub"])
        stored = db.scalar(select(RefreshToken).where(RefreshToken.token_jti == claims["jti"]))
        if not stored or stored.revoked or stored.expires_at <= datetime.now(UTC):
            raise ValueError("refresh token revoked or expired")
        stored.revoked = True
        user = db.get(User, user_id)
        if not user or not user.is_active:
            raise ValueError("user unavailable")
        return _tokens(db, user)
    except (ValueError, KeyError, jwt.PyJWTError) as error:
        raise HTTPException(status_code=401, detail="invalid refresh token") from error


@app.post("/api/v1/auth/logout", status_code=status.HTTP_204_NO_CONTENT)
def logout(payload: RefreshRequest, db: Session = Depends(get_db)) -> None:
    try:
        claims = decode_token(payload.refresh_token, "refresh")
    except (ValueError, jwt.PyJWTError) as error:
        raise HTTPException(status_code=401, detail="invalid refresh token") from error
    stored = db.scalar(select(RefreshToken).where(RefreshToken.token_jti == claims.get("jti")))
    if stored:
        stored.revoked = True
        db.commit()


@app.get("/api/v1/auth/session")
def session(authorization: str | None = Header(default=None), db: Session = Depends(get_db)) -> dict[str, str | bool]:
    if not authorization or not authorization.lower().startswith("bearer "):
        raise HTTPException(status_code=401, detail="missing bearer token")
    try:
        claims = decode_token(authorization.split(" ", 1)[1], "access")
        user = db.get(User, UUID(claims["sub"]))
    except (ValueError, KeyError, jwt.PyJWTError) as error:
        raise HTTPException(status_code=401, detail="invalid access token") from error
    if not user or not user.is_active:
        raise HTTPException(status_code=401, detail="user unavailable")
    return {"user_id": str(user.id), "email": user.email, "is_active": user.is_active}