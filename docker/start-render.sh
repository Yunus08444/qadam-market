#!/bin/sh
# Start command for the Render deployment (see render.yaml)
set -e

python manage.py migrate --noinput

# The public demo refills sample data and photos on every start
if [ "$QADAM_DEMO" = "true" ]; then
    python manage.py load_demo_data --force
fi

exec gunicorn qadam.wsgi:application \
    --bind "0.0.0.0:${PORT:-8000}" \
    --workers 2 \
    --timeout 60 \
    --access-logfile -
