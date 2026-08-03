FROM python:3.14-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1

WORKDIR /app

RUN apt-get update \
    && apt-get install --no-install-recommends --yes curl \
    && rm -rf /var/lib/apt/lists/* \
    && useradd --create-home --uid 1000 --shell /usr/sbin/nologin appuser

COPY pyproject.toml README.md ./
COPY src ./src
COPY .streamlit ./.streamlit

RUN python -m pip install --upgrade pip \
    && python -m pip install '.[ui]' \
    && mkdir -p /app/data/uploads /app/data/processed /app/reports \
    && chown -R appuser:appuser /app/data /app/reports

USER appuser

EXPOSE 8501

HEALTHCHECK --interval=10s --timeout=3s --start-period=20s --retries=6 \
    CMD curl --fail --silent http://localhost:8501/_stcore/health || exit 1

CMD ["python", "-m", "streamlit", "run", "src/ab_test_lab/ui/app.py", "--server.address=0.0.0.0", "--server.port=8501"]
