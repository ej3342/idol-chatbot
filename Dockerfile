FROM python:3.12-slim
COPY --from=ghcr.io/astral-sh/uv:0.14.0 /uv /bin/

WORKDIR /app
ENV PATH="/app/.venv/bin:$PATH" PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1

COPY pyproject.toml uv.lock README.md ./
RUN uv sync --locked --no-dev --no-install-project --no-cache

COPY app/ ./app/
COPY data/ ./data/
ARG GIT_SHA=unknown
ENV GIT_SHA=$GIT_SHA

# 코드와 프로필 원본은 읽기 전용으로 두고, DB와 사진을 보관할 경로만 앱에 맡깁니다.
RUN useradd --uid 10001 --create-home idol && install -d -o idol -g idol /app/var /app/var/photos
USER idol
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
