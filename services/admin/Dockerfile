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

RUN useradd --system --no-create-home app
USER app

EXPOSE 8000
CMD ["python", "-m", "services.admin.main"]
