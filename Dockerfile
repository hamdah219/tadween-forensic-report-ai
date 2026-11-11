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
RUN uv sync --frozen --no-dev \
    && /srv/.venv/bin/python -c "import weasyprint"

COPY app/ ./
ENV PATH="/srv/.venv/bin:$PATH" \
    DJANGO_SETTINGS_MODULE=tadween.settings.dev \
    PYTHONUNBUFFERED=1

CMD ["gunicorn", "tadween.wsgi:application", "--bind", "0.0.0.0:8000", "--timeout", "30"]
