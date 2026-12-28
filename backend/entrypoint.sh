#!/bin/sh
# Start: Migrationen, Cache-Tabelle, Inhalte importieren, Benutzer anlegen, Server.
set -e
python manage.py migrate --noinput
python manage.py createcachetable
# Ein kaputtes Inhaltspaket soll die App nicht lahmlegen: Der Import ändert bei einem Fehler nichts
python manage.py import_content || echo "ACHTUNG: Import gescheitert (Grund steht darüber), Start mit den bisherigen Inhalten." >&2
python manage.py ensure_user
python manage.py collectstatic --noinput >/dev/null
exec gunicorn config.wsgi:application --bind 0.0.0.0:8000 --workers 3 --access-logfile -
