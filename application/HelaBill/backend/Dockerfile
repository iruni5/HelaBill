# HelaBill API image (Render free web service, blueprint §2 P1).
# Build from application/HelaBill (the tariff engine is a sibling path dependency):
#   docker build -f backend/Dockerfile -t helabill-api .
FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    UV_COMPILE_BYTECODE=1 \
    UV_LINK_MODE=copy

# Tesseract 5 with English, Sinhala and Tamil data; glib for OpenCV (headless).
RUN apt-get update \
 && apt-get install -y --no-install-recommends \
      tesseract-ocr tesseract-ocr-eng tesseract-ocr-sin tesseract-ocr-tam libglib2.0-0 \
 && rm -rf /var/lib/apt/lists/*

COPY --from=ghcr.io/astral-sh/uv:0.13.8 /uv /usr/local/bin/uv

WORKDIR /app
COPY packages/tariff_engine /app/packages/tariff_engine
COPY backend/pyproject.toml backend/uv.lock /app/backend/
WORKDIR /app/backend
RUN uv sync --frozen --no-dev --no-install-project

COPY backend /app/backend
COPY data/tariffs /app/data/tariffs
COPY data/kb /app/data/kb
COPY data/kb_manifest.yaml /app/data/kb_manifest.yaml

RUN useradd --create-home --uid 10001 helabill && chown -R helabill /app
USER helabill

ENV PATH="/app/backend/.venv/bin:$PATH" \
    APP_ENV=production \
    JOBS_ENABLED=true
EXPOSE 8000
CMD ["sh", "-c", "alembic upgrade head && uvicorn app.main:app --host 0.0.0.0 --port ${PORT:-8000} --proxy-headers"]
