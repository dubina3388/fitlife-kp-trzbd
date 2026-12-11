"""Общий CRUD по реестрам + экспорт/импорт CSV."""
import csv
import io
from datetime import date, datetime
from decimal import Decimal

import psycopg
from fastapi import APIRouter, Body, Depends, File, Query, Request, UploadFile
from fastapi.encoders import jsonable_encoder
from fastapi.responses import JSONResponse, StreamingResponse
from psycopg import sql

from ..db import tx
from ..errors import ApiError, db_error_to_api
from ..registry import ENTITIES, LABELS, Entity, to_columns, validate
from ..security import CurrentUser, current_user

router = APIRouter(prefix="/api", tags=["Реестры (CRUD)"])

MAX_EXPORT = 200_000


def get_entity(name: str) -> Entity:
    e = ENTITIES.get(name)
    if not e:
        raise ApiError(404, "NOT_FOUND", f"Реестр «{name}» не найден")
    return e


def check(user: CurrentUser, e: Entity, action: str):
    if not user.can(e.name, action):
        raise ApiError(403, "FORBIDDEN", "Недостаточно прав для этой операции")


def row_scope(e: Entity, user: CurrentUser) -> tuple[list, list]:
    """Ограничение строк по роли: тренер видит записи и персональные тренировки только своих занятий;
    клиент — только свои абонементы, оплаты, посещения и записи (расписание доступно всем)."""
    if user.role == "trainer" and e.name in ("bookings", "personal_trainings"):
        return [sql.SQL("trainer_id = %s")], [user.trainer_id or -1]
    if user.role == "client" and e.name in ("memberships", "payments", "visits", "bookings", "personal_trainings"):
        return [sql.SQL("client_id = %s")], [user.client_id or -1]
    return [], []


def write_scope(e: Entity, user: CurrentUser) -> tuple[list, list]:
    """Ограничение изменения: тренер правит только свои занятия и тренировки."""
    scope, sp = row_scope(e, user)
    if user.role == "trainer" and e.name in ("sessions", "personal_trainings"):
        scope.append(sql.SQL("trainer_id = %s"))
        sp.append(user.trainer_id or -1)
    return scope, sp


def _filter_value(key: str, v: str):
    if key.endswith("_id") or key == "intensity" or (key == "status" and v.isdigit()):
        try:
            return int(v)
        except ValueError:
            raise ApiError(422, "BAD_FILTER", f"Фильтр {key}: ожидается число")
    if v in ("true", "false"):
        return v == "true"
    return v


def build_where(e: Entity, user: CurrentUser, q: str | None, filters: dict, date_from, date_to):
    where, params = row_scope(e, user)
    if q:
        q = q.strip()[:100]
        where.append(sql.SQL("(") + sql.SQL(" OR ").join(
            sql.SQL("{}::text ILIKE %s").format(sql.Identifier(c)) for c in e.search) + sql.SQL(")"))
        params += [f"%{q}%"] * len(e.search)
    for k, v in filters.items():
        if k not in e.filters:
            raise ApiError(422, "BAD_FILTER", f"Фильтр «{k}» не поддерживается")
        if v in (None, ""):
            continue
        where.append(sql.SQL("{} = %s").format(sql.Identifier(k)))
        params.append(_filter_value(k, v))
    if e.date_field:
        if date_from:
            where.append(sql.SQL("{} >= %s::date").format(sql.Identifier(e.date_field)))
            params.append(date_from)
        if date_to:
            where.append(sql.SQL("{} < %s::date + 1").format(sql.Identifier(e.date_field)))
            params.append(date_to)
    clause = sql.SQL(" WHERE ") + sql.SQL(" AND ").join(where) if where else sql.SQL("")
    return clause, params


def parse_filters(request: Request) -> dict:
    return {k[2:]: v for k, v in request.query_params.items() if k.startswith("f_")}


def order_clause(e: Entity, sort: str | None, order: str | None):
    """Многостолбцовая сортировка: sort=col1,-col2."""
    keys = [s.strip() for s in (sort or e.default_sort).split(",") if s.strip()]
    parts = []
    for k in keys[:3]:
        desc = k.startswith("-")
        col = k.lstrip("-")
        if col not in e.sortable and col != "id":
            raise ApiError(422, "BAD_SORT", f"Сортировка по «{col}» недоступна")
        direction = "DESC" if desc or (len(keys) == 1 and (order or e.default_order).lower() == "desc") else "ASC"
        parts.append(sql.SQL("{} {} NULLS LAST").format(sql.Identifier(col), sql.SQL(direction)))
    parts.append(sql.SQL("id DESC"))
    return sql.SQL(" ORDER BY ") + sql.SQL(", ").join(parts)


