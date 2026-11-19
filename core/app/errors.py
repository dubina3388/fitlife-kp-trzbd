"""Преобразование ошибок СУБД в понятные коды и сообщения API."""
import logging

import psycopg
from fastapi import Request
from fastapi.responses import JSONResponse

log = logging.getLogger("fitlife")

CONSTRAINT_MESSAGES = {
    "users_login_key": "Пользователь с таким логином уже существует",
    "clients_card_number_key": "Номер клубной карты уже используется",
    "clients_email_key": "Клиент с таким e-mail уже зарегистрирован",
    "clients_user_id_key": "Учётная запись уже привязана к другому клиенту",
    "trainers_user_id_key": "Учётная запись уже привязана к другому тренеру",
    "halls_name_key": "Зал с таким названием уже существует",
    "activity_types_name_key": "Вид занятия с таким названием уже существует",
    "membership_types_name_key": "Тариф с таким названием уже существует",
    "equipment_inv_number_key": "Инвентарный номер уже используется",
    "bookings_session_id_client_id_key": "Клиент уже записан на это занятие",
    "saved_filters_user_id_section_name_key": "Фильтр с таким названием уже сохранён",
    "ex_hall_overlap": "Зал уже занят другим занятием в это время",
    "ex_pt_trainer_overlap": "У тренера уже есть персональная тренировка в это время",
    "ux_visits_open": "Клиент уже находится в клубе",
}


class ApiError(Exception):
    def __init__(self, status: int, code: str, message: str, details=None):
        self.status, self.code, self.message, self.details = status, code, message, details


def error_body(code: str, message: str, details=None):
    body = {"error": {"code": code, "message": message}}
    if details is not None:
        body["error"]["details"] = details
    return body


def db_error_to_api(e: psycopg.Error) -> ApiError:
    state = e.sqlstate or ""
    diag = e.diag
    cname = diag.constraint_name or ""
    primary = diag.message_primary or str(e)
    if state.startswith("FL"):
        return ApiError(422, state, primary)
    if state == "23505":
        return ApiError(409, "UNIQUE_VIOLATION", CONSTRAINT_MESSAGES.get(cname, "Нарушена уникальность: " + cname))
    if state == "23503":
        if "is still referenced" in (diag.message_detail or "") or "update or delete" in primary:
            return ApiError(409, "HAS_REFERENCES", "Нельзя удалить запись: на неё ссылаются другие данные")
        return ApiError(422, "BAD_REFERENCE", "Указана ссылка на несуществующую запись")
    if state == "23514":
        return ApiError(422, "CHECK_VIOLATION", f"Значение не прошло проверку ограничения «{cname}»")
    if state == "23502":
        return ApiError(422, "NOT_NULL", f"Не заполнено обязательное поле «{diag.column_name}»")
    if state == "23P01":
        return ApiError(409, "OVERLAP", CONSTRAINT_MESSAGES.get(cname, "Пересечение по времени"))
    if state.startswith("22"):
        return ApiError(422, "BAD_DATA", "Некорректный формат данных: " + primary)
    if state == "42501":
        return ApiError(403, "DB_FORBIDDEN", "Недостаточно прав в СУБД для операции")
    log.exception("Необработанная ошибка СУБД", exc_info=e)
    return ApiError(500, "DB_ERROR", "Внутренняя ошибка базы данных")


async def api_error_handler(_: Request, exc: ApiError):
    return JSONResponse(error_body(exc.code, exc.message, exc.details), status_code=exc.status)


async def db_error_handler(_: Request, exc: psycopg.Error):
    e = db_error_to_api(exc)
    return JSONResponse(error_body(e.code, e.message), status_code=e.status)
