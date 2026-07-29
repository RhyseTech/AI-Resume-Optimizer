"""
Shared JWT authentication dependency for FastAPI services.

Usage:
    from ai_resume_c11.jwt_auth import require_auth, UserClaims

    @app.get("/protected")
    def protected(claims: UserClaims = Depends(require_auth)):
        return {"user_id": claims.user_id}
"""
from __future__ import annotations

from dataclasses import dataclass

import jwt
from fastapi import Depends, Header, HTTPException, status

from .config import settings


@dataclass
class UserClaims:
    user_id: str
    email: str | None = None
    token_type: str = "access"


def require_auth(authorization: str | None = Header(default=None)) -> UserClaims:
    """
    FastAPI dependency that validates an ``Authorization: Bearer <token>`` header.
    Raises HTTP 401 on missing or invalid tokens.
    """
    if not authorization or not authorization.lower().startswith("bearer "):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="missing or invalid Authorization header",
            headers={"WWW-Authenticate": "Bearer"},
        )
    token = authorization.split(" ", 1)[1]
    try:
        claims = jwt.decode(
            token,
            settings.jwt_secret_key,
            algorithms=["HS256"],
            options={"require": ["sub", "exp", "type"]},
        )
        if claims.get("type") != "access":
            raise ValueError("token type is not 'access'")
        return UserClaims(
            user_id=claims["sub"],
            email=claims.get("email"),
            token_type=claims["type"],
        )
    except (jwt.ExpiredSignatureError,) as exc:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="access token has expired",
            headers={"WWW-Authenticate": "Bearer"},
        ) from exc
    except (jwt.PyJWTError, ValueError, KeyError) as exc:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="invalid access token",
            headers={"WWW-Authenticate": "Bearer"},
        ) from exc
