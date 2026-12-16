import hashlib
import hmac
from collections import defaultdict, deque
from datetime import datetime, timedelta, timezone
from time import monotonic
import jwt
from fastapi import Header, HTTPException
from backend.app.core.config import settings

windows = defaultdict(deque)


def hash_key(value: str):
    return hashlib.sha256(value.encode()).hexdigest()


def issue_token(subject: str, role="viewer"):
    if len(settings.jwt_secret) < 32:
        raise ValueError("JWT_SECRET must contain at least 32 characters")
    return jwt.encode(
        {"sub": subject, "role": role, "exp": datetime.now(timezone.utc) + timedelta(minutes=30)},
        settings.jwt_secret,
        algorithm="HS256",
    )


def authenticate(authorization: str):
    if not authorization.startswith("Bearer "):
        raise HTTPException(401, "Bearer authentication required")
    token = authorization[7:]
    if settings.forge_api_key and hmac.compare_digest(hash_key(token), hash_key(settings.forge_api_key)):
        user = {"sub": "local-admin", "role": "admin"}
    else:
        try:
            if len(settings.jwt_secret) < 32:
                raise ValueError("JWT disabled")
            user = jwt.decode(
                token, settings.jwt_secret, algorithms=["HS256"], options={"require": ["exp", "sub", "role"]}
            )
        except (jwt.PyJWTError, ValueError):
            raise HTTPException(401, "Invalid credentials") from None
    return user


def identity(authorization: str = Header(default="")):
    user = authenticate(authorization)
    window = windows[user["sub"]]
    clock = monotonic()
    while window and clock - window[0] > 60:
        window.popleft()
    if len(window) >= settings.rate_limit:
        raise HTTPException(429, "Rate limit exceeded")
    window.append(clock)
    from backend.app.services.tracing import owner_var, stage

    owner_var.set(user["sub"])
    with stage("authentication"):
        pass
    return user


def admin(user):
    if user["role"] != "admin":
        raise HTTPException(403, "Administrator role required")
