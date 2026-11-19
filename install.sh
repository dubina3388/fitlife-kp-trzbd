#!/bin/sh
# Установка FitLife (Linux/macOS). Требуется Docker Engine с Compose v2.
set -e
cd "$(dirname "$0")"
command -v docker >/dev/null || { echo "Docker не найден"; exit 1; }
if [ ! -f .env ]; then
  for v in POSTGRES_PASSWORD APP_DB_PASSWORD READONLY_DB_PASSWORD BACKUP_DB_PASSWORD FITLIFE_ENC_KEY JWT_SECRET SERVICE_TOKEN; do
    echo "$v=$(openssl rand -hex 24)" >> .env
  done
  echo "SEED_DEMO=1" >> .env
  echo "Создан .env со случайными секретами"
fi
docker compose up -d --build
for i in $(seq 1 60); do curl -sf http://localhost:8080/api/health >/dev/null && break; sleep 5; done
echo "FitLife запущен: http://localhost:8080 (демо: admin / Admin123!)"
