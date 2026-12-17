"""Local development and CI."""

import os
from pathlib import Path

from dotenv import load_dotenv

# The repo root's .env, loaded before base.py reads the environment. Values already set (by
# Compose or CI) win.
load_dotenv(Path(__file__).resolve().parents[3] / ".env")

from config.settings.base import *  # noqa: E402

# Debug pages list every URL pattern and, on errors, settings and stack traces: local only.
DEBUG = True

ALLOWED_HOSTS = ["localhost", "127.0.0.1", "vib-backend", "vib-backend:8000"]
# The dev stack's host ports (docker/docker-compose.yml).
CORS_ALLOWED_ORIGINS = [
    "http://localhost:3200",
    "http://localhost:8200",
]
CSRF_TRUSTED_ORIGINS = CORS_ALLOWED_ORIGINS

CSRF_COOKIE_SECURE = False

# The family bot runs on the server only. A local run uses a separate dev bot in a private chat with one person,
# so it never competes with the server's poller (Telegram allows one per token) or writes to the family group.
TELEGRAM_BOT_TOKEN = os.getenv("DEV_TELEGRAM_BOT_TOKEN", "")
FAMILY_CHAT_ID = os.getenv("DEV_FAMILY_CHAT_ID", "")
FAMILY_BOT_PRIVATE_CHAT_ONLY = True
# The dev chat is the private chat with Viktor, so its id is his user id.
FAMILY_BOT_OWNER_ID = FAMILY_CHAT_ID
# Its own bucket and a key limited to it, so a local test never touches the family's photos.
FAMILY_MEDIA_BUCKET = "vib-family-media-dev"
SPACES_ACCESS_KEY_ID = os.getenv("DEV_SPACES_ACCESS_KEY_ID", "")
SPACES_SECRET_ACCESS_KEY = os.getenv("DEV_SPACES_SECRET_ACCESS_KEY", "")
