# Separate image containing only the Selenium test cases + their dependencies (Stage 4)
FROM ghcr.io/astral-sh/uv:python3.14-bookworm-slim

WORKDIR /tests
ENV UV_COMPILE_BYTECODE=1 \
    UV_LINK_MODE=copy \
    PATH="/tests/.venv/bin:$PATH"

COPY pyproject.toml uv.lock ./
RUN uv sync --frozen --no-install-project

COPY conftest.py test_taskboard.py ./

# JUnit XML goes to /reports (mounted from the Jenkins workspace)
CMD ["pytest", "-v", "-p", "no:cacheprovider", "--junitxml=/reports/report.xml"]
