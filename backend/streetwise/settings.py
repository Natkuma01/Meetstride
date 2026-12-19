"""Django settings for the Meetstride project (repo and package: streetwise).

Every environment-specific value is read from the environment,
with a safe local default. See .env.example.
"""

import os
from pathlib import Path

from corsheaders.defaults import default_headers
from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent.parent

load_dotenv(BASE_DIR / ".env")


def env_bool(name, default="False"):
    return os.environ.get(name, default).strip().lower() in {"1", "true", "yes", "on"}


def env_list(name, default=""):
    return [item.strip() for item in os.environ.get(name, default).split(",") if item.strip()]


# --- Core -------------------------------------------------------------------

SECRET_KEY = os.environ.get("DJANGO_SECRET_KEY", "")
DEBUG = env_bool("DJANGO_DEBUG", "True")

if not SECRET_KEY:
    if DEBUG:
        SECRET_KEY = "django-insecure-local-development-key-do-not-deploy"
    else:
        raise RuntimeError("DJANGO_SECRET_KEY must be set when DEBUG is off.")

ALLOWED_HOSTS = env_list("DJANGO_ALLOWED_HOSTS", "localhost,127.0.0.1")

# --- Applications -------------------------------------------------------------------

INSTALLED_APPS = [
    "django.contrib.admin",
    "django.contrib.auth",
    "django.contrib.contenttypes",
    "django.contrib.sessions",
    "django.contrib.messages",
    "django.contrib.staticfiles",
    "corsheaders",
    "rest_framework",
    "drf_spectacular",
    # Project apps
    "events",
]

MIDDLEWARE = [
    "django.middleware.security.SecurityMiddleware",
    "corsheaders.middleware.CorsMiddleware",
    "django.contrib.sessions.middleware.SessionMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.auth.middleware.AuthenticationMiddleware",
    "django.contrib.messages.middleware.MessageMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
]

ROOT_URLCONF = "streetwise.urls"
WSGI_APPLICATION = "streetwise.wsgi.application"
ASGI_APPLICATION = "streetwise.asgi.application"

