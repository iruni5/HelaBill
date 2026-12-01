"""File storage behind one interface (§2 flow 4).

* ``SupabaseStorage``: private Supabase Storage bucket via its REST API, using the
  server-only secret key. Viewing uses a signed URL that expires after minutes.
* ``LocalStorage`` (development): files under ``backend/var/storage``; "signed
  URLs" are HMAC-signed, expiring links served by ``GET /api/v1/files/{token}``.
"""

from __future__ import annotations

import base64
import hashlib
import hmac
import json
import time
from pathlib import Path
from typing import Protocol

import httpx

from app.core.config import Settings
from app.core.errors import ApiError


class StorageError(Exception):
    """Raised when the storage backend is unreachable or rejects an operation."""


class Storage(Protocol):
    async def put(self, path: str, data: bytes, content_type: str) -> None: ...
    async def get(self, path: str) -> bytes: ...
    async def delete(self, path: str) -> None: ...
    async def signed_url(self, path: str, expires_in: int) -> str: ...


class LocalStorage:
    def __init__(self, root: Path, secret: bytes) -> None:
        self.root = root
        self._secret = secret

    def _path(self, path: str) -> Path:
        target = (self.root / path).resolve()
        if self.root.resolve() not in target.parents:
            raise StorageError("invalid storage path")
        return target

    async def put(self, path: str, data: bytes, content_type: str) -> None:
        target = self._path(path)
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(data)

    async def get(self, path: str) -> bytes:
        try:
            return self._path(path).read_bytes()
        except FileNotFoundError as exc:
            raise StorageError("object not found") from exc

    async def delete(self, path: str) -> None:
        self._path(path).unlink(missing_ok=True)

    async def signed_url(self, path: str, expires_in: int) -> str:
        return f"/api/v1/files/{self.make_token(path, expires_in)}"

    def make_token(self, path: str, expires_in: int) -> str:
        payload = json.dumps({"p": path, "e": int(time.time()) + expires_in}).encode()
        body = base64.urlsafe_b64encode(payload).decode().rstrip("=")
        sig = hmac.new(self._secret, body.encode(), hashlib.sha256).hexdigest()
        return f"{body}.{sig}"

    def read_token(self, token: str) -> str:
        """Return the storage path for a valid, unexpired token, else raise 404/410."""
        try:
            body, sig = token.split(".", 1)
        except ValueError as exc:
            raise ApiError(404, "NOT_FOUND", "File not found") from exc
        expected = hmac.new(self._secret, body.encode(), hashlib.sha256).hexdigest()
        if not hmac.compare_digest(expected, sig):
            raise ApiError(404, "NOT_FOUND", "File not found")
        payload = json.loads(base64.urlsafe_b64decode(body + "=" * (-len(body) % 4)))
        if int(payload["e"]) < time.time():
            raise ApiError(410, "LINK_EXPIRED", "This link has expired. Open the bill again.")
        return str(payload["p"])


class SupabaseStorage:
    """Supabase Storage REST client. Not exercised by the automated tests (needs a project)."""

    def __init__(self, base_url: str, secret_key: str, bucket: str) -> None:
        self._base = base_url.rstrip("/") + "/storage/v1"
        self._bucket = bucket
        self._headers = {"apikey": secret_key, "Authorization": f"Bearer {secret_key}"}

    async def _request(self, method: str, url: str, **kwargs: object) -> httpx.Response:
        try:
            async with httpx.AsyncClient(timeout=30, headers=self._headers) as client:
                response = await client.request(method, url, **kwargs)  # type: ignore[arg-type]
        except httpx.HTTPError as exc:
            raise StorageError("storage unreachable") from exc
        if response.status_code >= 400:
            raise StorageError(f"storage error {response.status_code}")
        return response

    async def put(self, path: str, data: bytes, content_type: str) -> None:
        await self._request(
            "POST",
            f"{self._base}/object/{self._bucket}/{path}",
            content=data,
            headers={"Content-Type": content_type, "x-upsert": "false"},
        )

    async def get(self, path: str) -> bytes:
        response = await self._request("GET", f"{self._base}/object/{self._bucket}/{path}")
        return response.content

    async def delete(self, path: str) -> None:
        await self._request("DELETE", f"{self._base}/object/{self._bucket}/{path}")

    async def signed_url(self, path: str, expires_in: int) -> str:
        response = await self._request(
            "POST",
            f"{self._base}/object/sign/{self._bucket}/{path}",
            json={"expiresIn": expires_in},
        )
        signed = str(response.json().get("signedURL") or response.json().get("signedUrl"))
        return f"{self._base}{signed}" if signed.startswith("/") else signed


_storage: Storage | None = None


def get_storage(settings: Settings) -> Storage:
    global _storage
    if _storage is None:
        if settings.storage_backend == "supabase":
            _storage = SupabaseStorage(
                settings.supabase_url,
                settings.supabase_secret_key.get_secret_value(),
                settings.storage_bucket,
            )
        else:
            secret = (settings.local_jwt_secret.get_secret_value() or "dev").encode()
            _storage = LocalStorage(settings.local_storage_dir, secret)
    return _storage


def reset_storage() -> None:
    global _storage
    _storage = None