def query_rows(e: Entity, user: CurrentUser, request: Request, q, sort, order, date_from, date_to,
               limit: int, offset: int, with_total=True):
    where, params = build_where(e, user, q, parse_filters(request), date_from, date_to)
    cols = sql.SQL(", ").join(sql.Identifier(c) for c in dict.fromkeys(["id"] + [c for c, _ in e.columns]))
    with tx(user.login, user.ip) as cur:
        total = None
        if with_total:
            cur.execute(sql.SQL("SELECT count(*) AS n FROM {}").format(sql.Identifier(e.view)) + where, params)
            total = cur.fetchone()["n"]
        cur.execute(sql.SQL("SELECT {} FROM {}").format(cols, sql.Identifier(e.view)) + where
                    + order_clause(e, sort, order) + sql.SQL(" LIMIT %s OFFSET %s"), params + [limit, offset])
        rows = cur.fetchall()
    return total, rows


@router.get("/{entity}", summary="Список записей реестра (поиск, фильтры f_*, период, сортировка, страницы)")
def list_entity(entity: str, request: Request, q: str | None = None, sort: str | None = None,
                order: str | None = Query(None, pattern="^(asc|desc)$"),
                date_from: date | None = None, date_to: date | None = None,
                page: int = Query(1, ge=1), size: int = Query(20, ge=1, le=100),
                user: CurrentUser = Depends(current_user)):
    e = get_entity(entity)
    check(user, e, "r")
    total, rows = query_rows(e, user, request, q, sort, order, date_from, date_to, size, (page - 1) * size)
    return JSONResponse(jsonable_encoder({"total": total, "page": page, "size": size, "rows": rows}))


def _csv_value(v, key):
    if v is None:
        return ""
    if isinstance(v, bool):
        return "Да" if v else "Нет"
    if isinstance(v, Decimal):
        return str(v).replace(".", ",")
    if isinstance(v, datetime):
        return v.strftime("%d.%m.%Y %H:%M")
    if isinstance(v, date):
        return v.strftime("%d.%m.%Y")
    if isinstance(v, str) and key in ("status", "method", "hall_type", "gender") and v in LABELS:
        return LABELS[v]
    if isinstance(v, (dict, list)):
        import json
        return json.dumps(v, ensure_ascii=False, default=str)
    return str(v)


def csv_response(filename: str, header: list[str], keys: list[str], rows) -> StreamingResponse:
    def gen():
        buf = io.StringIO()
        w = csv.writer(buf, delimiter=";", lineterminator="\r\n")
        buf.write("﻿")
        w.writerow(header)
        for r in rows:
            w.writerow([_csv_value(r.get(k), k) for k in keys])
            if buf.tell() > 64_000:
                yield buf.getvalue(); buf.seek(0); buf.truncate()
        yield buf.getvalue()
    from urllib.parse import quote
    return StreamingResponse(gen(), media_type="text/csv; charset=utf-8",
                             headers={"Content-Disposition": f"attachment; filename*=UTF-8''{quote(filename)}"})


@router.get("/{entity}/export", summary="Экспорт реестра в CSV (с текущими фильтрами)")
def export_entity(entity: str, request: Request, q: str | None = None, sort: str | None = None,
                  order: str | None = None, date_from: date | None = None, date_to: date | None = None,
                  user: CurrentUser = Depends(current_user)):
    e = get_entity(entity)
    check(user, e, "e")
    _, rows = query_rows(e, user, request, q, sort, order, date_from, date_to, MAX_EXPORT, 0, with_total=False)
    return csv_response(f"{e.label} {date.today():%Y-%m-%d}.csv", [l for _, l in e.columns],
                        [c for c, _ in e.columns], rows)


