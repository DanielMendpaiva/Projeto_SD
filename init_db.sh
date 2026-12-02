#!/usr/bin/env bash

docker compose up -d --scale pgadmin=0 --scale web=0 --scale rotaalt_db=1

PG_APP_PASS="$(cat "${SECRETS_DIR:-./infra/secrets/dev}/pgapp_pass")"

docker exec -i postgres psql -U postgres -c "DROP DATABASE IF EXISTS rotaalt;"
docker exec -i postgres psql -U postgres -c "DROP USER IF EXISTS rotaalt;"
docker exec -i postgres psql -U postgres -c "CREATE USER rotaalt WITH PASSWORD '${PG_APP_PASS}';"
docker exec -i postgres psql -U postgres -c "CREATE DATABASE rotaalt OWNER rotaalt;"
docker exec -i postgres psql -U postgres -c "GRANT ALL PRIVILEGES ON DATABASE rotaalt TO rotaalt;"
