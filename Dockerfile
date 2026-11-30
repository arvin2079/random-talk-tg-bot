# ---- build stage: resolve locked dependencies into a venv ----
FROM python:3.12-slim AS builder
COPY --from=ghcr.io/astral-sh/uv:0.12.1 /uv /usr/local/bin/uv
ENV UV_COMPILE_BYTECODE=1 UV_LINK_MODE=copy UV_PYTHON_DOWNLOADS=never
WORKDIR /app
COPY pyproject.toml uv.lock .python-version ./
RUN uv sync --frozen --no-dev --no-install-project

# ---- runtime stage: slim, non-root ----
FROM python:3.12-slim
RUN useradd --create-home --uid 10001 --shell /usr/sbin/nologin app
WORKDIR /app
COPY --from=builder /app/.venv /app/.venv
COPY bot ./bot
COPY dashboard ./dashboard
COPY alembic ./alembic
COPY alembic.ini docker-entrypoint.sh ./
ENV PATH="/app/.venv/bin:$PATH" PYTHONUNBUFFERED=1 PYTHONDONTWRITEBYTECODE=1
USER app
# Bot healthcheck (the dashboard service overrides it in docker-compose.yml)
HEALTHCHECK --interval=60s --timeout=5s --start-period=60s --start-interval=5s --retries=3 \
  CMD python -c "import sys,time; sys.exit(0 if time.time()-int(open('/tmp/bot-heartbeat').read())<120 else 1)"
ENTRYPOINT ["/bin/sh", "./docker-entrypoint.sh"]
