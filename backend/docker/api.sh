#!/bin/sh
# API: aplica as migrações (tabelas e catálogo de indicadores) e sobe o gunicorn.
set -e

python manage.py migrate --noinput
exec gunicorn config.wsgi --bind 0.0.0.0:8000 --workers 3 --access-logfile -
