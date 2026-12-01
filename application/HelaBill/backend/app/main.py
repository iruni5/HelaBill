"""HelaBill API: app factory and lifespan (§10 ``app/main.py``).

Start-up: configure logging → connect the DB → sync tariff YAML into the DB and
load the tariff book (falling back to the YAML files if the DB is down) → start
the background job runner.
"""

from __future__ import annotations

import logging
import time
import uuid
from collections.abc import AsyncIterator, Awaitable, Callable
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request, Response
from fastapi.middleware.cors import CORSMiddleware

from app.api.v1 import assistant, auth_me, bills, documents
from app.core.config import Settings, get_settings
from app.core.errors import install_error_handlers
from app.core.logging import configure_logging, request_id_var
from app.db.session import dispose_engine, init_engine, sessionmaker
from app.jobs.runner import JobRunner
from app.services.tariffs import get_tariff_service

log = logging.getLogger("helabill")


async def load_tariffs(settings: Settings) -> None:
    service = get_tariff_service(settings)
    try:
        async with sessionmaker()() as session:
            inserted = await service.sync_files_to_db(session)
            if inserted:
                log.info("tariff versions added as draft: %s", ", ".join(inserted))
            await service.load_from_db(session)
    except Exception as exc:  # DB paused/unreachable: keep the calculator working (§9)
        log.warning("database unavailable at start-up (%s); using tariff files", type(exc).__name__)
        service.load_from_files()
    counts = service.counts()
    log.info(
        "tariffs loaded from %s: %s verified, %s draft (allow_draft=%s)",
        service.state.loaded_from,
        counts["verified"],
        counts["draft"],
        service.allow_draft,
    )


def create_app(settings: Settings | None = None, *, start_jobs: bool | None = None) -> FastAPI:
    settings = settings or get_settings()

    @asynccontextmanager
    async def lifespan(_: FastAPI) -> AsyncIterator[None]:
        configure_logging(settings.log_level)
        init_engine(settings)
        await load_tariffs(settings)
        runner: JobRunner | None = None
        if settings.jobs_enabled if start_jobs is None else start_jobs:
            runner = JobRunner(settings)
            runner.start()
        if settings.auth_mode == "local":
            log.warning("AUTH_MODE=local: development sign-in is enabled (never use in production)")
        yield
        if runner:
            await runner.stop()
        await dispose_engine()

    app = FastAPI(
        title="HelaBill API",
        version=settings.app_version,
        description="Sri Lankan domestic electricity bill analysis. See docs/api-contract.md.",
        lifespan=lifespan,
        docs_url="/docs" if settings.app_env != "production" else None,
    )
    install_error_handlers(app)
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origin_list,
        allow_credentials=False,
        allow_methods=["GET", "POST", "PATCH", "DELETE", "OPTIONS"],
        allow_headers=["Authorization", "Content-Type"],
        expose_headers=["Retry-After", "X-Request-ID"],
        max_age=600,
    )

    @app.middleware("http")
    async def request_context(
        request: Request, call_next: Callable[[Request], Awaitable[Response]]
    ) -> Response:
        request_id = request.headers.get("x-request-id", "")[:64] or uuid.uuid4().hex[:16]
        token = request_id_var.set(request_id)
        started = time.perf_counter()
        try:
            response = await call_next(request)
            response.headers["X-Request-ID"] = request_id
            response.headers["X-Content-Type-Options"] = "nosniff"
            response.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
            response.headers["X-Frame-Options"] = "DENY"
            response.headers.setdefault("Cache-Control", "no-store")
            if settings.app_env == "production":
                response.headers["Strict-Transport-Security"] = (
                    "max-age=31536000; includeSubDomains"
                )
            log.info(
                "request",
                extra={
                    "method": request.method,
                    "path": request.url.path,
                    "status": response.status_code,
                    "duration_ms": round((time.perf_counter() - started) * 1000, 1),
                },
            )
        finally:
            request_id_var.reset(token)
        return response

    for router in (auth_me.router, bills.router, documents.router, assistant.router):
        app.include_router(router, prefix="/api/v1")

    @app.get("/", include_in_schema=False)
    async def root() -> dict[str, str]:
        return {"name": "HelaBill API", "docs": "/docs", "health": "/api/v1/health"}

    return app


app = create_app()
