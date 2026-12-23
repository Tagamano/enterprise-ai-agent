FROM python:3.11-slim-bookworm
COPY --from=ghcr.io/astral-sh/uv:0.13.1 /uv /usr/local/bin/uv

WORKDIR /app
ENV UV_PYTHON_DOWNLOADS=never \
    PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1 \
    PATH="/app/.venv/bin:$PATH"

COPY pyproject.toml uv.lock README.md ./
RUN uv sync --locked --no-dev --no-install-project --no-cache

COPY src/ ./src/
RUN uv sync --locked --no-dev --no-editable --no-cache \
    && useradd --create-home --uid 10001 agent \
    && install -d -o agent -g agent /app/data /app/data/chroma
COPY knowledge/ ./knowledge/
USER agent
RUN python -c "from enterprise_ai_agent.web import static; import chromadb; assert all((static / f).is_file() for f in ('index.html', 'style.css', 'chat.js'))"

EXPOSE 8000
CMD ["sh", "-ec", "build-index && exec uvicorn enterprise_ai_agent.web:app --host 0.0.0.0 --port 8000"]
