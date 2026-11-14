FROM python:3.12.14-slim-bookworm

RUN apt-get update \
    && apt-get install -y --no-install-recommends \
        curl \
        fonts-liberation \
        libharfbuzz-subset0 \
        libpango-1.0-0 \
        libpangoft2-1.0-0 \
    && rm -rf /var/lib/apt/lists/*

RUN pip install --no-cache-dir uv==0.12.7

WORKDIR /srv
COPY pyproject.toml uv.lock ./
# INSTALL_DEV=true adds pytest and ruff for the Compose test service.
ARG INSTALL_DEV=false
RUN if [ "$INSTALL_DEV" = "true" ]; then \
      uv sync --frozen; \
    else \
      uv sync --frozen --no-dev; \
    fi \
    && /srv/.venv/bin/python -c "import weasyprint"

COPY app/ ./
COPY templates /report_templates
COPY templates /templates
COPY prompts /prompts
COPY data /data
COPY scripts /scripts
ENV PATH="/srv/.venv/bin:$PATH" \
    DJANGO_SETTINGS_MODULE=tadween.settings.dev \
    PYTHONUNBUFFERED=1 \
    REPORT_TEMPLATES_DIR=/report_templates \
    PROMPTS_DIR=/prompts

CMD ["gunicorn", "tadween.wsgi:application", "--bind", "0.0.0.0:8000", "--timeout", "30"]
