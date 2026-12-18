"""Settings shared by every environment. local.py and production.py add what differs."""

import os
from pathlib import Path

# backend/, two folders up from config/settings/.
BASE_DIR = Path(__file__).resolve().parent.parent.parent

SECRET_KEY = os.getenv("SECRET_KEY")

CORS_ALLOW_CREDENTIALS = True  # Ensures cookies (CSRF token, sessionid) are sent

CSRF_COOKIE_HTTPONLY = False  # Allow frontend access
CSRF_COOKIE_SAMESITE = "Lax"  # Helps CSRF protection

# Application definition

INSTALLED_APPS = [
    "corsheaders",
    "django.contrib.admin",
    "django.contrib.auth",
    "django.contrib.contenttypes",
    "django.contrib.sessions",
    "django.contrib.messages",
    "django.contrib.staticfiles",
    "rest_framework",
    "drf_spectacular",
    "accounts",
    "family_bot",
]

MIDDLEWARE = [
    "corsheaders.middleware.CorsMiddleware",
    "django.middleware.security.SecurityMiddleware",
    "django.middleware.http.ConditionalGetMiddleware",
    "django.contrib.sessions.middleware.SessionMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.auth.middleware.AuthenticationMiddleware",
    "django.contrib.messages.middleware.MessageMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
]

ROOT_URLCONF = "config.urls"

TEMPLATES = [
    {
        "BACKEND": "django.template.backends.django.DjangoTemplates",
        "DIRS": [],
        "APP_DIRS": True,
        "OPTIONS": {
            "context_processors": [
                "django.template.context_processors.debug",
                "django.template.context_processors.request",
                "django.contrib.auth.context_processors.auth",
                "django.contrib.messages.context_processors.messages",
            ],
        },
    },
]

WSGI_APPLICATION = "config.wsgi.application"

# Database
# https://docs.djangoproject.com/en/5.1/ref/settings/#databases

DATABASES = {
    "default": {
        "ENGINE": "django.db.backends.postgresql",
        "NAME": os.getenv("POSTGRES_DB"),
        "USER": os.getenv("POSTGRES_USER"),
        "PASSWORD": os.getenv("POSTGRES_PASSWORD"),
        "HOST": os.getenv("POSTGRES_HOST"),
        "PORT": os.getenv("POSTGRES_PORT"),
    }
}

# Password validation
# https://docs.djangoproject.com/en/5.1/ref/settings/#auth-password-validators

AUTH_PASSWORD_VALIDATORS = [
    {
        "NAME": "django.contrib.auth.password_validation.UserAttributeSimilarityValidator",
    },
    {
        "NAME": "django.contrib.auth.password_validation.MinimumLengthValidator",
    },
    {
        "NAME": "django.contrib.auth.password_validation.CommonPasswordValidator",
    },
    {
        "NAME": "django.contrib.auth.password_validation.NumericPasswordValidator",
    },
]

# Internationalization
# https://docs.djangoproject.com/en/5.1/topics/i18n/

LANGUAGE_CODE = "en-us"

TIME_ZONE = "UTC"

USE_I18N = True

USE_TZ = True

# Static files (CSS, JavaScript, Images)
# https://docs.djangoproject.com/en/5.1/howto/static-files/

STATIC_URL = "static/"
STATIC_ROOT = os.path.join(BASE_DIR, "staticfiles")

MEDIA_URL = "/media/"
MEDIA_ROOT = os.path.join(BASE_DIR, "media")

# Default primary key field type
# https://docs.djangoproject.com/en/5.1/ref/settings/#default-auto-field

DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"

# Custom User Model
AUTH_USER_MODEL = "accounts.VIBUser"

REST_FRAMEWORK = {
    "DEFAULT_AUTHENTICATION_CLASSES": (
        "rest_framework.authentication.SessionAuthentication",
        "rest_framework.authentication.BasicAuthentication",
        "rest_framework.authentication.TokenAuthentication",
    ),
    "DEFAULT_THROTTLE_CLASSES": [
        "rest_framework.throttling.AnonRateThrottle",
        "rest_framework.throttling.UserRateThrottle",
    ],
    "DEFAULT_THROTTLE_RATES": {
        "anon": "5/second",
        "user": "50/second",
    },
    "DEFAULT_SCHEMA_CLASS": "drf_spectacular.openapi.AutoSchema",
}

SPECTACULAR_SETTINGS = {
    "TITLE": "VIB API",
    "DESCRIPTION": "Viktor Bezai Personal Web Application API",
    "VERSION": "1.0.0",
    "SERVE_INCLUDE_SCHEMA": False,
    "SWAGGER_UI_SETTINGS": {
        "persistAuthorization": True,
    },
}

