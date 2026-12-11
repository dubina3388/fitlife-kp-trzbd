"""Бизнес-операции: вызывают хранимые процедуры и функции СУБД в транзакциях."""
from datetime import date, datetime
from typing import Literal

from fastapi import APIRouter, Depends
from fastapi.encoders import jsonable_encoder
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field

from ..db import tx
from ..errors import ApiError
from ..security import CurrentUser, current_user, require_op

router = APIRouter(prefix="/api", tags=["Бизнес-операции"])


class SellIn(BaseModel):
    client_id: int = Field(..., gt=0, description="Клиент")
    membership_type_id: int = Field(..., gt=0, description="Тариф")
    start_date: date = Field(default_factory=date.today, description="Дата начала")
    method: Literal["CASH", "CARD", "ONLINE"] = "CARD"


class FreezeIn(BaseModel):
    date_from: date = Field(default_factory=date.today)
    days: int = Field(..., gt=0, le=90)
    reason: str = Field(..., min_length=3, max_length=200)


class SelfBuyIn(BaseModel):
    membership_type_id: int = Field(..., gt=0, description="Тариф")
    start_date: date = Field(default_factory=date.today)


class ReasonIn(BaseModel):
    reason: str = Field(..., min_length=3, max_length=200)


class PayIn(BaseModel):
    method: Literal["CASH", "CARD", "ONLINE"] = "CARD"


class BookIn(BaseModel):
    client_id: int | None = Field(None, gt=0, description="Для администратора клуба; клиент записывается сам")


class EquipmentIn(BaseModel):
    equipment_ids: list[int] = Field(default_factory=list)


class CheckIn(BaseModel):
    client_id: int | None = Field(None, gt=0)
    card_number: str | None = Field(None, pattern=r"^FL\d{6}$")


class ActivitiesIn(BaseModel):
    activity_ids: list[int] = Field(default_factory=list)


@router.post("/memberships/sell", status_code=201, summary="Продажа абонемента (абонемент + оплата в одной транзакции)")
def sell(body: SellIn, user: CurrentUser = Depends(require_op("sell_membership"))):
    with tx(user.login, user.ip) as cur:
        cur.execute("SELECT fn_sell_membership(%s, %s, %s, %s, %s) AS id",
                    (body.client_id, body.membership_type_id, body.start_date, body.method, user.id))
        mid = cur.fetchone()["id"]
        cur.execute("SELECT * FROM v_memberships WHERE id = %s", [mid])
        row = cur.fetchone()
    return JSONResponse(jsonable_encoder(row), status_code=201)


@router.post("/me/buy", status_code=201, summary="Онлайн-покупка абонемента клиентом (самостоятельно)")
def self_buy(body: SelfBuyIn, user: CurrentUser = Depends(require_op("buy_self"))):
    if not user.client_id:
        raise ApiError(403, "FORBIDDEN", "Учётная запись не связана с клиентом")
    with tx(user.login, user.ip) as cur:
        cur.execute("SELECT fn_sell_membership(%s, %s, %s, 'ONLINE', NULL) AS id",
                    (user.client_id, body.membership_type_id, body.start_date))
        mid = cur.fetchone()["id"]
        cur.execute("SELECT * FROM v_memberships WHERE id = %s", [mid])
        row = cur.fetchone()
    return JSONResponse(jsonable_encoder(row), status_code=201)


@router.post("/memberships/{membership_id}/freeze", summary="Заморозка абонемента на N дней (лимит — в тарифе)")
def freeze(membership_id: int, body: FreezeIn, user: CurrentUser = Depends(require_op("freeze_membership"))):
    with tx(user.login, user.ip) as cur:
        if user.role == "client":
            cur.execute("SELECT client_id FROM memberships WHERE id = %s", [membership_id])
            m = cur.fetchone()
            if not m or m["client_id"] != user.client_id:
                raise ApiError(403, "FORBIDDEN", "Можно заморозить только свой абонемент")
        cur.execute("CALL sp_freeze_membership(%s, %s, %s, %s, %s)",
                    (membership_id, body.date_from, body.days, body.reason, user.id))
        cur.execute("SELECT * FROM v_memberships WHERE id = %s", [membership_id])
        row = cur.fetchone()
    return JSONResponse(jsonable_encoder(row))


