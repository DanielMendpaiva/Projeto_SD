#!/usr/bin/env bash
set -e

if [ -n "${PG_HOST:-}" ] || [ -n "${PG_APP_USER:-}" ] || [ -n "${DATABASE_URL:-}" ]; then
    echo "Aguardando conexão com o PostgreSQL..."
    until python -c "import os, django; os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'rotaalt.settings'); django.setup(); from django.db import connections; connections['default'].ensure_connection()" >/dev/null 2>&1; do
        sleep 2
    done
    echo "PostgreSQL conectado."
fi

python manage.py collectstatic --noinput
python manage.py migrate --noinput

if python -c "import os, django, sys; os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'rotaalt.settings'); django.setup(); from django.contrib.auth.models import User; from transporte.models import Rota; sys.exit(0 if (User.objects.filter(username='admin').exists() and Rota.objects.exists()) else 1)"; then
    echo "Banco de dados já possui carga inicial."
else
    echo "Executando populate.py para carga inicial..."
    python populate.py
fi

case "${IS_PRODUCTION:-False}" in
    1|true|TRUE|t|T|yes|YES|y|Y)
        exec gunicorn --config gunicorn-cfg.py rotaalt.wsgi:application
        ;;
    *)
        exec python manage.py runserver 0.0.0.0:8000
        ;;
esac
