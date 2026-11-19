import os


class Settings:
    db_host = os.getenv("DB_HOST", "localhost")
    db_port = int(os.getenv("DB_PORT", "5432"))
    db_name = os.getenv("DB_NAME", "fitlife")
    app_user = os.getenv("DB_APP_USER", "fitlife_app")
    app_password = os.getenv("DB_APP_PASSWORD", "")
    ro_user = os.getenv("DB_READONLY_USER", "fitlife_readonly")
    ro_password = os.getenv("DB_READONLY_PASSWORD", "")
    enc_key = os.getenv("FITLIFE_ENC_KEY", "")
    jwt_secret = os.getenv("JWT_SECRET", "")
    jwt_ttl_min = int(os.getenv("JWT_TTL_MIN", "480"))
    service_token = os.getenv("SERVICE_TOKEN", "")
    backup_url = os.getenv("BACKUP_SERVICE_URL", "http://localhost:8001")
    max_failed_logins = 5
    lock_minutes = 5

    def dsn(self, readonly: bool = False) -> str:
        user, pwd = (self.ro_user, self.ro_password) if readonly else (self.app_user, self.app_password)
        return (f"host={self.db_host} port={self.db_port} dbname={self.db_name} "
                f"user={user} password={pwd} application_name=fitlife-core")


settings = Settings()

if not settings.jwt_secret or not settings.enc_key:
    raise RuntimeError("JWT_SECRET и FITLIFE_ENC_KEY должны быть заданы в переменных окружения")
