"""Token verification and the current-user dependency (§2 flow 2, §9).

* ``supabase`` mode: verify the Supabase access token's signature against the
  project's JWKS (asymmetric keys), plus ``iss``, ``aud`` and ``exp``.
* ``local`` mode (development only): verify HS256 tokens issued by
  ``/api/v1/dev-auth``. This lets the app run end-to-end without Supabase.

The user ID always comes from the verified ``sub`` claim; nothing in the request
body can change it.
"""

from __future__ import annotations

import asyncio
import uuid
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from typing import Annotated, Any

import jwt
from fastapi import Depends, Request
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from .config import Settings, get_settings
from .errors import ApiError

LOCAL_ISSUER = "helabill-local"
_bearer = HTTPBearer(auto_error=False)
_jwks_clients: dict[str, jwt.PyJWKClient] = {}


@dataclass(frozen=True)
class CurrentUser:
    id: uuid.UUID
    email: str | None
    role: str | None

    @property
    def is_admin(self) -> bool:
        return self.role == "admin"


def _unauthenticated(message: str = "Please sign in again.") -> ApiError:
    return ApiError(401, "UNAUTHENTICATED", message, headers={"WWW-Authenticate": "Bearer"})


def issue_local_token(
    settings: Settings, user_id: uuid.UUID, email: str, role: str | None = None
) -> str:
    """Create a development-mode access token (local auth only)."""
    now = datetime.now(UTC)
    claims: dict[str, Any] = {
        "sub": str(user_id),
        "email": email,
        "aud": settings.supabase_jwt_audience,
        "iss": LOCAL_ISSUER,
        "iat": now,
        "exp": now + timedelta(seconds=settings.local_jwt_ttl_seconds),
        "app_metadata": {"role": role} if role else {},
    }
    return jwt.encode(claims, settings.local_jwt_secret.get_secret_value(), algorithm="HS256")


def _jwks_client(url: str) -> jwt.PyJWKClient:
    client = _jwks_clients.get(url)
    if client is None:
        client = jwt.PyJWKClient(url, cache_keys=True, lifespan=3600, timeout=10)
        _jwks_clients[url] = client
    return client


async def decode_token(token: str, settings: Settings) -> dict[str, Any]:
    """Verify ``token`` and return its claims, or raise 401."""
    try:
        if settings.auth_mode == "local":
            return jwt.decode(
                token,
                settings.local_jwt_secret.get_secret_value(),
                algorithms=["HS256"],
                audience=settings.supabase_jwt_audience,
                issuer=LOCAL_ISSUER,
                options={"require": ["exp", "sub", "aud", "iss"]},
            )
        client = _jwks_client(settings.supabase_jwks_url)
        # PyJWKClient uses blocking urllib; keys are cached so this is rare.
        signing_key = await asyncio.to_thread(client.get_signing_key_from_jwt, token)
        return jwt.decode(
            token,
            signing_key.key,
            algorithms=["RS256", "ES256"],
            audience=settings.supabase_jwt_audience,
            issuer=f"{settings.supabase_url.rstrip('/')}/auth/v1",
            options={"require": ["exp", "sub", "aud", "iss"]},
        )
    except jwt.ExpiredSignatureError as exc:
        raise _unauthenticated("Your session has expired. Please sign in again.") from exc
    except jwt.PyJWKClientError as exc:
        raise ApiError(503, "AUTH_UNAVAILABLE", "Sign-in service is unreachable.") from exc
    except jwt.InvalidTokenError as exc:
        raise _unauthenticated() from exc


async def get_current_user(
    request: Request,
    credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(_bearer)],
    settings: Annotated[Settings, Depends(get_settings)],
) -> CurrentUser:
    if credentials is None or credentials.scheme.lower() != "bearer":
        raise _unauthenticated("Sign in to continue.")
    claims = await decode_token(credentials.credentials, settings)
    try:
        user_id = uuid.UUID(str(claims["sub"]))
    except (KeyError, ValueError) as exc:
        raise _unauthenticated() from exc
    app_metadata = claims.get("app_metadata") or {}
    role = app_metadata.get("role") if isinstance(app_metadata, dict) else None
    user = CurrentUser(id=user_id, email=claims.get("email"), role=role)
    request.state.user_id = str(user_id)
    return user


async def get_admin_user(user: Annotated[CurrentUser, Depends(get_current_user)]) -> CurrentUser:
    if not user.is_admin:
        raise ApiError(403, "FORBIDDEN", "Administrator access is required.")
    return user


CurrentUserDep = Annotated[CurrentUser, Depends(get_current_user)]
AdminUserDep = Annotated[CurrentUser, Depends(get_admin_user)]
SettingsDep = Annotated[Settings, Depends(get_settings)]
