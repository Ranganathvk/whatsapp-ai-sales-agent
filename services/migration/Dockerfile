# Build from the repository root:
#   docker build -f services/migration/Dockerfile -t migration .
FROM ghcr.io/astral-sh/uv:python3.12-bookworm-slim

WORKDIR /app
ENV PYTHONUNBUFFERED=1 PATH="/app/.venv/bin:$PATH"

COPY pyproject.toml uv.lock ./
RUN uv sync --frozen --no-install-project --extra migration

COPY pkg ./pkg
COPY services/__init__.py ./services/__init__.py
COPY services/migration ./services/migration

RUN useradd --system --no-create-home app
USER app

ENTRYPOINT ["python", "-m", "services.migration.main"]
CMD ["upgrade"]
