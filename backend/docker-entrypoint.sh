#!/bin/sh
set -e

echo "Applying database migrations..."
flask --app run.py db upgrade

if [ "${SEED_ON_START}" = "1" ]; then
  echo "Seeding demonstration data (SEED_ON_START=1)..."
  flask --app run.py seed || echo "Seed skipped or failed; check the logs."
fi

exec gunicorn "run:app" \
  --bind "0.0.0.0:${PORT:-5000}" \
  --workers "${GUNICORN_WORKERS:-3}" \
  --threads "${GUNICORN_THREADS:-2}" \
  --timeout 120 \
  --access-logfile - \
  --error-logfile -
