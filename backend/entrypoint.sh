#!/bin/sh
set -e

echo "Waiting for PostgreSQL..."
timeout=30
count=0

# -q: the host name is a secret, and the deploy log is public.
while ! pg_isready -q -h "$POSTGRES_HOST" -p "$POSTGRES_PORT" -U "$POSTGRES_USER"; do
  count=$((count+1))
  if [ $count -ge $timeout ]; then
    echo "ERROR: PostgreSQL is not ready after $timeout seconds. Exiting."
    exit 1
  fi
  echo "Database not ready. Retrying..."
  sleep 1
done

echo "PostgreSQL is ready."

# Dev only: the source is mounted, so deps, migrations and static files are refreshed on start.
# Production images get static files at build time, and the deploy runs migrations once.
# Unset means local, as in manage.py.
if [ "${DJANGO_SETTINGS_MODULE:-config.settings.local}" = "config.settings.local" ]; then
    pip install -r requirements-dev.txt
    if [ "$SERVICE_TYPE" = "backend" ]; then
        python manage.py migrate --noinput
        python manage.py collectstatic --noinput
    fi
fi

# exec, so the app replaces this shell and receives Docker's stop signal itself.
exec "$@"