@router.get("/{entity}/{item_id}", summary="Карточка записи")
def get_item(entity: str, item_id: int, user: CurrentUser = Depends(current_user)):
    e = get_entity(entity)
    check(user, e, "r")
    scope, sp = row_scope(e, user)
    where = sql.SQL(" AND ").join([sql.SQL("id = %s")] + scope)
    with tx(user.login, user.ip) as cur:
        cur.execute(sql.SQL("SELECT * FROM {} WHERE ").format(sql.Identifier(e.view)) + where, [item_id] + sp)
        row = cur.fetchone()
        if not row:
            raise ApiError(404, "NOT_FOUND", "Запись не найдена")
        if e.name == "sessions":
            cur.execute("SELECT description, materials_url FROM group_sessions WHERE id = %s", [item_id])
            row.update(cur.fetchone())
        if e.name in ("clients", "trainers"):
            secret_cols = "fn_decrypt(phone_enc) AS phone" + (
                ", fn_decrypt(passport_enc) AS passport" if e.name == "clients" else "")
            if user.can_op("decrypt_pii"):
                cur.execute(sql.SQL("SELECT " + secret_cols + " FROM {} WHERE id = %s").format(
                    sql.Identifier(e.table)), [item_id])
                row.update(cur.fetchone())
            else:
                row["phone"] = row.get("phone_mask")
                if e.name == "clients":
                    row["passport"] = "**** ******"
        if e.name == "users":
            row["password"] = ""
    return JSONResponse(jsonable_encoder(row))


@router.get("/{entity}/{item_id}/history", summary="Журнал изменений записи (аудит)")
def item_history(entity: str, item_id: int, user: CurrentUser = Depends(current_user)):
    e = get_entity(entity)
    check(user, e, "r")
    if user.role not in ("director", "club_admin"):
        raise ApiError(403, "FORBIDDEN", "Журнал изменений доступен управляющему и администратору клуба")
    with tx(user.login, user.ip) as cur:
        cur.execute("SELECT changed_at, changed_by, client_ip, operation, old_data, new_data FROM audit_log"
                    " WHERE table_name = %s AND row_pk = %s ORDER BY changed_at DESC LIMIT 100",
                    (e.table, str(item_id)))
        rows = cur.fetchall()
    return JSONResponse(jsonable_encoder(rows))


def _session_end(cols: list, clean: dict, cur, item_id=None):
    """Окончание занятия вычисляется по длительности вида занятия."""
    if "starts_at" in clean or "activity_type_id" in clean:
        if item_id:
            cur.execute("SELECT starts_at, activity_type_id FROM group_sessions WHERE id = %s", [item_id])
            cur_row = cur.fetchone() or {}
        else:
            cur_row = {}
        st = clean.get("starts_at", cur_row.get("starts_at"))
        act = clean.get("activity_type_id", cur_row.get("activity_type_id"))
        cols.append(("ends_at", "fn_add_minutes(%s::timestamptz, (SELECT duration_min FROM activity_types"
                                " WHERE id = %s))", [st, act]))


def insert_row(cur, e: Entity, clean: dict) -> int:
    # пустые поля не передаются при создании — действуют значения по умолчанию СУБД
    clean = {k: v for k, v in clean.items() if v is not None}
    if e.name == "users" and not clean.get("password"):
        raise ApiError(422, "VALIDATION", "Проверьте правильность заполнения полей", {"password": "обязательное поле"})
    cols = to_columns(e, clean)
    if e.name == "clients" and not clean.get("card_number"):
        cols.append(("card_number", "fn_next_card_number()", []))
    if e.name == "sessions":
        _session_end(cols, clean, cur)
    q = sql.SQL("INSERT INTO {} ({}) VALUES ({}) RETURNING id").format(
        sql.Identifier(e.table), sql.SQL(", ").join(sql.Identifier(c) for c, _, _ in cols),
        sql.SQL(", ").join(sql.SQL(x) for _, x, _ in cols))
    cur.execute(q, [p for _, _, ps in cols for p in ps])
    return cur.fetchone()["id"]


