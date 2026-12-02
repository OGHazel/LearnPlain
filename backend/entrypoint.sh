#!/bin/sh
# Start: Migrationen, Cache-Tabelle, Inhalte importieren, Benutzer anlegen, Server.
set -e
python manage.py migrate --noinput
python manage.py createcachetable
python manage.py import_content
python manage.py ensure_user
python manage.py collectstatic --noinput >/dev/null
exec gunicorn config.wsgi:application --bind 0.0.0.0:8000 --workers 3 --access-logfile -