@router.get("/memberships/{membership_id}/freezes", summary="Заморозки абонемента")
def freezes(membership_id: int, user: CurrentUser = Depends(current_user)):
    if not user.can("memberships", "r"):
        raise ApiError(403, "FORBIDDEN", "Недостаточно прав для этой операции")
    with tx(user.login, user.ip) as cur:
        if user.role == "client":
            cur.execute("SELECT client_id FROM memberships WHERE id = %s", [membership_id])
            m = cur.fetchone()
            if not m or m["client_id"] != user.client_id:
                raise ApiError(403, "FORBIDDEN", "Доступны только свои абонементы")
        cur.execute("SELECT date_from, date_to, reason, created_at FROM membership_freezes"
                    " WHERE membership_id = %s ORDER BY date_from", [membership_id])
        return JSONResponse(jsonable_encoder(cur.fetchall()))


@router.post("/memberships/refresh-statuses", summary="Пакетное обновление статусов абонементов")
def refresh(user: CurrentUser = Depends(require_op("refresh_statuses"))):
    with tx(user.login, user.ip) as cur:
        cur.execute("CALL sp_refresh_membership_statuses(0, 0)")
        r = cur.fetchone()
    return {"expired": r["p_expired"], "unfrozen": r["p_unfrozen"]}


@router.post("/payments/{payment_id}/refund", summary="Возврат платежа (только управляющий)")
def refund(payment_id: int, body: ReasonIn, user: CurrentUser = Depends(require_op("refund_payment"))):
    with tx(user.login, user.ip) as cur:
        cur.execute("CALL sp_refund_payment(%s, %s, %s)", (payment_id, body.reason, user.id))
    return {"id": payment_id, "status": "REFUNDED"}


@router.post("/personal_trainings/{pt_id}/pay", status_code=201, summary="Оплата персональной тренировки")
def pay_pt(pt_id: int, body: PayIn, user: CurrentUser = Depends(require_op("pay_personal"))):
    with tx(user.login, user.ip) as cur:
        cur.execute("SELECT client_id, price, status FROM personal_trainings WHERE id = %s FOR UPDATE", [pt_id])
        pt = cur.fetchone()
        if not pt:
            raise ApiError(404, "NOT_FOUND", "Тренировка не найдена")
        if pt["status"] == "CANCELLED":
            raise ApiError(422, "FL070", "Нельзя оплатить отменённую тренировку")
        cur.execute("SELECT 1 FROM payments WHERE personal_training_id = %s AND status = 'PAID'", [pt_id])
        if cur.fetchone():
            raise ApiError(409, "FL071", "Тренировка уже оплачена")
        cur.execute("INSERT INTO payments(client_id, personal_training_id, amount, method, operator_id, comment)"
                    " VALUES (%s, %s, %s, %s, %s, 'Персональная тренировка') RETURNING id",
                    (pt["client_id"], pt_id, pt["price"], body.method, user.id))
        pid = cur.fetchone()["id"]
    return {"payment_id": pid}


@router.post("/sessions/{session_id}/book", status_code=201, summary="Запись на групповое занятие")
def book(session_id: int, body: BookIn | None = None, user: CurrentUser = Depends(current_user)):
    if user.can_op("book_any"):
        if not body or not body.client_id:
            raise ApiError(422, "VALIDATION", "Укажите клиента", {"client_id": "обязательное поле"})
        client_id = body.client_id
    elif user.can_op("book_self"):
        if not user.client_id:
            raise ApiError(403, "FORBIDDEN", "Учётная запись не связана с клиентом")
        client_id = user.client_id
    else:
        raise ApiError(403, "FORBIDDEN", "Недостаточно прав для этой операции")
    with tx(user.login, user.ip) as cur:
        cur.execute("SELECT fn_book_session(%s, %s) AS id", (session_id, client_id))
        bid = cur.fetchone()["id"]
    return {"booking_id": bid}


