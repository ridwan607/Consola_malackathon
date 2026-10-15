#!/bin/sh
# Solo para la base de datos de DESARROLLO (docker compose --profile dev).
# Crea los roles de la consola con las contraseñas que llegan por variables de entorno.
set -eu
psql -v ON_ERROR_STOP=1 --username "$POSTGRES_USER" --dbname "$POSTGRES_DB" \
     -v lect="$CONSOLA_LECTURA_PASS" -v app="$CONSOLA_APP_PASS" <<'EOSQL'
CREATE ROLE consola_lectura LOGIN PASSWORD :'lect';
CREATE ROLE consola_app LOGIN PASSWORD :'app';
EOSQL