@router.post("/{entity}", status_code=201, summary="Создать запись")
def create_item(entity: str, data: dict = Body(...), user: CurrentUser = Depends(current_user)):
    e = get_entity(entity)
    check(user, e, "c")
    if not e.creatable:
        raise ApiError(405, "NOT_ALLOWED", "Записи этого реестра создаются бизнес-операциями")
    if user.role == "client":
        raise ApiError(403, "FORBIDDEN", "Создание записей клиенту недоступно — используйте запись на занятия")
    if user.role == "accountant" and e.name != "equipment":
        raise ApiError(403, "FORBIDDEN", "Бухгалтер ведёт только учёт оборудования")
    equipment_ids = None
    if e.name == "sessions" and isinstance(data.get("equipment_ids"), list):
        equipment_ids = [int(x) for x in data["equipment_ids"]]
        data = {k: v for k, v in data.items() if k != "equipment_ids"}
    clean = validate(e, data)
    if user.role == "trainer":
        if e.name not in ("sessions", "personal_trainings"):
            raise ApiError(403, "FORBIDDEN", "Тренер создаёт только занятия и персональные тренировки")
        clean["trainer_id"] = user.trainer_id   # тренер создаёт занятия только для себя
        clean.pop("status", None)               # новое занятие всегда PLANNED
    with tx(user.login, user.ip) as cur:
        new_id = insert_row(cur, e, clean)
        if equipment_ids:
            cur.execute("SELECT count(*) AS n FROM equipment WHERE id = ANY(%s) AND hall_id = %s",
                        (equipment_ids, clean["hall_id"]))
            if cur.fetchone()["n"] != len(set(equipment_ids)):
                raise ApiError(422, "FL082", "Оборудование должно быть закреплено за залом занятия")
            for eid in equipment_ids:
                cur.execute("INSERT INTO session_equipment VALUES (%s, %s)", (new_id, eid))
        if e.name in ("equipment", "sessions"):
            cur.execute(sql.SQL("UPDATE {} SET created_by = %s WHERE id = %s").format(sql.Identifier(e.table)),
                        (user.id, new_id))
    return {"id": new_id}


@router.put("/{entity}/{item_id}", summary="Изменить запись")
def update_item(entity: str, item_id: int, data: dict = Body(...), user: CurrentUser = Depends(current_user)):
    e = get_entity(entity)
    check(user, e, "u")
    clean = validate(e, data, partial=True)
    if e.name == "users" and not clean.get("password"):
        clean.pop("password", None)
    if user.role == "client":
        raise ApiError(403, "FORBIDDEN", "Изменение записей клиенту недоступно — используйте бизнес-операции")
    if user.role == "accountant" and e.name != "equipment":
        raise ApiError(403, "FORBIDDEN", "Бухгалтер ведёт только учёт оборудования")
    if user.role == "trainer":
        if e.name not in ("sessions", "personal_trainings"):
            raise ApiError(403, "FORBIDDEN", "Тренер изменяет только свои занятия и тренировки")
        if e.name == "personal_trainings":
            clean = {k: v for k, v in clean.items() if k == "status"}
        if e.name == "sessions":
            if clean.get("trainer_id", user.trainer_id) != user.trainer_id:
                raise ApiError(403, "FORBIDDEN", "Нельзя передать занятие другому тренеру")
            if clean.get("status") not in (None, "DONE", "CANCELLED"):
                raise ApiError(422, "VALIDATION", "Тренер может завершить или отменить своё занятие")
    if not clean:
        raise ApiError(422, "VALIDATION", "Нет данных для изменения")
    if e.name == "users" and item_id == user.id and (clean.get("is_active") is False or
                                                     clean.get("role_code", user.role) != user.role):
        raise ApiError(422, "SELF_LOCK", "Нельзя отключить или понизить собственную учётную запись")
    scope, sp = write_scope(e, user)
    with tx(user.login, user.ip) as cur:
        cols = to_columns(e, clean)
        if e.name == "sessions":
            _session_end(cols, clean, cur, item_id)
        q = sql.SQL("UPDATE {} SET {} WHERE ").format(
            sql.Identifier(e.table),
            sql.SQL(", ").join(sql.SQL("{} = " + x).format(sql.Identifier(c)) for c, x, _ in cols))
        q += sql.SQL(" AND ").join([sql.SQL("id = %s")] + scope)
        cur.execute(q, [p for _, _, ps in cols for p in ps] + [item_id] + sp)
        if cur.rowcount == 0:
            raise ApiError(404, "NOT_FOUND", "Запись не найдена")
    return {"id": item_id, "updated": True}


