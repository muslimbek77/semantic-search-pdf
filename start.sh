#!/usr/bin/env sh
set -eu
cd "$(dirname "$0")"
if [ -f .env ]; then
  set -a
  . ./.env
  set +a
fi
python3 manage.py migrate --noinput
exec python3 manage.py runserver "${HOST:-127.0.0.1}:${PORT:-8000}"
