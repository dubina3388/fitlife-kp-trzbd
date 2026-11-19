"""FitLife backup-service: резервное копирование, восстановление и журналирование действий пользователей.

Работает параллельно с core-api: собственный процесс, фоновый поток-планировщик автоматических копий,
приём событий журнала по HTTP (X-Service-Token).
"""
import logging
import os
import re
import secrets
import subprocess
import threading
import time
from datetime import datetime
from logging.handlers import RotatingFileHandler
from pathlib import Path
from typing import Literal

import psycopg
from fastapi import Depends, FastAPI, Header, HTTPException, Query
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, Field

DB_HOST = os.getenv("DB_HOST", "db")
DB_NAME = os.getenv("DB_NAME", "fitlife")
ADMIN_USER = os.getenv("DB_ADMIN_USER", "postgres")
ADMIN_PWD = os.getenv("DB_ADMIN_PASSWORD", "")
BACKUP_USER = os.getenv("DB_BACKUP_USER", "fitlife_backup")
BACKUP_PWD = os.getenv("DB_BACKUP_PASSWORD", "")
TOKEN = os.getenv("SERVICE_TOKEN", "")
INTERVAL_H = float(os.getenv("BACKUP_INTERVAL_HOURS", "24"))
KEEP = int(os.getenv("BACKUP_KEEP", "14"))
BACKUP_DIR = Path(os.getenv("BACKUP_DIR", "/backups"))
LOG_DIR = Path(os.getenv("LOG_DIR", "/logs"))
NAME_RE = re.compile(r"^fitlife_(FULL|SCHEMA|AUTO|PRERESTORE)_\d{8}_\d{6}\.dump$")

BACKUP_DIR.mkdir(parents=True, exist_ok=True)
LOG_DIR.mkdir(parents=True, exist_ok=True)

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
log = logging.getLogger("backup-service")
actions = logging.getLogger("actions")
actions.propagate = False
_h = RotatingFileHandler(LOG_DIR / "actions.log", maxBytes=5 * 1024 * 1024, backupCount=10, encoding="utf-8")
_h.setFormatter(logging.Formatter("%(asctime)s %(message)s"))
actions.addHandler(_h)
actions.setLevel(logging.INFO)

_lock = threading.Lock()   # одновременно выполняется только одна операция копирования/восстановления
state = {"last_auto": None, "last_error": None, "started": datetime.now().isoformat(timespec="seconds")}

app = FastAPI(title="FitLife backup-service", version="1.0.0")


def auth(x_service_token: str = Header("")):
    if not TOKEN or not secrets.compare_digest(x_service_token, TOKEN):
        raise HTTPException(401, "Неверный служебный токен")


def _env(user: str, pwd: str) -> dict:
    return {**os.environ, "PGPASSWORD": pwd, "PGHOST": DB_HOST, "PGUSER": user, "PGDATABASE": DB_NAME}


def _conn(admin=False):
    u, p = (ADMIN_USER, ADMIN_PWD) if admin else (BACKUP_USER, BACKUP_PWD)
    return psycopg.connect(host=DB_HOST, dbname=DB_NAME, user=u, password=p, autocommit=True)


def _register(name: str, kind: str, size: int, who: str, status="OK", comment=None):
    try:
        with _conn() as c:
            c.execute("INSERT INTO backups(file_name, kind, size_bytes, status, created_by, comment)"
                      " VALUES (%s, %s, %s, %s, %s, %s) ON CONFLICT (file_name) DO UPDATE"
                      " SET status = EXCLUDED.status, comment = EXCLUDED.comment",
                      (name, "AUTO" if kind in ("AUTO", "PRERESTORE") else kind, size, status, who, comment))
    except psycopg.Error as e:
        log.warning("Не удалось зарегистрировать копию %s: %s", name, e)


