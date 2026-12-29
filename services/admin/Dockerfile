# Build from the repository root:
#   docker build -f services/admin/Dockerfile -t admin .
FROM ghcr.io/astral-sh/uv:python3.12-bookworm-slim

WORKDIR /app
ENV PYTHONUNBUFFERED=1 PATH="/app/.venv/bin:$PATH"

COPY pyproject.toml uv.lock ./
RUN uv sync --frozen --no-install-project

COPY pkg ./pkg
COPY services/__init__.py ./services/__init__.py
COPY services/admin ./services/admin

RUN useradd --system --no-create-home app \
    && mkdir -p /uploads \
    && chown app:app /uploads
USER app

EXPOSE 8000
CMD ["uvicorn", "services.admin.app:app", "--host", "0.0.0.0", "--port", "8000"]