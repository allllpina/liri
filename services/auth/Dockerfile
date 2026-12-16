# --- Stage 1: build the virtualenv --------------------------------------------
FROM python:3.12-slim AS builder

COPY --from=ghcr.io/astral-sh/uv:0.13 /uv /usr/local/bin/uv

ENV UV_LINK_MODE=copy \
    UV_PYTHON_DOWNLOADS=never \
    UV_COMPILE_BYTECODE=1

WORKDIR /app

# The lock belongs to the whole workspace, so every member's pyproject.toml
# must be present for uv to resolve it.
COPY pyproject.toml uv.lock ./
COPY services/auth/pyproject.toml services/auth/pyproject.toml
COPY services/projects/pyproject.toml services/projects/pyproject.toml
RUN uv sync --locked --no-dev --package auth

# --- Stage 2: runtime (no uv, no build tools, not root) -----------------------
FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PATH="/app/.venv/bin:$PATH"

RUN groupadd --system --gid 10001 appuser \
    && useradd --system --uid 10001 --gid appuser --no-create-home appuser

# The venv must live at the SAME path as in the builder (its scripts hold absolute paths).
COPY --from=builder /app/.venv /app/.venv

WORKDIR /app/services/auth
# Owned by root, readable by appuser: the process cannot rewrite its own code.
COPY services/auth/ ./

USER appuser

CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000", "--proxy-headers", "--forwarded-allow-ips", "*", "--no-access-log"]