def make_backup(kind: str, who: str, comment: str | None = None) -> dict:
    name = f"fitlife_{kind}_{datetime.now():%Y%m%d_%H%M%S}.dump"
    path = BACKUP_DIR / name
    cmd = ["pg_dump", "-Fc", "--no-owner", "-f", str(path)]
    if kind == "SCHEMA":
        cmd.insert(2, "--schema-only")
    t0 = time.time()
    with _lock:
        r = subprocess.run(cmd, env=_env(BACKUP_USER, BACKUP_PWD), capture_output=True, text=True)
    if r.returncode != 0:
        path.unlink(missing_ok=True)
        state["last_error"] = r.stderr[-500:]
        log.error("pg_dump: %s", r.stderr)
        raise HTTPException(500, "Ошибка создания копии: " + r.stderr[-300:])
    size = path.stat().st_size
    _register(name, kind, size, who, comment=comment)
    actions.info("BACKUP %s by=%s size=%s time=%.1fs", name, who, size, time.time() - t0)
    rotate()
    return {"file_name": name, "kind": kind, "size_bytes": size, "seconds": round(time.time() - t0, 2)}


def rotate():
    """Хранится не более KEEP автоматических копий (ручные копии не удаляются автоматически)."""
    autos = sorted(BACKUP_DIR.glob("fitlife_AUTO_*.dump"))
    for old in autos[:-KEEP] if len(autos) > KEEP else []:
        old.unlink(missing_ok=True)
        actions.info("ROTATE removed %s", old.name)


def scheduler():
    """Фоновый поток: автоматическая полная копия каждые INTERVAL_H часов."""
    time.sleep(30)
    while True:
        try:
            last = sorted(BACKUP_DIR.glob("fitlife_AUTO_*.dump"))
            age_h = (time.time() - last[-1].stat().st_mtime) / 3600 if last else 1e9
            if age_h >= INTERVAL_H:
                info = make_backup("AUTO", "scheduler", "Автоматическая копия по расписанию")
                state["last_auto"] = info["file_name"]
        except Exception as e:  # планировщик не должен падать
            state["last_error"] = str(e)
            log.exception("Ошибка автоматического копирования")
        time.sleep(60)


threading.Thread(target=scheduler, daemon=True, name="backup-scheduler").start()


class LogIn(BaseModel):
    user_login: str | None = Field(None, max_length=50)
    role_code: str | None = Field(None, max_length=20)
    method: str = Field(..., max_length=8)
    path: str = Field(..., max_length=255)
    status: int
    duration_ms: int | None = None
    client_ip: str | None = Field(None, max_length=45)
    level: Literal["INFO", "WARN", "ERROR", "AUDIT"] = "INFO"
    message: str | None = Field(None, max_length=500)


@app.post("/log", dependencies=[Depends(auth)], status_code=201)
def write_log(e: LogIn):
    actions.info("%s %s %s %s %s %sms user=%s role=%s ip=%s %s", e.level, e.method, e.path, e.status, "",
                 e.duration_ms, e.user_login, e.role_code, e.client_ip, e.message or "")
    with _conn() as c:
        c.execute("INSERT INTO action_log(user_login, role_code, method, path, status, duration_ms, client_ip,"
                  " level, message) VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s)",
                  (e.user_login, e.role_code, e.method, e.path, e.status, e.duration_ms, e.client_ip, e.level,
                   e.message))
    return {"ok": True}


@app.get("/health")
def health():
    files = sorted(BACKUP_DIR.glob("*.dump"))
    return {"status": "ok", "backups": len(files), "interval_hours": INTERVAL_H, "keep": KEEP, **state,
            "last_file": files[-1].name if files else None}