TEMPLATES = [
    {
        "BACKEND": "django.template.backends.django.DjangoTemplates",
        "DIRS": [],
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

# --- Database ---------------------------------------------------------------
# PostgreSQL only. There is no SQLite fallback on purpose, so a missing
# or wrong setting fails loudly instead of silently writing to a local file.

DATABASES = {
    "default": {
        "ENGINE": "django.db.backends.postgresql",
        "NAME": os.environ.get("POSTGRES_DB", "streetwise"),
        "USER": os.environ.get("POSTGRES_USER", "streetwise"),
        "PASSWORD": os.environ.get("POSTGRES_PASSWORD", ""),
        "HOST": os.environ.get("POSTGRES_HOST", "127.0.0.1"),
        "PORT": os.environ.get("POSTGRES_PORT", "5432"),
        "CONN_MAX_AGE": int(os.environ.get("POSTGRES_CONN_MAX_AGE", "60")),
    }
}

DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"

# --- Password validation ----------------------------------------------------

AUTH_PASSWORD_VALIDATORS = [
    {"NAME": "django.contrib.auth.password_validation.UserAttributeSimilarityValidator"},
    {"NAME": "django.contrib.auth.password_validation.MinimumLengthValidator"},
    {"NAME": "django.contrib.auth.password_validation.CommonPasswordValidator"},
    {"NAME": "django.contrib.auth.password_validation.NumericPasswordValidator"},
]

# --- Internationalization ---------------------------------------------------

LANGUAGE_CODE = "en-us"
TIME_ZONE = os.environ.get("DJANGO_TIME_ZONE", "America/New_York")
USE_I18N = True
USE_TZ = True

# --- Static files -----------------------------------------------------------

STATIC_URL = "static/"
STATIC_ROOT = BASE_DIR / "staticfiles"

# --- CORS / CSRF ------------------------------------------------------------
# The React dev server runs on 5173 and Django on 8000. Different ports mean
# different origins, so the browser needs these to allow the calls.

CORS_ALLOWED_ORIGINS = env_list(
    "CORS_ALLOWED_ORIGINS", "http://localhost:5173,http://127.0.0.1:5173"
)
CSRF_TRUSTED_ORIGINS = env_list(
    "CSRF_TRUSTED_ORIGINS", "http://localhost:5173,http://127.0.0.1:5173"
)

# The manage page sends the secret key in this header, so the browser must be
# told that cross-origin calls may carry it.
CORS_ALLOW_HEADERS = [*default_headers, "x-manage-key"]

# --- Security (applied when DEBUG is off) -----------------------------------

if not DEBUG:
    SECURE_SSL_REDIRECT = env_bool("DJANGO_SECURE_SSL_REDIRECT", "True")
    SESSION_COOKIE_SECURE = True
    CSRF_COOKIE_SECURE = True
    SECURE_HSTS_SECONDS = int(os.environ.get("DJANGO_HSTS_SECONDS", "3600"))
    SECURE_HSTS_INCLUDE_SUBDOMAINS = True
    SECURE_PROXY_SSL_HEADER = ("HTTP_X_FORWARDED_PROTO", "https")

# --- REST API ---------------------------------------------------------------
# The API is public in v1.0: no login, no sessions. Leaving authentication
# empty also means browsers do not need a CSRF token to submit an event.

REST_FRAMEWORK = {
    "DEFAULT_AUTHENTICATION_CLASSES": [],
    "DEFAULT_PERMISSION_CLASSES": ["rest_framework.permissions.AllowAny"],
    "DEFAULT_RENDERER_CLASSES": ["rest_framework.renderers.JSONRenderer"],
    "DEFAULT_PARSER_CLASSES": ["rest_framework.parsers.JSONParser"],
    "UNAUTHENTICATED_USER": None,
    # How many reverse proxies sit in front of Django. Rate limits count
    # visitors by IP address. With 0, Django uses the connection address.
    # Behind nginx on the same server set this to 1 (see docs/deploy-aws.md),
    # or every visitor looks like 127.0.0.1 and shares one limit.
    # Never leave it unset in production: unset trusts a header anyone can fake.
    "NUM_PROXIES": int(os.environ.get("NUM_PROXIES", "0")),
    # Builds the OpenAPI spec at /api/schema/ (browse it at /api/docs/).
    "DEFAULT_SCHEMA_CLASS": "drf_spectacular.openapi.AutoSchema",
}

SPECTACULAR_SETTINGS = {
    "TITLE": "Meetstride API",
    "DESCRIPTION": (
        "Public API for the Meetstride v1.0 calendar. No login. "
        "Times: send New York date and times, read UTC instants or the New York fields. "
        "Field errors are {field: [messages]}; other errors are {detail: message}. "
        "See docs/api.md and docs/frontend-integration.md in the repo."
    ),
    "VERSION": "1.0.0",
    "SERVE_INCLUDE_SCHEMA": False,
    # One schema per request/response shape, so generated types read naturally.
    "COMPONENT_SPLIT_REQUEST": True,
    "ENUM_NAME_OVERRIDES": {
        "EventStatusEnum": "events.models.Event.Status",
        "AttendanceModeEnum": "events.models.Event.AttendanceMode",
    },
}

# --- Spam protection --------------------------------------------------------
# Two layers: a hidden "honeypot" form field (see events/views.py) and a
# per-IP rate limit. Rates look like "10/hour". Change them in .env.

EVENT_SUBMIT_RATE = os.environ.get("EVENT_SUBMIT_RATE", "25/hour")
MANAGE_RATE = os.environ.get("MANAGE_RATE", "60/hour")

# The private edit and cancel link (SSP-20). Off in v1.0: submitters email the
# project inbox with their reference number and the admin makes the change in
# Django admin. Set to True in .env to turn the link back on.
MANAGE_LINK_ENABLED = env_bool("MANAGE_LINK_ENABLED", "False")

# How long the edit and cancel link keeps working after the event ends.
MANAGE_LINK_GRACE_DAYS = int(os.environ.get("MANAGE_LINK_GRACE_DAYS", "3"))

# The rate limit needs a cache every gunicorn worker can see. The default
# per-process memory cache would give each worker its own counter. A file
# cache is shared, and needs no Redis, so there is nothing extra to pay for.
CACHES = {
    "default": {
        "BACKEND": "django.core.cache.backends.filebased.FileBasedCache",
        "LOCATION": os.environ.get("DJANGO_CACHE_DIR", str(BASE_DIR / ".cache")),
    }
}

# --- Email ------------------------------------------------------------------
# Site emails send from the project Gmail account over SMTP on port 587
# (AWS blocks port 25). Gmail needs an app password, not the normal password.
# With no EMAIL_HOST_USER set, emails print to the console instead, so local
# development works without any credentials.

EMAIL_HOST_USER = os.environ.get("EMAIL_HOST_USER", "")
EMAIL_HOST_PASSWORD = os.environ.get("EMAIL_HOST_PASSWORD", "")

if EMAIL_HOST_USER and EMAIL_HOST_PASSWORD:
    EMAIL_BACKEND = "django.core.mail.backends.smtp.EmailBackend"
else:
    EMAIL_BACKEND = "django.core.mail.backends.console.EmailBackend"

EMAIL_HOST = os.environ.get("EMAIL_HOST", "smtp.gmail.com")
EMAIL_PORT = int(os.environ.get("EMAIL_PORT", "587"))
EMAIL_USE_TLS = env_bool("EMAIL_USE_TLS", "True")
# Short timeout so a slow mail server cannot hang a visitor's submit request.
EMAIL_TIMEOUT = int(os.environ.get("EMAIL_TIMEOUT", "10"))

DEFAULT_FROM_EMAIL = os.environ.get("DEFAULT_FROM_EMAIL", EMAIL_HOST_USER or "meetstride@gmail.com")
# Where the "new event is waiting" heads-up goes.
ADMIN_NOTIFICATION_EMAIL = os.environ.get(
    "ADMIN_NOTIFICATION_EMAIL", EMAIL_HOST_USER or "meetstride@gmail.com"
)

# Base URL of the React site. Used to build the edit and cancel link in emails.
FRONTEND_BASE_URL = os.environ.get("FRONTEND_BASE_URL", "http://localhost:5173").rstrip("/")
