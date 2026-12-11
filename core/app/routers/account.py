"""Вход в систему, профиль, настройки пользователя, сохранённые фильтры, личный кабинет клиента."""
from typing import Literal

from fastapi import APIRouter, Depends, Request
from fastapi.encoders import jsonable_encoder
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field

from ..config import settings
from ..db import tx
from ..errors import ApiError
from ..registry import ENTITIES, meta_for
from ..security import (OPERATIONS, PERMISSIONS, CurrentUser, client_ip, create_token, current_user,
                        hash_password, validate_password_policy, verify_password)

router = APIRouter(prefix="/api", tags=["Учётная запись"])


class LoginIn(BaseModel):
    login: str = Field(..., min_length=3, max_length=50)
    password: str = Field(..., min_length=1, max_length=128)


class PasswordIn(BaseModel):
    old_password: str
    new_password: str = Field(..., min_length=8, max_length=128)


class SettingsIn(BaseModel):
    theme: Literal["light", "dark"] | None = None
    date_format: Literal["DD.MM.YYYY", "YYYY-MM-DD", "MM/DD/YYYY"] | None = None
    number_format: Literal["ru", "en"] | None = None
    page_size: int | None = Field(None, ge=10, le=100)


class FilterIn(BaseModel):
    section: str = Field(..., max_length=40)
    name: str = Field(..., min_length=1, max_length=60)
    params: dict = Field(default_factory=dict)


@router.post("/auth/login", tags=["Аутентификация"], summary="Вход: выдача JWT-токена")
def login(body: LoginIn, request: Request):
    ip = client_ip(request)
    with tx(body.login, ip) as cur:
        cur.execute("""SELECT u.id, u.login, u.password_hash, u.is_active, u.failed_attempts, u.locked_until,
                              r.code AS role_code, (u.locked_until > now()) AS locked,
                              c.id AS client_id, t.id AS trainer_id
                         FROM users u JOIN roles r ON r.id = u.role_id
                         LEFT JOIN clients c ON c.user_id = u.id
                         LEFT JOIN trainers t ON t.user_id = u.id
                        WHERE u.login = %s FOR UPDATE OF u""", [body.login])
        u = cur.fetchone()
        err = None
        if u and u["locked"]:
            err = ApiError(423, "LOCKED", "Учётная запись временно заблокирована после неудачных попыток входа")
        elif not u or not verify_password(body.password, u["password_hash"]):
            if u:  # счётчик фиксируется вместе с транзакцией, ошибка возвращается после неё
                cur.execute("UPDATE users SET failed_attempts = failed_attempts + 1,"
                            " locked_until = CASE WHEN failed_attempts + 1 >= %s"
                            " THEN now() + make_interval(mins => %s) END WHERE id = %s",
                            (settings.max_failed_logins, settings.lock_minutes, u["id"]))
            request.state.log_message = f"Неудачный вход: {body.login}"
            err = ApiError(401, "BAD_CREDENTIALS", "Неверный логин или пароль")
        elif not u["is_active"]:
            err = ApiError(403, "INACTIVE", "Учётная запись отключена")
        else:
            cur.execute("UPDATE users SET failed_attempts = 0, locked_until = NULL, last_login = now()"
                        " WHERE id = %s", [u["id"]])
    if err:
        raise err
    token = create_token(u)
    request.state.log_user = (u["login"], u["role_code"])
    return {"access_token": token, "token_type": "bearer", "role": u["role_code"], "login": u["login"]}


class RegisterIn(BaseModel):
    login: str = Field(..., pattern=r"^[A-Za-z0-9_.]{3,50}$")
    password: str = Field(..., min_length=8, max_length=128)
    last_name: str = Field(..., min_length=1, max_length=60)
    first_name: str = Field(..., min_length=1, max_length=60)
    middle_name: str | None = Field(None, max_length=60)
    birth_date: str
    gender: Literal["M", "F"]
    phone: str = Field(..., pattern=r"^\+?[78][\d\-\s()]{10,16}$")
    email: str | None = Field(None, max_length=120)


@router.post("/auth/register", status_code=201, tags=["Аутентификация"],
             summary="Самостоятельная регистрация клиента (учётная запись + анкета + клубная карта)")
