#!/bin/bash
# Инициализация БД FitLife при первом запуске контейнера PostgreSQL.
set -euo pipefail

PSQL=(psql -v ON_ERROR_STOP=1 --username "$POSTGRES_USER" --dbname "$POSTGRES_DB")

"${PSQL[@]}" -c "ALTER DATABASE \"$POSTGRES_DB\" SET timezone TO 'Europe/Moscow';"

for f in 01_schema.sql 02_functions.sql 03_triggers.sql 04_views.sql 05_security.sql; do
  echo ">> $f"
  "${PSQL[@]}" -f "/sql/$f"
done

"${PSQL[@]}" <<-EOSQL
  ALTER ROLE fitlife_app      PASSWORD '${APP_DB_PASSWORD}';
  ALTER ROLE fitlife_readonly PASSWORD '${READONLY_DB_PASSWORD}';
  ALTER ROLE fitlife_backup   PASSWORD '${BACKUP_DB_PASSWORD}';
EOSQL

if [ "${SEED_DEMO:-1}" = "1" ]; then
  echo ">> 06_seed.sql"
  "${PSQL[@]}" -v enc_key="$FITLIFE_ENC_KEY" -f /sql/06_seed.sql
fi
