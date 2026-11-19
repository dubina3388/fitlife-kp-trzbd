# Установка FitLife (Windows). Требуется Docker Desktop.
$ErrorActionPreference = "Stop"
Set-Location $PSScriptRoot
if (-not (Get-Command docker -ErrorAction SilentlyContinue)) {
  Write-Host "Docker не найден. Установите Docker Desktop: https://www.docker.com/products/docker-desktop/" -ForegroundColor Red
  exit 1
}
if (-not (Test-Path ".env")) {
  function New-Secret { -join ((48..57) + (65..90) + (97..122) | Get-Random -Count 32 | ForEach-Object { [char]$_ }) }
  $vars = "POSTGRES_PASSWORD","APP_DB_PASSWORD","READONLY_DB_PASSWORD","BACKUP_DB_PASSWORD","FITLIFE_ENC_KEY","JWT_SECRET","SERVICE_TOKEN"
  $lines = $vars | ForEach-Object { "$_=$(New-Secret)" }
  $lines += "SEED_DEMO=1"
  $lines | Out-File -Encoding ascii ".env"
  Write-Host "Создан файл .env со случайными секретами (сохраните его — в нём ключ шифрования данных)."
}
docker compose up -d --build
Write-Host "Ожидание запуска..."
for ($i = 0; $i -lt 60; $i++) {
  try { Invoke-WebRequest -UseBasicParsing http://localhost:8080/api/health | Out-Null; break } catch { Start-Sleep 5 }
}
Write-Host "FitLife запущен: http://localhost:8080  (демо: admin / Admin123!)" -ForegroundColor Green
Start-Process "http://localhost:8080"
