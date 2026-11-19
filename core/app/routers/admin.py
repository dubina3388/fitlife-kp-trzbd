"""Администрирование: резервные копии, восстановление, SQL-экспорт (через микросервис backup-service)."""
from typing import Literal

import httpx
from fastapi import APIRouter, Depends
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, Field

from ..config import settings
from ..errors import ApiError
from ..security import CurrentUser, require

router = APIRouter(prefix="/api/admin", tags=["Администрирование"])


class BackupIn(BaseModel):
    kind: Literal["FULL", "SCHEMA"] = "FULL"
    comment: str | None = Field(None, max_length=200)


class RestoreIn(BaseModel):
    confirm: Literal["RESTORE"] = Field(..., description="Для подтверждения передайте строку RESTORE")


def _headers(user: CurrentUser):
    return {"X-Service-Token": settings.service_token, "X-User": user.login}


async def _call(method: str, path: str, user: CurrentUser, **kw):
    try:
        async with httpx.AsyncClient(base_url=settings.backup_url, timeout=300) as c:
            r = await c.request(method, path, headers=_headers(user), **kw)
    except httpx.HTTPError:
        raise ApiError(503, "BACKUP_SERVICE_DOWN", "Сервис резервного копирования недоступен")
    if r.status_code >= 400:
        try:
            detail = r.json().get("detail") or r.text
        except ValueError:
            detail = r.text
        raise ApiError(r.status_code, "BACKUP_SERVICE_ERROR", str(detail))
    return r.json()


@router.get("/backups", summary="Список резервных копий")
async def backups(user: CurrentUser = Depends(require("backups", "r"))):
    return await _call("GET", "/backups", user)


@router.post("/backups", status_code=201, summary="Создать резервную копию (pg_dump)")
async def create_backup(body: BackupIn, user: CurrentUser = Depends(require("backups", "c"))):
    return await _call("POST", "/backups", user, json=body.model_dump())


@router.post("/backups/{name}/restore", summary="Восстановить БД из резервной копии")
async def restore(name: str, body: RestoreIn, user: CurrentUser = Depends(require("backups", "c"))):
    return await _call("POST", f"/backups/{name}/restore", user)


@router.get("/backup-service/health", summary="Состояние сервиса резервного копирования")
async def bs_health(user: CurrentUser = Depends(require("backups", "r"))):
    return await _call("GET", "/health", user)


@router.get("/export-sql", summary="Экспорт SQL-скрипта БД (structure или data)")
async def export_sql(mode: Literal["full", "schema"] = "full", user: CurrentUser = Depends(require("backups", "r"))):
    client = httpx.AsyncClient(base_url=settings.backup_url, timeout=600)
    try:
        req = client.build_request("GET", "/export-sql", params={"mode": mode}, headers=_headers(user))
        r = await client.send(req, stream=True)
    except httpx.HTTPError:
        await client.aclose()
        raise ApiError(503, "BACKUP_SERVICE_DOWN", "Сервис резервного копирования недоступен")
    if r.status_code >= 400:
        await r.aread(); await client.aclose()
        raise ApiError(r.status_code, "BACKUP_SERVICE_ERROR", r.text)

    async def gen():
        try:
            async for chunk in r.aiter_bytes():
                yield chunk
        finally:
            await r.aclose(); await client.aclose()
    return StreamingResponse(gen(), media_type="application/sql",
                             headers={"Content-Disposition": r.headers.get("content-disposition",
                                                                           "attachment; filename=fitlife.sql")})