@router.post("/bookings/{booking_id}/cancel", summary="Отмена записи (клиент — не позднее чем за 2 часа)")
def cancel_booking(booking_id: int, user: CurrentUser = Depends(current_user)):
    with tx(user.login, user.ip) as cur:
        cur.execute("SELECT client_id FROM bookings WHERE id = %s", [booking_id])
        b = cur.fetchone()
        if not b:
            raise ApiError(404, "NOT_FOUND", "Запись не найдена")
        if user.role == "client":
            if b["client_id"] != user.client_id:
                raise ApiError(403, "FORBIDDEN", "Можно отменить только свою запись")
        elif not user.can_op("book_any"):
            raise ApiError(403, "FORBIDDEN", "Недостаточно прав для этой операции")
        cur.execute("SELECT fn_cancel_booking(%s, %s)", (booking_id, user.role == "client"))
    return {"id": booking_id, "status": "CANCELLED"}


@router.put("/sessions/{session_id}/equipment", summary="Оборудование занятия (связь М:М, выбирает тренер)")
def set_equipment(session_id: int, body: EquipmentIn, user: CurrentUser = Depends(current_user)):
    if not user.can("sessions", "u"):
        raise ApiError(403, "FORBIDDEN", "Недостаточно прав для этой операции")
    with tx(user.login, user.ip) as cur:
        cur.execute("SELECT trainer_id, hall_id FROM group_sessions WHERE id = %s", [session_id])
        s = cur.fetchone()
        if not s:
            raise ApiError(404, "NOT_FOUND", "Занятие не найдено")
        if user.role == "trainer" and s["trainer_id"] != user.trainer_id:
            raise ApiError(403, "FORBIDDEN", "Изменять можно только свои занятия")
        if body.equipment_ids:
            cur.execute("SELECT count(*) AS n FROM equipment WHERE id = ANY(%s) AND hall_id = %s",
                        (body.equipment_ids, s["hall_id"]))
            if cur.fetchone()["n"] != len(set(body.equipment_ids)):
                raise ApiError(422, "FL082", "Оборудование должно быть закреплено за залом занятия")
        cur.execute("DELETE FROM session_equipment WHERE session_id = %s AND NOT (equipment_id = ANY(%s))",
                    (session_id, body.equipment_ids))
        for eid in body.equipment_ids:
            cur.execute("INSERT INTO session_equipment VALUES (%s, %s) ON CONFLICT DO NOTHING", (session_id, eid))
    return {"session_id": session_id, "equipment_ids": body.equipment_ids}


@router.get("/sessions/{session_id}/equipment", summary="Оборудование занятия")
def get_equipment(session_id: int, user: CurrentUser = Depends(current_user)):
    if not user.can("sessions", "r"):
        raise ApiError(403, "FORBIDDEN", "Недостаточно прав для этой операции")
    with tx(user.login, user.ip) as cur:
        cur.execute("SELECT equipment_id FROM session_equipment WHERE session_id = %s", [session_id])
        return [r["equipment_id"] for r in cur.fetchall()]


@router.post("/sessions/{session_id}/complete", summary="Завершить занятие (проводится независимо от числа записавшихся)")
def complete(session_id: int, user: CurrentUser = Depends(require_op("complete_session"))):
    with tx(user.login, user.ip) as cur:
        if user.role == "trainer":
            cur.execute("SELECT trainer_id FROM group_sessions WHERE id = %s", [session_id])
            s = cur.fetchone()
            if not s or s["trainer_id"] != user.trainer_id:
                raise ApiError(403, "FORBIDDEN", "Завершать можно только свои занятия")
        cur.execute("CALL sp_complete_session(%s)", [session_id])
    return {"id": session_id, "status": "DONE"}


@router.post("/personal_trainings/{pt_id}/complete", summary="Завершить персональную тренировку (тренер — только свою)")
def complete_pt(pt_id: int, user: CurrentUser = Depends(require_op("complete_session"))):
    with tx(user.login, user.ip) as cur:
        cur.execute("SELECT trainer_id, status, starts_at FROM personal_trainings WHERE id = %s FOR UPDATE", [pt_id])
        p = cur.fetchone()
        if not p:
            raise ApiError(404, "NOT_FOUND", "Тренировка не найдена")
        if user.role == "trainer" and p["trainer_id"] != user.trainer_id:
            raise ApiError(403, "FORBIDDEN", "Завершать можно только свои тренировки")
        if p["status"] != "PLANNED" or p["starts_at"] > datetime.now(p["starts_at"].tzinfo):
            raise ApiError(422, "FL061", "Завершить можно только начавшуюся запланированную тренировку")
        cur.execute("UPDATE personal_trainings SET status = 'DONE' WHERE id = %s", [pt_id])
    return {"id": pt_id, "status": "DONE"}




