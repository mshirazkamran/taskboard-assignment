# Image for the web application (Stage 3: Containerized Deployment)
FROM ghcr.io/astral-sh/uv:python3.14-bookworm-slim

WORKDIR /srv
ENV UV_COMPILE_BYTECODE=1 \
    UV_LINK_MODE=copy \
    PATH="/srv/.venv/bin:$PATH"

# 1) dependencies first, so this layer is cached until pyproject/uv.lock change
COPY pyproject.toml uv.lock ./
RUN uv sync --frozen --no-dev --no-install-project

# 2) then the application code
COPY app ./app

USER nobody
EXPOSE 8000
CMD ["gunicorn", "--preload", "--workers", "2", "--bind", "0.0.0.0:8000", "app.main:create_app()"]
