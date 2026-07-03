# syntax=docker/dockerfile:1

# ---- Stage 1: build dependencies in an isolated venv ----
FROM python:3.12-slim AS builder

WORKDIR /app

# Build deps only needed transiently (e.g. for packages with C extensions like faiss-cpu)
RUN apt-get update && apt-get install -y --no-install-recommends \
    build-essential \
    && rm -rf /var/lib/apt/lists/*

RUN python -m venv /opt/venv
ENV PATH="/opt/venv/bin:$PATH"

COPY pyproject.toml README.md ./
COPY src ./src

RUN pip install --no-cache-dir --upgrade pip && \
    pip install --no-cache-dir .

# ---- Stage 2: minimal runtime image ----
FROM python:3.12-slim AS runtime

# Non-root user for defense-in-depth
RUN groupadd --gid 1000 app && \
    useradd --uid 1000 --gid app --shell /bin/bash --create-home app

WORKDIR /app

COPY --from=builder /opt/venv /opt/venv
COPY --chown=app:app src ./src
COPY --chown=app:app data ./data

ENV PATH="/opt/venv/bin:$PATH" \
    PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1

USER app

EXPOSE 8080

# api.py starts uvicorn bound to 0.0.0.0:8080 (see src/agentic_rag/api.py)
CMD ["python", "-m", "agentic_rag.api"]