def register(body: RegisterIn, request: Request):
    from datetime import date as _date
    validate_password_policy(body.password)
    try:
        birth = _date.fromisoformat(body.birth_date)
    except ValueError:
        raise ApiError(422, "VALIDATION", "Проверьте правильность заполнения полей",
                       {"birth_date": "дата в формате ГГГГ-ММ-ДД"})
    with tx(body.login, client_ip(request)) as cur:
        cur.execute("SELECT fn_register_client(%s, %s, %s, %s, %s, %s, %s, %s, %s) AS id",
                    (body.login, hash_password(body.password), body.last_name.strip(), body.first_name.strip(),
                     (body.middle_name or "").strip() or None, birth, body.gender, body.phone, body.email))
        cid = cur.fetchone()["id"]
        cur.execute("SELECT card_number FROM clients WHERE id = %s", [cid])
        card = cur.fetchone()["card_number"]
    return {"client_id": cid, "card_number": card}


@router.post("/auth/change-password", tags=["Аутентификация"], summary="Смена собственного пароля")
def change_password(body: PasswordIn, user: CurrentUser = Depends(current_user)):
    validate_password_policy(body.new_password)
    with tx(user.login, user.ip) as cur:
        cur.execute("SELECT password_hash FROM users WHERE id = %s", [user.id])
        if not verify_password(body.old_password, cur.fetchone()["password_hash"]):
            raise ApiError(422, "BAD_PASSWORD", "Текущий пароль указан неверно")
        cur.execute("UPDATE users SET password_hash = %s WHERE id = %s", (hash_password(body.new_password), user.id))
    return {"changed": True}


@router.get("/me", summary="Текущий пользователь, права и настройки")
def me(user: CurrentUser = Depends(current_user)):
    with tx(user.login, user.ip) as cur:
        cur.execute("SELECT theme, date_format, number_format, page_size FROM user_settings WHERE user_id = %s",
                    [user.id])
        st = cur.fetchone() or {}
    return {"id": user.id, "login": user.login, "role": user.role, "client_id": user.client_id,
            "trainer_id": user.trainer_id, "permissions": PERMISSIONS.get(user.role, {}),
            "operations": sorted(op for op, roles in OPERATIONS.items() if user.role in roles), "settings": st}


@router.put("/me/settings", summary="Сохранить настройки пользователя на сервере")
def save_settings(body: SettingsIn, user: CurrentUser = Depends(current_user)):
    data = body.model_dump(exclude_none=True)
    if not data:
        raise ApiError(422, "VALIDATION", "Нет данных для сохранения")
    sets = ", ".join(f"{k} = %s" for k in data)
    with tx(user.login, user.ip) as cur:
        cur.execute(f"INSERT INTO user_settings(user_id) VALUES (%s) ON CONFLICT DO NOTHING", [user.id])
        cur.execute(f"UPDATE user_settings SET {sets}, updated_at = now() WHERE user_id = %s",
                    list(data.values()) + [user.id])
    return data


@router.get("/me/filters", summary="Сохранённые фильтры")
def get_filters(section: str | None = None, user: CurrentUser = Depends(current_user)):
    with tx(user.login, user.ip) as cur:
        cur.execute("SELECT id, section, name, params FROM saved_filters WHERE user_id = %s"
                    " AND (%s::text IS NULL OR section = %s) ORDER BY name", (user.id, section, section))
        return cur.fetchall()


@router.post("/me/filters", status_code=201, summary="Сохранить фильтр")
def add_filter(body: FilterIn, user: CurrentUser = Depends(current_user)):
    from psycopg.types.json import Jsonb
    with tx(user.login, user.ip) as cur:
        cur.execute("INSERT INTO saved_filters(user_id, section, name, params) VALUES (%s, %s, %s, %s)"
                    " ON CONFLICT (user_id, section, name) DO UPDATE SET params = EXCLUDED.params RETURNING id",
                    (user.id, body.section, body.name.strip(), Jsonb(body.params)))
        return {"id": cur.fetchone()["id"]}