@router.get("/sessions/{session_id}/bookings", summary="Список записанных на занятие")
def session_bookings(session_id: int, user: CurrentUser = Depends(current_user)):
    if not user.can("bookings", "r"):
        raise ApiError(403, "FORBIDDEN", "Недостаточно прав для этой операции")
    with tx(user.login, user.ip) as cur:
        q = "SELECT id, client_id, card_number, client_name, status, created_at, trainer_id FROM v_bookings" \
            " WHERE session_id = %s"
        params = [session_id]
        if user.role == "trainer":
            q += " AND trainer_id = %s"
            params.append(user.trainer_id or -1)
        elif user.role == "client":
            q += " AND client_id = %s"
            params.append(user.client_id or -1)
        cur.execute(q + " ORDER BY client_name", params)
        return JSONResponse(jsonable_encoder(cur.fetchall()))


def _resolve_client(cur, body: CheckIn) -> int:
    if body.client_id:
        return body.client_id
    if body.card_number:
        cur.execute("SELECT id FROM clients WHERE card_number = %s", [body.card_number])
        r = cur.fetchone()
        if r:
            return r["id"]
        raise ApiError(404, "NOT_FOUND", "Клиент с такой картой не найден")
    raise ApiError(422, "VALIDATION", "Укажите клиента или номер карты")


@router.post("/visits/checkin", status_code=201, summary="Проход в клуб (проверка абонемента, списание посещения)")
def checkin(body: CheckIn, user: CurrentUser = Depends(require_op("checkin"))):
    with tx(user.login, user.ip) as cur:
        cid = _resolve_client(cur, body)
        cur.execute("SELECT fn_checkin(%s) AS id", [cid])
        vid = cur.fetchone()["id"]
        cur.execute("SELECT v.id, v.client_id, v.card_number, v.client_name, v.checkin_at, v.checkout_at,"
                    " v.duration_min, m.visits_left, m.end_date AS active_until, mt.name AS type_name FROM v_visits v"
                    " JOIN memberships m ON m.id = v.membership_id"
                    " JOIN membership_types mt ON mt.id = m.membership_type_id WHERE v.id = %s", [vid])
        row = cur.fetchone()
    return JSONResponse(jsonable_encoder(row), status_code=201)


@router.post("/visits/checkout", summary="Отметка выхода из клуба")
def checkout(body: CheckIn, user: CurrentUser = Depends(require_op("checkin"))):
    with tx(user.login, user.ip) as cur:
        cid = _resolve_client(cur, body)
        cur.execute("SELECT fn_checkout(%s) AS id", [cid])
        vid = cur.fetchone()["id"]
    return {"visit_id": vid}


@router.get("/visits/in-club", summary="Клиенты, находящиеся в клубе сейчас")
def in_club(user: CurrentUser = Depends(require_op("checkin"))):
    with tx(user.login, user.ip) as cur:
        cur.execute("SELECT id, client_id, card_number, client_name, checkin_at FROM v_visits"
                    " WHERE checkout_at IS NULL ORDER BY checkin_at")
        return JSONResponse(jsonable_encoder(cur.fetchall()))


@router.put("/trainers/{trainer_id}/activities", summary="Квалификация тренера (связь М:М)")
def set_activities(trainer_id: int, body: ActivitiesIn, user: CurrentUser = Depends(require_op("trainer_activities"))):
    with tx(user.login, user.ip) as cur:
        cur.execute("DELETE FROM trainer_activities WHERE trainer_id = %s AND NOT (activity_type_id = ANY(%s))",
                    (trainer_id, body.activity_ids))
        for a in body.activity_ids:
            cur.execute("INSERT INTO trainer_activities VALUES (%s, %s) ON CONFLICT DO NOTHING", (trainer_id, a))
    return {"trainer_id": trainer_id, "activity_ids": body.activity_ids}


@router.get("/trainers/{trainer_id}/activities", summary="Квалификация тренера")
def get_activities(trainer_id: int, user: CurrentUser = Depends(current_user)):
    with tx(user.login, user.ip) as cur:
        cur.execute("SELECT activity_type_id FROM trainer_activities WHERE trainer_id = %s", [trainer_id])
        return [r["activity_type_id"] for r in cur.fetchall()]
