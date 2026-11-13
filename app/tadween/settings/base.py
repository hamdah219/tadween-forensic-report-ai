"""Shared Django settings. Every value comes from the environment."""

import os
from pathlib import Path

from tadween.settings.env import (
    postgres_from_url,
    require_bool,
    require_env,
    require_hosts,
    require_int,
)

BASE_DIR = Path(__file__).resolve().parent.parent.parent

SECRET_KEY = require_env("DJANGO_SECRET_KEY")
DEBUG = False
ALLOWED_HOSTS = require_hosts("ALLOWED_HOSTS")

# Report template JSON files live at the repository root templates/ folder.
# In Docker, REPORT_TEMPLATES_DIR points at /report_templates.
_default_report_templates = BASE_DIR.parent / "templates"
REPORT_TEMPLATES_DIR = Path(os.environ.get("REPORT_TEMPLATES_DIR", str(_default_report_templates)))

# Prompt files live at the repository root prompts/ folder.
# In Docker, PROMPTS_DIR points at /prompts.
_default_prompts = BASE_DIR.parent / "prompts"
PROMPTS_DIR = Path(os.environ.get("PROMPTS_DIR", str(_default_prompts)))

LOGIN_URL = "login"
LOGIN_REDIRECT_URL = "case_list"
LOGOUT_REDIRECT_URL = "login"

INSTALLED_APPS = [
    "django_prometheus",
    "django.contrib.admin",
    "django.contrib.auth",
    "django.contrib.contenttypes",
    "django.contrib.sessions",
    "django.contrib.messages",
    "django.contrib.staticfiles",
    "rest_framework",
    "apps.accounts",
    "apps.cases",
    "apps.findings",
    "apps.report_templates",
    "apps.generation",
    "apps.review",
    "apps.approval",
    "apps.export",
    "apps.audit",
    "apps.api",
]

MIDDLEWARE = [
    "django_prometheus.middleware.PrometheusBeforeMiddleware",
    "django.middleware.security.SecurityMiddleware",
    "django.contrib.sessions.middleware.SessionMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.auth.middleware.AuthenticationMiddleware",
    # Section H: every page requires a signed-in session except views marked login_not_required.
    "django.contrib.auth.middleware.LoginRequiredMiddleware",
    "django.contrib.messages.middleware.MessageMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
    "django_prometheus.middleware.PrometheusAfterMiddleware",
]

ROOT_URLCONF = "tadween.urls"
WSGI_APPLICATION = "tadween.wsgi.application"

DATABASES = {"default": postgres_from_url(require_env("DATABASE_URL"))}

# Behind proxy: trust X-Forwarded-Proto for Secure cookies on HTTPS.
SECURE_PROXY_SSL_HEADER = ("HTTP_X_FORWARDED_PROTO", "https")
_csrf_origins = os.environ.get("CSRF_TRUSTED_ORIGINS", "").strip()
CSRF_TRUSTED_ORIGINS = [
    origin.strip() for origin in _csrf_origins.split(",") if origin.strip()
]

AUTH_PASSWORD_VALIDATORS = [
    {"NAME": "django.contrib.auth.password_validation.UserAttributeSimilarityValidator"},
    {"NAME": "django.contrib.auth.password_validation.MinimumLengthValidator"},
    {"NAME": "django.contrib.auth.password_validation.CommonPasswordValidator"},
    {"NAME": "django.contrib.auth.password_validation.NumericPasswordValidator"},
]

LANGUAGE_CODE = "en-us"
TIME_ZONE = "UTC"
USE_I18N = True
USE_TZ = True
DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"

# Section H: the session cookie is Secure, HttpOnly, and SameSite=Lax.
# The session expires after 30 minutes idle.
SESSION_COOKIE_SECURE = True
SESSION_COOKIE_HTTPONLY = True
SESSION_COOKIE_SAMESITE = "Lax"
SESSION_COOKIE_AGE = 1800
SESSION_SAVE_EVERY_REQUEST = True
CSRF_COOKIE_SECURE = True
CSRF_COOKIE_SAMESITE = "Lax"

TEMPLATES = [
    {
        "BACKEND": "django.template.backends.django.DjangoTemplates",
        "DIRS": [BASE_DIR / "templates"],
        "APP_DIRS": True,
        "OPTIONS": {
            "context_processors": [
                "django.template.context_processors.request",
                "django.contrib.auth.context_processors.auth",
                "django.contrib.messages.context_processors.messages",
            ],
        },
    },
]

STATIC_URL = "static/"
STATICFILES_DIRS = [BASE_DIR / "static"]
STATIC_ROOT = BASE_DIR / "staticfiles"

REST_FRAMEWORK = {
    "DEFAULT_AUTHENTICATION_CLASSES": [
        "rest_framework.authentication.SessionAuthentication",
    ],
    "DEFAULT_PERMISSION_CLASSES": [
        "rest_framework.permissions.IsAuthenticated",
    ],
    "EXCEPTION_HANDLER": "apps.api.exception_handler.tadween_exception_handler",
}

# Shown in I2 completed job version block.
APPLICATION_VERSION = "0.1.0"

REDIS_URL = require_env("REDIS_URL")
CELERY_BROKER_URL = REDIS_URL
CELERY_TASK_IGNORE_RESULT = True
CELERY_TASK_ACKS_LATE = True
CELERY_TASK_REJECT_ON_WORKER_LOST = True
CELERY_BROKER_CONNECTION_RETRY_ON_STARTUP = True
# Section H: soft 180 s, hard 200 s. Prefetch 1 keeps a single job on the worker.
CELERY_TASK_SOFT_TIME_LIMIT = 180
CELERY_TASK_TIME_LIMIT = 200
CELERY_WORKER_PREFETCH_MULTIPLIER = 1

OLLAMA_BASE_URL = require_env("OLLAMA_BASE_URL")
OLLAMA_MODEL = require_env("OLLAMA_MODEL")
OLLAMA_TIMEOUT_S = require_int("OLLAMA_TIMEOUT_S")
OLLAMA_KEEP_ALIVE = require_env("OLLAMA_KEEP_ALIVE")
QUEUE_LIMIT = require_int("QUEUE_LIMIT")
INPUT_CHAR_LIMIT = require_int("INPUT_CHAR_LIMIT")
AI_DRAFTING_ENABLED = require_bool("AI_DRAFTING_ENABLED")

# Approved PDFs (Docker volume pdf_exports on web).
_pdf_dir = os.environ.get("PDF_EXPORTS_DIR", "/srv/pdf_exports").strip()
PDF_EXPORTS_DIR = _pdf_dir or "/srv/pdf_exports"

LOGGING = {
    "version": 1,
    "disable_existing_loggers": False,
    "handlers": {
        "console": {"class": "logging.StreamHandler"},
    },
    "root": {
        "handlers": ["console"],
        "level": "INFO",
    },
}