# Family bot. family_bot.config.BotConfig reads and checks these; code reads that, not settings.
# Secrets come from the environment, so the site runs without them and only the bot refuses to start.
TELEGRAM_BOT_TOKEN = os.getenv("TELEGRAM_BOT_TOKEN", "")
ANTHROPIC_API_KEY = os.getenv("ANTHROPIC_API_KEY", "")
# Speech to text only: the key of the OpenAI project vib-family-bot (docs/runbooks/deploy.md).
OPENAI_API_KEY = os.getenv("OPENAI_API_KEY", "")
FAMILY_CHAT_ID = os.getenv("FAMILY_CHAT_ID", "")
# Viktor's Telegram user id: only he may delete a kept photo by asking the bot (Viktor, 2026-12-17). Empty: no one.
FAMILY_BOT_OWNER_ID = os.getenv("FAMILY_BOT_OWNER_ID", "")
FAMILY_TIMEZONE = "America/Toronto"
# Local settings turn this on: there the bot may talk only in a private chat, never in a group.
FAMILY_BOT_PRIVATE_CHAT_ONLY = False
# Which model runs each task, and its own monthly budget in USD, so one task can never use up another's.
# "cache" is how long the prompt stays cached, "5m" (the default) or "1h".
# Changing a model is an edit here, not in services (docs/PLAN.md 1.7).
AI_ROUTES = {
    # Haiku at medium matched Opus on the eval set (13/13 twice, 2026-12-12) at about 1/20 of the cost.
    # It spends under $1 a month on Haiku, so most of its old $11 moved to answers (2026-12-17).
    "analyze_burst": {"model": "claude-haiku-5-5", "effort": "medium", "budget_usd": "4"},
    # Answers are most of the bill (about $0.05-0.10 each, ~$15 a month); $3 ran out in 6 days.
    # Questions often come 5-60 minutes apart, so a 1-hour cache saved 15-30% on real traffic (2026-12-18).
    "answer_question": {"model": "claude-opus-5-5", "effort": "low", "budget_usd": "14", "cache": "1h"},
    # Humor is where a stronger model pays off, and joke calls are rare (FAMILY_BOT_JOKES).
    "joke": {"model": "claude-opus-5-5", "effort": "medium", "budget_usd": "3"},
    # The family reads every reminder, so its words come from the stronger model; a few short calls a day.
    "write_reminder": {"model": "claude-opus-5-5", "effort": "low", "budget_usd": "2"},
    # One line after a saved reminder or rule, in the bot's voice; a few a day.
    "confirm": {"model": "claude-opus-5-5", "effort": "low", "budget_usd": "1"},
    # A picture or a PDF is read once, on arrival, into text every other task uses; a few a week.
    "read_file": {"model": "claude-haiku-5-5", "effort": "medium", "budget_usd": "1"},
    # The morning brief, once a day, with web search for its items (weather, news): about $0.08 a brief.
    "write_brief": {"model": "claude-opus-5-5", "effort": "low", "budget_usd": "3"},
    # Voice and round video messages, heard once on arrival: $0.0045 a minute, so $5 is about 1,100 minutes.
    # The OpenAI project's hard limit is $5 too (Viktor, 2026-12-14).
    "transcribe": {"model": "gpt-transcribe", "budget_usd": "5"},
    # What the bot learned in a release, told once after it: a few calls a year.
    "announce": {"model": "claude-opus-5-5", "effort": "low", "budget_usd": "1"},
}
# What `python manage.py run_evals` may spend in a month. Billed as its own task, so tests never use the bot's budgets.
FAMILY_BOT_EVAL_BUDGET_USD = "5"
# Words that address the bot like a tag ("бот, что у нас завтра?"). Single words; case and ё do not matter.
FAMILY_BOT_CALL_NAMES = ["бот", "бабака"]
# How often the bot may joke. The prompt makes most moments get none; these are the hard limits.
FAMILY_BOT_JOKES = {"max_per_day": 3, "min_gap_hours": 2, "min_messages": 3, "min_authors": 2}
# Photos and videos from the family chat, kept for good in a private DigitalOcean Spaces bucket (docs/PLAN.md 1.6).
# The key is limited to this bucket in DigitalOcean, so it can never read EnvolPrep's.
FAMILY_MEDIA_BUCKET = "vib-family-media"
FAMILY_MEDIA_REGION = "tor1"
SPACES_ACCESS_KEY_ID = os.getenv("SPACES_ACCESS_KEY_ID", "")
SPACES_SECRET_ACCESS_KEY = os.getenv("SPACES_SECRET_ACCESS_KEY", "")

# With DEBUG off, Django's default console handler goes quiet and errors only go to mail_admins
# (no ADMINS here), so a 500 would leave no trace. Send warnings and errors to stdout for docker logs.
LOGGING = {
    "version": 1,
    "disable_existing_loggers": False,
    "handlers": {"console": {"class": "logging.StreamHandler"}},
    "root": {"handlers": ["console"], "level": "WARNING"},
    "loggers": {
        "django": {"handlers": ["console"], "level": "WARNING", "propagate": False},
        "family_bot": {"handlers": ["console"], "level": "INFO", "propagate": False},
        # httpx logs each request URL at INFO, and Telegram's URLs carry the bot token.
        "httpx": {"handlers": ["console"], "level": "WARNING", "propagate": False},
    },
}
