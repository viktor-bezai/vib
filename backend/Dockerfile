# The dev compose file sets this to true; production builds get the prod lock only.
# Declared before the first FROM so it can pick the lock stage below.
ARG INSTALL_DEV_DEPS=false

# --- Stage 1: build tools shared by both locks ---
FROM python:3.13-slim AS build-base

ENV PYTHONDONTWRITEBYTECODE=1
ENV PYTHONUNBUFFERED=1

WORKDIR /build

# `apt-get upgrade` pulls security patches available in Debian's apt mirrors
# at build time. This catches CVEs the base image hasn't been retagged for yet.
RUN apt-get update \
 && apt-get upgrade -y --no-install-recommends \
 && apt-get install -y --no-install-recommends \
        build-essential \
        libpq-dev \
 && rm -rf /var/lib/apt/lists/*

RUN pip install --upgrade pip

# One stage per lock, each copying only its own file, so editing the dev lock
# never invalidates the prod wheel layer. BuildKit builds only the stage in use.
FROM build-base AS lock-false
COPY requirements.txt requirements.lock

FROM build-base AS lock-true
COPY requirements-dev.txt requirements.lock

# --- Stage 2: build wheels from the chosen lock ---
FROM lock-${INSTALL_DEV_DEPS} AS builder
RUN pip wheel --no-cache-dir --wheel-dir /wheels -r requirements.lock

# --- Stage 3: slim runtime image ---
FROM python:3.13-slim

ENV PYTHONDONTWRITEBYTECODE=1
ENV PYTHONUNBUFFERED=1

WORKDIR /app

# Runtime deps only:
#  - postgresql-client for pg_isready (entrypoint.sh); it brings libpq5 for psycopg too
#  - curl for the healthcheck
# `apt-get upgrade` pulls security patches available at build time.
RUN apt-get update \
 && apt-get upgrade -y --no-install-recommends \
 && apt-get install -y --no-install-recommends \
        postgresql-client \
        curl \
 && rm -rf /var/lib/apt/lists/*

COPY --from=builder /wheels /wheels
RUN pip install --no-cache-dir /wheels/*.whl && rm -rf /wheels

COPY . /app/

# Static files ship inside the image; the deploy copies them out to the folder nginx serves.
# collectstatic needs no real secret.
RUN DJANGO_SETTINGS_MODULE=config.settings.production \
    SECRET_KEY=collectstatic-only \
    python manage.py collectstatic --noinput

RUN chmod +x /app/entrypoint.sh

# The app runs as an unprivileged user with a fixed uid, so files it writes to a mount have a known
# owner. The code stays root-owned and read-only to it; only media is its own.
# Dev runs as root instead: see docker/docker-compose.yml. frontend/Dockerfile.prod.simple uses the same uid.
ARG APP_UID=10001
RUN groupadd --system --gid ${APP_UID} app \
 && useradd --system --uid ${APP_UID} --gid app --home-dir /home/app --create-home --shell /usr/sbin/nologin app \
 && install -d -o app -g app /app/media
USER ${APP_UID}:${APP_UID}

ENTRYPOINT ["/bin/sh", "/app/entrypoint.sh"]
CMD ["gunicorn", "--bind", "0.0.0.0:8000", "--timeout", "120", "config.wsgi:application"]