@router.delete("/me/filters/{filter_id}", summary="Удалить сохранённый фильтр")
def del_filter(filter_id: int, user: CurrentUser = Depends(current_user)):
    with tx(user.login, user.ip) as cur:
        cur.execute("DELETE FROM saved_filters WHERE id = %s AND user_id = %s", (filter_id, user.id))
        if cur.rowcount == 0:
            raise ApiError(404, "NOT_FOUND", "Фильтр не найден")
    return {"deleted": True}


@router.get("/me/cabinet", summary="Личный кабинет клиента")
def cabinet(user: CurrentUser = Depends(current_user)):
    if user.role != "client" or not user.client_id:
        raise ApiError(403, "FORBIDDEN", "Личный кабинет доступен только клиенту")
    cid = user.client_id
    with tx(user.login, user.ip) as cur:
        cur.execute("SELECT id, card_number, full_name, birth_date, phone_mask, email, status,"
                    " active_membership_id, active_membership, active_until, visits_left, active_status"
                    " FROM v_clients WHERE id = %s", [cid])
        profile = cur.fetchone()
        cur.execute("SELECT id, type_name, start_date, end_date, visits_left, status, price_paid, freeze_days_left"
                    " FROM v_memberships WHERE client_id = %s ORDER BY start_date DESC", [cid])
        memberships = cur.fetchall()
        cur.execute("SELECT id, paid_at, amount, method, status, comment FROM payments WHERE client_id = %s"
                    " ORDER BY paid_at DESC LIMIT 30", [cid])
        payments = cur.fetchall()
        cur.execute("SELECT checkin_at, checkout_at, duration_min FROM v_visits WHERE client_id = %s"
                    " ORDER BY checkin_at DESC LIMIT 30", [cid])
        visits = cur.fetchall()
        cur.execute("SELECT id, session_id, starts_at, activity_name, hall_name, trainer_name, status"
                    " FROM v_bookings WHERE client_id = %s AND starts_at >= now() - interval '30 days'"
                    " ORDER BY starts_at DESC", [cid])
        bookings = cur.fetchall()
        cur.execute("SELECT f.membership_id, f.date_from, f.date_to, f.reason FROM membership_freezes f"
                    " JOIN memberships m ON m.id = f.membership_id WHERE m.client_id = %s"
                    " ORDER BY f.date_from DESC LIMIT 10", [cid])
        freezes = cur.fetchall()
    return JSONResponse(jsonable_encoder({"profile": profile, "memberships": memberships, "payments": payments,
                                          "visits": visits, "bookings": bookings, "freezes": freezes}))


@router.get("/meta", summary="Описание реестров, доступных роли (для построения интерфейса)")
def meta(user: CurrentUser = Depends(current_user)):
    out = []
    for e in ENTITIES.values():
        perms = PERMISSIONS.get(user.role, {}).get(e.name, "")
        if "r" in perms:
            m = meta_for(e)
            m["perms"] = perms
            out.append(m)
    return out


@router.get("/lookup/{entity}", summary="Справочник для выпадающих списков (id, подпись)")
def lookup(entity: str, q: str | None = None, hall_id: int | None = None, only_ok: bool = False,
           user: CurrentUser = Depends(current_user)):
    e = ENTITIES.get(entity)
    if not e or not (user.can(entity, "r") or entity in ("clients", "trainers", "halls", "activity_types",
                                                           "membership_types") and user.role in ("director", "club_admin", "trainer")):
        raise ApiError(403, "FORBIDDEN", "Недостаточно прав для этой операции")
    from psycopg import sql
    where, params = [], []
    if q:
        where.append(sql.SQL("(" + e.title_expr + ") ILIKE %s"))
        params.append(f"%{q[:50]}%")
    # выбор оборудования для занятия — только исправное, закреплённое за выбранным залом
    if entity == "equipment":
        if hall_id:
            where.append(sql.SQL("hall_id = %s"))
            params.append(hall_id)
        if only_ok:
            where.append(sql.SQL("status = 'OK'"))
    clause = sql.SQL(" WHERE ") + sql.SQL(" AND ").join(where) if where else sql.SQL("")
    with tx(user.login, user.ip) as cur:
        cur.execute(sql.SQL("SELECT id, (" + e.title_expr + ") AS title FROM {}").format(sql.Identifier(e.table))
                    + clause + sql.SQL(" ORDER BY 2 LIMIT 100"), params)
        return cur.fetchall()
