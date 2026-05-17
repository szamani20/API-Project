# syntax=docker/dockerfile:1.7
FROM python:3.14-slim-bookworm

# Bring in the uv binary from the official image.
COPY --from=ghcr.io/astral-sh/uv:latest /uv /uvx /bin/

# uv config for container use: compile bytecode, copy-link, no Python downloads.
ENV UV_COMPILE_BYTECODE=1 \
    UV_LINK_MODE=copy \
    UV_PYTHON_DOWNLOADS=never \
    UV_PROJECT_ENVIRONMENT=/app/.venv \
    PATH="/app/.venv/bin:$PATH"

WORKDIR /app

# Install dependencies into the project venv (cached layer).
COPY pyproject.toml uv.lock ./
RUN uv sync --frozen --no-install-project --no-dev

# Copy the application sources.
COPY app/ ./app/
COPY config/ ./config/
COPY prompts/ ./prompts/
COPY main.py ./

# Ensure the SQLite data directory exists; contents come from a volume at runtime.
RUN mkdir -p /app/data

EXPOSE 8000

# Bind to 0.0.0.0 so the port is reachable from the host (overrides config.yaml).
CMD ["uvicorn", "app.api:app", "--host", "0.0.0.0", "--port", "8000"]