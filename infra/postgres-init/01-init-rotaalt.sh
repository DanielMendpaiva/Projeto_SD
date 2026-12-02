#!/usr/bin/env bash
set -e

APP_USER="${PG_APP_USER:-rotaalt}"
APP_DB="${POSTGRES_DB:-rotaalt}"

if [ -n "${PG_APP_PASSWORD_FILE:-}" ] && [ -f "$PG_APP_PASSWORD_FILE" ]; then
    APP_PASS="$(cat "$PG_APP_PASSWORD_FILE" | tr -d '\r\n')"
else
    APP_PASS="rotaalt_dev_pass"
fi

psql -v ON_ERROR_STOP=1 --username "$POSTGRES_USER" --dbname "$POSTGRES_DB" <<-EOSQL
    DO \$\$
    BEGIN
        IF NOT EXISTS (SELECT FROM pg_catalog.pg_roles WHERE rolname = '${APP_USER}') THEN
            CREATE USER ${APP_USER} WITH PASSWORD '${APP_PASS}';
        ELSE
            ALTER USER ${APP_USER} WITH PASSWORD '${APP_PASS}';
        END IF;
    END
    \$\$;
    GRANT ALL PRIVILEGES ON DATABASE ${APP_DB} TO ${APP_USER};
    ALTER DATABASE ${APP_DB} OWNER TO ${APP_USER};
EOSQL
