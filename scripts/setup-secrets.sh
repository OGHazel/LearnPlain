#!/bin/sh
# Legt die Geheimnisse für docker compose an: secrets/postgres_password,
# secrets/django_secret_key, secrets/email_host_password.
#
#   sh scripts/setup-secrets.sh
#
# - Erzeugt zufällige Werte (DB-Passwort, Secret Key). Vorhandene Dateien bleiben unverändert.
# - Fragt das SMTP-Passwort verdeckt ab (Enter = kein SMTP).
# - Legt .env aus .env.example an, falls sie fehlt.
# - Alte Installation: Stehen in der .env noch POSTGRES_PASSWORD, DJANGO_SECRET_KEY,
#   EMAIL_HOST_PASSWORD oder APP_PASSWORD, werden die ersten drei in secrets/ übernommen
#   (die bestehende Datenbank kennt nur das alte Passwort) und alle vier aus der .env gelöscht.
set -eu
cd "${PROJECT_DIR:-$(dirname "$0")/..}"   # PROJECT_DIR: wenn das Skript von woanders läuft (Windows/Docker)

umask 077
mkdir -p secrets
chmod 700 secrets

random() {
  # 64 Byte Zufall, URL-sicher, ohne Zeilenumbruch
  if command -v openssl >/dev/null 2>&1; then
    openssl rand -base64 64 | tr -d '\n=+/' | cut -c1-"$1"
  else
    python3 -c "import secrets; print(secrets.token_urlsafe(64)[:$1], end='')"
  fi
}

from_env() {  # Wert einer Variablen aus der alten .env, Platzhalter zählen nicht
  [ -f .env ] || return 0
  v=$(sed -n "s/^$1=//p" .env | tail -n1 | tr -d '\r')
  # umschließende Anführungszeichen wie in "wert" oder 'wert' entfernen
  case "$v" in \"*\") v=${v#\"}; v=${v%\"} ;; \'*\') v=${v#\'}; v=${v%\'} ;; esac
  case "$v" in ""|bitte-*) ;; *) printf %s "$v" ;; esac
}

write() {  # write <datei> <wert>
  printf %s "$2" > "secrets/$1"
  # Der Postgres-Container liest die Datei als Benutzer postgres, daher lesbar.
  # Geschützt ist sie durch den Ordner secrets/ (nur der Besitzer kommt hinein).
  chmod 644 "secrets/$1"
  echo "  secrets/$1 angelegt"
}

echo "Geheimnisse in secrets/:"
[ -s secrets/postgres_password ] && echo "  secrets/postgres_password existiert" \
  || write postgres_password "$(v=$(from_env POSTGRES_PASSWORD); [ -n "$v" ] && echo "$v" || random 40)"
[ -s secrets/django_secret_key ] && echo "  secrets/django_secret_key existiert" \
  || write django_secret_key "$(v=$(from_env DJANGO_SECRET_KEY); [ -n "$v" ] && [ ${#v} -ge 40 ] && echo "$v" || random 64)"
if [ -e secrets/email_host_password ]; then
  echo "  secrets/email_host_password existiert"
else
  v=$(from_env EMAIL_HOST_PASSWORD)
  if [ -z "$v" ] && [ -t 0 ]; then
    printf "  SMTP-Passwort (Enter = kein SMTP): "
    trap 'stty echo' EXIT INT TERM   # Echo auch bei Strg+C wieder einschalten
    stty -echo; read -r v || v=""; stty echo; echo
    trap - EXIT INT TERM
  fi
  write email_host_password "$v"
fi

if [ ! -f .env ]; then
  cp .env.example .env
  echo ".env aus .env.example angelegt (bitte prüfen: APP_BASE_URL, Domain, SMTP)"
elif grep -qE '^(POSTGRES_PASSWORD|DJANGO_SECRET_KEY|EMAIL_HOST_PASSWORD|APP_PASSWORD)=' .env; then
  sed -i.tmp -E '/^(POSTGRES_PASSWORD|DJANGO_SECRET_KEY|EMAIL_HOST_PASSWORD|APP_PASSWORD)=/d' .env
  rm -f .env.tmp
  echo "Passwörter aus der .env entfernt (stehen jetzt nur noch in secrets/)"
fi

echo "Fertig. Start: docker compose up -d --build"
echo "Admin-Link:    docker compose logs backend | grep -A2 Einladungslink"