@router.delete("/{entity}/{item_id}", summary="Удалить запись")
def delete_item(entity: str, item_id: int, user: CurrentUser = Depends(current_user)):
    e = get_entity(entity)
    check(user, e, "d")
    if user.role == "client":
        raise ApiError(403, "FORBIDDEN", "Удаление записей клиенту недоступно")
    if user.role == "accountant" and e.name != "equipment":
        raise ApiError(403, "FORBIDDEN", "Бухгалтер ведёт только учёт оборудования")
    if user.role == "trainer" and e.name not in ("sessions", "personal_trainings"):
        raise ApiError(403, "FORBIDDEN", "Тренер удаляет только свои занятия и тренировки")
    if e.name == "users" and item_id == user.id:
        raise ApiError(422, "SELF_DELETE", "Нельзя удалить собственную учётную запись")
    scope, sp = write_scope(e, user)
    with tx(user.login, user.ip) as cur:
        q = sql.SQL("DELETE FROM {} WHERE ").format(sql.Identifier(e.table))
        q += sql.SQL(" AND ").join([sql.SQL("id = %s")] + scope)
        cur.execute(q, [item_id] + sp)
        if cur.rowcount == 0:
            raise ApiError(404, "NOT_FOUND", "Запись не найдена")
    return {"id": item_id, "deleted": True}


@router.post("/{entity}/import", summary="Импорт CSV: предпросмотр (commit=false) или загрузка (commit=true)")
async def import_csv(entity: str, file: UploadFile = File(...), commit: bool = False,
                     user: CurrentUser = Depends(current_user)):
    e = get_entity(entity)
    check(user, e, "i")
    if not e.importable:
        raise ApiError(405, "NOT_ALLOWED", "Импорт для этого реестра не предусмотрен")
    raw = await file.read()
    if len(raw) > 20 * 1024 * 1024:
        raise ApiError(413, "TOO_LARGE", "Файл больше 20 МБ")
    text = None
    for enc in ("utf-8-sig", "cp1251"):
        try:
            text = raw.decode(enc)
            break
        except UnicodeDecodeError:
            pass
    if text is None:
        raise ApiError(422, "BAD_ENCODING", "Не удалось определить кодировку (нужна UTF-8 или Windows-1251)")
    sample = text[:2048]
    delim = ";" if sample.count(";") >= sample.count(",") else ","
    reader = csv.reader(io.StringIO(text), delimiter=delim)
    try:
        header = next(reader)
    except StopIteration:
        raise ApiError(422, "EMPTY", "Файл пуст")
    by_label = {f.label.lower(): f.name for f in e.fields}
    by_name = {f.name: f.name for f in e.fields}
    mapping = []
    for h in header:
        h0 = h.strip()
        mapping.append(by_name.get(h0) or by_label.get(h0.lower()))
    if not any(mapping):
        raise ApiError(422, "BAD_HEADER", "Шапка CSV не содержит известных полей",
                       {"expected": [f.name for f in e.fields]})
    errors, valid_rows, total = [], [], 0
    for line_no, row in enumerate(reader, start=2):
        if not any(c.strip() for c in row):
            continue
        total += 1
        data = {m: (row[i] if i < len(row) else "") for i, m in enumerate(mapping) if m}
        data = {k: v for k, v in data.items() if v != ""}
        try:
            valid_rows.append((line_no, validate(e, data)))
        except ApiError as ex:
            for fld, msg in (ex.details or {}).items():
                errors.append({"row": line_no, "field": fld, "message": msg})
        if len(errors) > 500:
            break
    result = {"total": total, "valid": len(valid_rows), "errors": errors,
              "columns": [m for m in mapping if m],
              "preview": jsonable_encoder([r for _, r in valid_rows[:20]]), "committed": False, "inserted": 0}
    if commit:
        if errors:
            raise ApiError(422, "IMPORT_HAS_ERRORS", "Импорт отменён: в файле есть ошибки", result)
        line = None
        try:
            with tx(user.login, user.ip) as cur:
                for line, clean in valid_rows:
                    insert_row(cur, e, clean)
        except psycopg.Error as ex:
            api = db_error_to_api(ex)
            raise ApiError(api.status, "IMPORT_ROLLED_BACK",
                           f"Импорт полностью отменён (строка {line}): {api.message}",
                           {"row": line, "reason": api.message})
        except ApiError as ex:
            raise ApiError(ex.status, "IMPORT_ROLLED_BACK", f"Импорт полностью отменён (строка {line}): {ex.message}",
                           {"row": line, "reason": ex.details})
        result.update(committed=True, inserted=len(valid_rows))
    return JSONResponse(result)
