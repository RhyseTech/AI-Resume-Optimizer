from datetime import UTC, datetime, timedelta
from uuid import UUID, uuid4

import jwt
from pwdlib import PasswordHash

from .config import settings

password_hash = PasswordHash.recommended()


def hash_password(password: str) -> str:
    return password_hash.hash(password)


def verify_password(password: str, encoded: str) -> bool:
    return password_hash.verify(password, encoded)


def issue_token(user_id: UUID, token_type: str, lifetime: timedelta) -> tuple[str, str]:
    jti = str(uuid4())
    now = datetime.now(UTC)
    claims = {"sub": str(user_id), "type": token_type, "iss": settings.jwt_issuer, "iat": now, "exp": now + lifetime, "jti": jti}
    return jwt.encode(claims, settings.jwt_secret_key, algorithm="HS256"), jti


def decode_token(token: str, expected_type: str) -> dict:
    claims = jwt.decode(token, settings.jwt_secret_key, algorithms=["HS256"], issuer=settings.jwt_issuer)
    if claims.get("type") != expected_type:
        raise ValueError("invalid token type")
    return claims
