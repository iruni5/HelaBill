"""Health, development sign-in, profile and premises routes (§4)."""

from __future__ import annotations

import hashlib
import hmac
import logging
import secrets
import uuid

import httpx
from fastapi import APIRouter, Request, Response
from sqlalchemy import func, select, text
from sqlalchemy.exc import IntegrityError

from app.api.schemas import DeleteAccount, DevLogin, DevRegister, PremisesCreate, ProfileUpdate
from app.core.errors import ApiError
from app.core.ratelimit import rate_limit
from app.core.security import CurrentUserDep, SettingsDep, issue_local_token
from app.db import repositories as repo
from app.db.models import AuditLog, AuthUser, Document, KbDocument, Premises, Profile
from app.db.session import SessionDep, sessionmaker
from app.integrations.storage import StorageError, get_storage
from app.ocr.tesseract import tesseract_available
from app.services.tariffs import get_tariff_service

router = APIRouter()
log = logging.getLogger("helabill.auth")


# ---------------------------------------------------------------- health (public)


@router.get("/health", tags=["health"])
async def health(settings: SettingsDep) -> dict[str, object]:
    tariffs = get_tariff_service(settings)
    return {
        "status": "ok",
        "version": settings.app_version,
        "environment": settings.app_env,
        "auth_mode": settings.auth_mode,
        "ai_available": settings.ai_configured,
        "ocr_available": tesseract_available(settings),
        "tariffs": {**tariffs.counts(), "allow_draft": tariffs.allow_draft},
    }


_deep_limit = rate_limit("health_deep", lambda: 12, 60)


@router.get("/health/deep", tags=["health"])
async def health_deep(request: Request) -> dict[str, str]:
    await _deep_limit(request)
    try:
        async with sessionmaker()() as session:
            await session.execute(text("select 1"))
    except Exception as exc:  # any driver/network error means the DB is unavailable
        raise ApiError(503, "DB_UNAVAILABLE", "The database is unavailable.") from exc
    return {"db": "ok"}


# ---------------------------------------------------------------- dev auth (local mode)


def _hash_password(password: str) -> str:
    salt = secrets.token_bytes(16)
    digest = hashlib.scrypt(password.encode(), salt=salt, n=2**14, r=8, p=1, dklen=32)
    return f"scrypt$16384$8$1${salt.hex()}${digest.hex()}"


def _verify_password(password: str, stored: str | None) -> bool:
    try:
        _, n, r, p, salt_hex, digest_hex = (stored or "").split("$")
        digest = hashlib.scrypt(
            password.encode(), salt=bytes.fromhex(salt_hex), n=int(n), r=int(r), p=int(p), dklen=32
        )
    except ValueError:
        return False
    return hmac.compare_digest(digest.hex(), digest_hex)


def _require_local(settings: SettingsDep) -> None:
    if settings.auth_mode != "local" or settings.app_env == "production":
        raise ApiError(404, "NOT_FOUND", "Not found")


_auth_limit = rate_limit("dev_auth", lambda: 20, 60)


def _token_response(settings: SettingsDep, user: AuthUser) -> dict[str, object]:
    role = (user.raw_app_meta_data or {}).get("role")
    return {
        "access_token": issue_local_token(settings, user.id, user.email or "", role),
        "token_type": "bearer",
        "expires_in": settings.local_jwt_ttl_seconds,
        "user": {"id": str(user.id), "email": user.email},
    }


@router.post("/dev-auth/register", status_code=201, tags=["dev-auth"])
async def dev_register(
    body: DevRegister, request: Request, session: SessionDep, settings: SettingsDep
) -> dict[str, object]:
    _require_local(settings)
    await _auth_limit(request)
    email = body.email.lower()
    if await session.scalar(select(AuthUser).where(func.lower(AuthUser.email) == email)):
        raise ApiError(409, "EMAIL_TAKEN", "An account with this email already exists.")
    user = AuthUser(
        id=uuid.uuid4(),
        email=email,
        encrypted_password=_hash_password(body.password),
        raw_app_meta_data={},
    )
    session.add(user)
    await session.flush()  # trigger creates the profile row
    profile = await repo.get_profile(session, user.id)
    profile.display_name = body.display_name
    profile.preferred_language = body.preferred_language
    session.add(AuditLog(user_id=user.id, action="register", entity="user", entity_id=str(user.id)))
    await session.commit()
    return _token_response(settings, user)


@router.post("/dev-auth/login", tags=["dev-auth"])
async def dev_login(
    body: DevLogin, request: Request, session: SessionDep, settings: SettingsDep
) -> dict[str, object]:
    _require_local(settings)
    await _auth_limit(request)
    user = await session.scalar(
        select(AuthUser).where(func.lower(AuthUser.email) == body.email.lower())
    )
    if user is None or not _verify_password(body.password, user.encrypted_password):
        raise ApiError(401, "INVALID_CREDENTIALS", "Email or password is incorrect.")
    return _token_response(settings, user)


# ---------------------------------------------------------------- profile


def _premises_out(p: Premises) -> dict[str, object]:
    return {
        "id": str(p.id),
        "nickname": p.nickname,
        "utility": p.utility,
        "tariff_category": p.tariff_category,
        "account_ref_last4": p.account_ref_last4,
        "created_at": p.created_at.isoformat() if p.created_at else None,
    }


