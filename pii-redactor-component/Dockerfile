FROM python:3.11-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    PYTHONPATH=/app

WORKDIR /app

COPY requirements.txt .
RUN pip install -r requirements.txt \
    && python -c "import tldextract; tldextract.TLDExtract().update()"

COPY redact_cli.py engine.py redaction-config.yaml ./
COPY detectors ./detectors
COPY redactors ./redactors
COPY tests ./tests

ENTRYPOINT ["python", "redact_cli.py"]
