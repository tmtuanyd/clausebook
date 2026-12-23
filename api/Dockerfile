# Build from the repository root, because the contracts are in data/:
#   docker build -f api/Dockerfile .
FROM python:3.13-slim AS build
COPY --from=ghcr.io/astral-sh/uv:0.13 /uv /bin/uv
ENV UV_COMPILE_BYTECODE=1 UV_LINK_MODE=copy
WORKDIR /app/api
COPY api/pyproject.toml api/uv.lock ./
RUN uv sync --frozen --no-dev --no-install-project
COPY api/src ./src
COPY api/alembic.ini ./
COPY api/migrations ./migrations
RUN uv sync --frozen --no-dev
# In the image, so that a cold start does not wait for a download.
RUN .venv/bin/clausebook models

FROM python:3.13-slim
RUN useradd --create-home app
WORKDIR /app/api
COPY --from=build --chown=app /app/api /app/api
COPY --chown=app data /app/data
USER app
ENV PATH="/app/api/.venv/bin:$PATH" PYTHONUNBUFFERED=1 LOG_FORMAT=json
EXPOSE 4115
# Indexing skips contracts that are up to date, so this is quick after the first start.
# One process: a second one would load the models again and count searches separately.
CMD ["sh", "-c", "clausebook migrate && clausebook seed && exec uvicorn --factory clausebook.http.app:production_app --host 0.0.0.0 --port ${PORT:-4115} --no-access-log"]