@app.get("/backups", dependencies=[Depends(auth)])
def list_backups():
    reg = {}
    try:
        with _conn() as c:
            for r in c.execute("SELECT file_name, kind, status, created_by, created_at, comment FROM backups"):
                reg[r[0]] = {"kind": r[1], "status": r[2], "created_by": r[3], "comment": r[5]}
    except psycopg.Error:
        pass
    out = []
    for p in sorted(BACKUP_DIR.glob("fitlife_*.dump"), reverse=True):
        st = p.stat()
        info = reg.get(p.name, {})
        out.append({"file_name": p.name, "size_bytes": st.st_size,
                    "created_at": datetime.fromtimestamp(st.st_mtime).isoformat(timespec="seconds"),
                    "kind": info.get("kind", p.name.split("_")[1]), "status": info.get("status", "OK"),
                    "created_by": info.get("created_by", "?"), "comment": info.get("comment")})
    return out


class BackupIn(BaseModel):
    kind: Literal["FULL", "SCHEMA"] = "FULL"
    comment: str | None = Field(None, max_length=200)


@app.post("/backups", dependencies=[Depends(auth)], status_code=201)
def create(body: BackupIn, x_user: str = Header("api")):
    return make_backup(body.kind, x_user, body.comment)


@app.post("/backups/{name}/restore", dependencies=[Depends(auth)])
def restore(name: str, x_user: str = Header("api")):
    if not NAME_RE.match(name) or not (BACKUP_DIR / name).exists():
        raise HTTPException(404, "Резервная копия не найдена")
    if "_SCHEMA_" in name:
        raise HTTPException(422, "Копия содержит только структуру — восстановление данных из неё невозможно")
    safety = make_backup("PRERESTORE", x_user, f"Страховочная копия перед восстановлением из {name}")
    t0 = time.time()
    with _lock:
        with _conn(admin=True) as c:   # закрыть чужие сеансы, чтобы DROP не ждал блокировок
            c.execute("SELECT pg_terminate_backend(pid) FROM pg_stat_activity WHERE datname = %s"
                      " AND pid <> pg_backend_pid() AND state = 'idle in transaction'", [DB_NAME])
        r = subprocess.run(["pg_restore", "--clean", "--if-exists", "--single-transaction", "--no-owner",
                            "--role", ADMIN_USER, "-d", DB_NAME, str(BACKUP_DIR / name)],
                           env=_env(ADMIN_USER, ADMIN_PWD), capture_output=True, text=True)
    if r.returncode != 0:
        actions.info("RESTORE FAILED %s by=%s: %s", name, x_user, r.stderr[-300:])
        raise HTTPException(500, "Восстановление отменено (откат транзакции): " + r.stderr[-300:])
    # после восстановления реестр копий снова содержит все файлы каталога
    for p in BACKUP_DIR.glob("fitlife_*.dump"):
        _register(p.name, p.name.split("_")[1], p.stat().st_size, "restore-sync")
    _register(name, name.split("_")[1], (BACKUP_DIR / name).stat().st_size, x_user, "RESTORED",
              f"Восстановлено {datetime.now():%d.%m.%Y %H:%M}")
    actions.info("RESTORE %s by=%s time=%.1fs", name, x_user, time.time() - t0)
    return {"restored": name, "safety_copy": safety["file_name"], "seconds": round(time.time() - t0, 2)}


@app.get("/export-sql", dependencies=[Depends(auth)])
def export_sql(mode: Literal["full", "schema"] = Query("full"), x_user: str = Header("api")):
    cmd = ["pg_dump", "--no-owner", "--inserts" if mode == "full" else "--schema-only"]
    proc = subprocess.Popen(cmd, env=_env(BACKUP_USER, BACKUP_PWD), stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    actions.info("EXPORT-SQL mode=%s by=%s", mode, x_user)

    def gen():
        try:
            while chunk := proc.stdout.read(65536):
                yield chunk
        finally:
            proc.wait()
    fname = f"fitlife_{mode}_{datetime.now():%Y%m%d_%H%M}.sql"
    return StreamingResponse(gen(), media_type="application/sql",
                             headers={"Content-Disposition": f"attachment; filename={fname}"})
