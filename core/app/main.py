"""FitLife core-api: REST API и веб-интерфейс фитнес-клуба."""
import asyncio
import logging
import time
from contextlib import asynccontextmanager
from pathlib import Path

import httpx
import psycopg
from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles

from .config import settings
from .db import close_pools, open_pools, tx
from .errors import ApiError, api_error_handler, db_error_handler, error_body
from .routers import account, admin, business, crud, reports

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
log = logging.getLogger("fitlife")
STATIC = Path(__file__).parent / "static"
_log_client: httpx.AsyncClient | None = None
_bg: set = set()


@asynccontextmanager
async def lifespan(_: FastAPI):
    global _log_client
    open_pools()
    _log_client = httpx.AsyncClient(base_url=settings.backup_url, timeout=3)
    yield
    await _log_client.aclose()
    close_pools()


app = FastAPI(
    title="FitLife API",
    version="1.0.0",
    description="REST API информационной системы фитнес-клуба «FitLife». Аутентификация — Bearer JWT "
                "(POST /api/auth/login). Ошибки возвращаются в формате "
                "`{\"error\": {\"code\": \"...\", \"message\": \"...\", \"details\": {...}}}`.",
    docs_url="/api/docs", redoc_url="/api/redoc", openapi_url="/api/openapi.json", lifespan=lifespan,
)
app.add_exception_handler(ApiError, api_error_handler)
app.add_exception_handler(psycopg.Error, db_error_handler)


@app.exception_handler(RequestValidationError)
async def validation_handler(_: Request, exc: RequestValidationError):
    details = {".".join(str(p) for p in e["loc"][1:]) or "body": e["msg"] for e in exc.errors()}
    return JSONResponse(error_body("VALIDATION", "Проверьте правильность заполнения полей", details), 422)


@app.exception_handler(Exception)
async def unhandled(_: Request, exc: Exception):
    log.exception("Необработанная ошибка", exc_info=exc)
    return JSONResponse(error_body("INTERNAL", "Внутренняя ошибка сервера"), 500)


async def _send_log(entry: dict):
    """Отправка события в сервис журналирования; при недоступности — запись напрямую в БД."""
    try:
        r = await _log_client.post("/log", json=entry, headers={"X-Service-Token": settings.service_token})
        r.raise_for_status()
    except Exception:
        try:
            await asyncio.to_thread(_log_to_db, entry)
        except Exception:
            log.warning("Не удалось записать событие журнала: %s", entry)


def _log_to_db(e: dict):
    with tx("core-api") as cur:
        cur.execute("INSERT INTO action_log(user_login, role_code, method, path, status, duration_ms, client_ip,"
                    " level, message) VALUES (%(user_login)s, %(role_code)s, %(method)s, %(path)s, %(status)s,"
                    " %(duration_ms)s, %(client_ip)s, %(level)s, %(message)s)", e)


@app.middleware("http")
async def audit_and_headers(request: Request, call_next):
    started = time.perf_counter()
    response = await call_next(request)
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["X-Frame-Options"] = "DENY"
    response.headers["Referrer-Policy"] = "no-referrer"
    response.headers["Content-Security-Policy"] = (
        "default-src 'self'; script-src 'self' https://cdn.jsdelivr.net; "
        "style-src 'self' 'unsafe-inline' https://fonts.googleapis.com https://cdn.jsdelivr.net; "
        "font-src 'self' https://fonts.gstatic.com; img-src 'self' data: blob:; "
        "connect-src 'self'; frame-ancestors 'none'")
    path = request.url.path
    if path.startswith("/api/") and not path.startswith(("/api/docs", "/api/openapi", "/api/redoc", "/api/health")):
        u = getattr(request.state, "user", None)
        login, role = (u.login, u.role) if u else getattr(request.state, "log_user", (None, None))
        st = response.status_code
        mutating = request.method in ("POST", "PUT", "DELETE")
        level = "ERROR" if st >= 500 else "WARN" if st in (401, 403, 423) else \
            "AUDIT" if mutating and st < 400 else "WARN" if st >= 400 else "INFO"
        entry = {"user_login": login, "role_code": role, "method": request.method, "path": path[:255],
                 "status": st, "duration_ms": int((time.perf_counter() - started) * 1000),
                 "client_ip": request.client.host if request.client else None, "level": level,
                 "message": getattr(request.state, "log_message", None)}
        t = asyncio.create_task(_send_log(entry))
        _bg.add(t)
        t.add_done_callback(_bg.discard)
    return response


@app.get("/api/health", tags=["Служебные"], summary="Проверка работоспособности")
def health():
    with tx("health") as cur:
        cur.execute("SELECT now() AS db_time, current_user AS db_user")
        r = cur.fetchone()
    return {"status": "ok", "db_time": r["db_time"], "db_user": r["db_user"]}


# порядок важен: конкретные маршруты раньше общего /api/{entity}
app.include_router(account.router)
app.include_router(business.router)
app.include_router(reports.router)
app.include_router(admin.router)
app.include_router(crud.router)

app.mount("/static", StaticFiles(directory=STATIC), name="static")


@app.get("/", include_in_schema=False)
@app.get("/app/{rest:path}", include_in_schema=False)
def index(rest: str = ""):
    return FileResponse(STATIC / "index.html", headers={"Cache-Control": "no-cache"})


@app.get("/favicon.ico", include_in_schema=False)
def favicon():
    return FileResponse(STATIC / "img" / "favicon.svg", media_type="image/svg+xml")
