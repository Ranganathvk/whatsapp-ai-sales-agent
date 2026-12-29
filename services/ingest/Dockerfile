# Build from the repository root:
#   docker build -f services/ingest/Dockerfile -t ingest .
FROM ghcr.io/astral-sh/uv:python3.12-bookworm-slim

WORKDIR /app
ENV PYTHONUNBUFFERED=1 PATH="/app/.venv/bin:$PATH"

COPY pyproject.toml uv.lock ./
RUN uv sync --frozen --no-install-project

COPY pkg ./pkg
COPY services/__init__.py ./services/__init__.py
COPY services/ingest ./services/ingest

RUN useradd --system --no-create-home app \
    && mkdir -p /uploads \
    && chown app:app /uploads
USER app

EXPOSE 8001
ENTRYPOINT ["python", "-m", "services.ingest.main"]
CMD ["serve"]