async def _me(session: SessionDep, user: CurrentUserDep) -> dict[str, object]:
    profile = await repo.get_profile(session, user.id)
    premises = await repo.list_premises(session, user.id)
    return {
        "id": str(user.id),
        "email": user.email,
        "display_name": profile.display_name,
        "preferred_language": profile.preferred_language,
        "is_admin": user.is_admin,
        "premises": [_premises_out(p) for p in premises],
    }


@router.get("/me", tags=["me"])
async def get_me(session: SessionDep, user: CurrentUserDep) -> dict[str, object]:
    result = await _me(session, user)
    await session.commit()
    return result


@router.patch("/me", tags=["me"])
async def patch_me(
    body: ProfileUpdate, session: SessionDep, user: CurrentUserDep
) -> dict[str, object]:
    profile = await repo.get_profile(session, user.id)
    if "display_name" in body.model_fields_set:
        profile.display_name = (body.display_name or "").strip() or None
    if body.preferred_language is not None:
        profile.preferred_language = body.preferred_language
    profile.updated_at = func.now()
    await session.flush()
    await session.refresh(profile)
    result = await _me(session, user)
    await session.commit()
    return result


@router.delete("/me", status_code=202, tags=["me"])
async def delete_me(
    body: DeleteAccount, session: SessionDep, user: CurrentUserDep, settings: SettingsDep
) -> dict[str, str]:
    """Delete stored files, every row (FK cascade from auth.users) and the auth user (§9)."""
    storage = get_storage(settings)
    paths = (
        await session.scalars(select(Document.storage_path).where(Document.user_id == user.id))
    ).all()
    for path in paths:
        try:
            await storage.delete(path)
        except StorageError:
            log.warning("could not delete a stored file during account deletion")
    if settings.auth_mode == "supabase":
        await _delete_supabase_user(settings, user.id)
        # Supabase cascades auth.users → our tables; make sure rows are gone even if not.
    await session.execute(text("delete from auth.users where id = :id").bindparams(id=user.id))
    session.add(
        AuditLog(
            user_id=None,
            action="delete_account",
            entity="user",
            entity_id=hashlib.sha256(str(user.id).encode()).hexdigest()[:16],
        )
    )
    await session.commit()
    return {"status": "deleted"}


async def _delete_supabase_user(settings: SettingsDep, user_id: uuid.UUID) -> None:
    secret = settings.supabase_secret_key.get_secret_value()
    url = f"{settings.supabase_url.rstrip('/')}/auth/v1/admin/users/{user_id}"
    try:
        async with httpx.AsyncClient(timeout=15) as client:
            response = await client.delete(
                url, headers={"apikey": secret, "Authorization": f"Bearer {secret}"}
            )
    except httpx.HTTPError as exc:
        raise ApiError(503, "AUTH_UNAVAILABLE", "Could not reach the sign-in service.") from exc
    if response.status_code not in (200, 204, 404):
        raise ApiError(503, "AUTH_UNAVAILABLE", "The sign-in service refused the deletion.")


# ---------------------------------------------------------------- premises


@router.get("/premises", tags=["premises"])
async def list_premises(session: SessionDep, user: CurrentUserDep) -> dict[str, object]:
    return {"items": [_premises_out(p) for p in await repo.list_premises(session, user.id)]}


@router.post("/premises", status_code=201, tags=["premises"])
async def create_premises(
    body: PremisesCreate, session: SessionDep, user: CurrentUserDep, settings: SettingsDep
) -> dict[str, object]:
    ref_hash = ref_last4 = None
    if body.account_ref:
        ref_hash = hmac.new(settings.pepper, body.account_ref.encode(), hashlib.sha256).hexdigest()
        ref_last4 = body.account_ref[-4:]
    premises = Premises(
        user_id=user.id,
        nickname=body.nickname.strip(),
        utility=body.utility,
        tariff_category="DOMESTIC",
        account_ref_hash=ref_hash,
        account_ref_last4=ref_last4,
    )
    session.add(premises)
    try:
        await session.flush()
    except IntegrityError as exc:
        await session.rollback()
        raise ApiError(409, "PREMISES_EXISTS", "This account is already added.") from exc
    await session.refresh(premises)
    await session.commit()
    return _premises_out(premises)


# ---------------------------------------------------------------- local file links


@router.get("/files/{token}", tags=["files"], include_in_schema=False)
async def serve_local_file(token: str, settings: SettingsDep) -> Response:
    """Serves development-mode signed links (LocalStorage only)."""
    from app.integrations.storage import LocalStorage

    storage = get_storage(settings)
    if not isinstance(storage, LocalStorage):
        raise ApiError(404, "NOT_FOUND", "Not found")
    path = storage.read_token(token)
    try:
        data = await storage.get(path)
    except StorageError as exc:
        raise ApiError(410, "FILE_EXPIRED", "This file is no longer available.") from exc
    media = (
        "application/pdf"
        if path.endswith(".pdf")
        else ("image/png" if path.endswith(".png") else "image/jpeg")
    )
    return Response(
        data,
        media_type=media,
        headers={"Cache-Control": "private, no-store", "X-Content-Type-Options": "nosniff"},
    )


__all__ = ["KbDocument", "Profile", "router"]
