"""Подсистема статистики и отчётов. Отчёты читаются ролью СУБД fitlife_readonly."""
from datetime import date, timedelta

from fastapi import APIRouter, Depends, Query
from fastapi.encoders import jsonable_encoder
from fastapi.responses import JSONResponse

from ..db import tx
from ..errors import ApiError
from ..security import CurrentUser, require
from .crud import csv_response

router = APIRouter(prefix="/api/reports", tags=["Отчёты и аналитика"])

DOW = {1: "Пн", 2: "Вт", 3: "Ср", 4: "Чт", 5: "Пт", 6: "Сб", 7: "Вс"}
ACCOUNTANT_REPORTS = {"equipment_assets"}

REPORTS = {
    "revenue": {
        "title": "Выручка по месяцам",
        "sql": "SELECT month, payments_count, total, cash, card, online, avg_check FROM v_revenue_monthly"
               " WHERE month BETWEEN date_trunc('month', %(f)s::date) AND %(t)s ORDER BY month",
        "columns": [("month", "Месяц"), ("payments_count", "Платежей"), ("total", "Выручка, ₽"),
                    ("cash", "Наличные"), ("card", "Карта"), ("online", "Онлайн"), ("avg_check", "Средний чек")],
    },
    "revenue_methods": {
        "title": "Выручка по способам оплаты",
        "sql": "SELECT method, sum(payments_count) AS payments_count, sum(total) AS total"
               " FROM fn_revenue(%(f)s, %(t)s) GROUP BY method ORDER BY total DESC",
        "columns": [("method", "Способ"), ("payments_count", "Платежей"), ("total", "Сумма, ₽")],
    },
    "sales": {
        "title": "Продажи абонементов по тарифам",
        "sql": "SELECT type_name, sum(sold) AS sold, sum(revenue) AS revenue,"
               " round(100.0 * sum(revenue) / nullif(sum(sum(revenue)) OVER (), 0), 1) AS share_pct"
               " FROM v_membership_sales WHERE month BETWEEN date_trunc('month', %(f)s::date) AND %(t)s"
               " GROUP BY type_name ORDER BY revenue DESC",
        "columns": [("type_name", "Тариф"), ("sold", "Продано"), ("revenue", "Выручка, ₽"), ("share_pct", "Доля, %")],
    },
    "trainer_load": {
        "title": "Загрузка тренеров",
        "sql": "SELECT trainer_name, sum(sessions) AS sessions, round(avg(nullif(avg_load_pct, 0)), 1) AS avg_load_pct,"
               " sum(personal_done) AS personal_done, sum(personal_revenue) AS personal_revenue"
               " FROM v_trainer_load WHERE month BETWEEN date_trunc('month', %(f)s::date) AND %(t)s"
               " GROUP BY trainer_name ORDER BY sessions DESC",
        "columns": [("trainer_name", "Тренер"), ("sessions", "Групповых занятий"),
                    ("avg_load_pct", "Средняя заполненность, %"), ("personal_done", "Персональных"),
                    ("personal_revenue", "Выручка персональных, ₽")],
    },
    "hall_load": {
        "title": "Загрузка залов",
        "sql": "SELECT hall_name, count(*) AS sessions, round(avg(load_pct), 1) AS avg_load_pct,"
               " sum(booked) AS booked FROM v_schedule WHERE status <> 'CANCELLED'"
               " AND starts_at >= %(f)s AND starts_at < %(t)s::date + 1 GROUP BY hall_name ORDER BY sessions DESC",
        "columns": [("hall_name", "Зал"), ("sessions", "Занятий"), ("avg_load_pct", "Заполненность, %"),
                    ("booked", "Записей")],
    },
    "attendance": {
        "title": "Посещаемость по дням недели и часам",
        "sql": "SELECT dow, hour, visits FROM fn_attendance(%(f)s, %(t)s) ORDER BY dow, hour",
        "columns": [("dow", "День недели"), ("hour", "Час"), ("visits", "Посещений")],
    },
    "expiring": {
        "title": "Истекающие абонементы (14 дней)",
        "sql": "SELECT card_number, client_name, phone_mask, email, type_name, end_date, days_left, visits_left"
               " FROM v_expiring_memberships ORDER BY end_date, client_name",
        "columns": [("card_number", "Карта"), ("client_name", "Клиент"), ("phone_mask", "Телефон"),
                    ("email", "E-mail"), ("type_name", "Тариф"), ("end_date", "Окончание"),
                    ("days_left", "Осталось дней"), ("visits_left", "Посещений")],
    },
    "equipment_assets": {
        "title": "Основные средства по залам",
        "sql": "SELECT hall_name, items, in_service, in_repair, cost, accumulated_depreciation, residual_value"
               " FROM v_equipment_by_hall ORDER BY hall_name",
        "columns": [("hall_name", "Зал"), ("items", "Единиц"), ("in_service", "Исправно"), ("in_repair", "В ремонте"),
                    ("cost", "Первоначальная стоимость, ₽"), ("accumulated_depreciation", "Накопленная амортизация, ₽"),
                    ("residual_value", "Остаточная стоимость, ₽")],
    },
}


def run_report(name: str, f: date, t: date):
    rep = REPORTS.get(name)
    if not rep:
        raise ApiError(404, "NOT_FOUND", "Отчёт не найден")
    if f > t:
        raise ApiError(422, "BAD_PERIOD", "Начало периода позже окончания")
    with tx(readonly=True) as cur:
        cur.execute(rep["sql"], {"f": f, "t": t})
        rows = cur.fetchall()
    if name == "attendance":
        for r in rows:
            r["dow_name"] = DOW[r["dow"]]
    return rep, rows


@router.get("", summary="Список доступных отчётов")
def list_reports(user: CurrentUser = Depends(require("reports", "r"))):
    return [{"name": k, "title": v["title"], "columns": [{"key": c, "label": l} for c, l in v["columns"]]}
            for k, v in REPORTS.items() if user.role != "accountant" or k in ACCOUNTANT_REPORTS]


@router.get("/dashboard", summary="Ключевые показатели (KPI)")
def dashboard(user: CurrentUser = Depends(require("reports", "r"))):
    if user.role == "accountant":
        raise ApiError(403, "FORBIDDEN", "Дашборд доступен управляющему и администратору клуба")
    with tx(user.login, user.ip) as cur:
        cur.execute("""
            SELECT
              (SELECT count(*) FROM memberships WHERE status = 'ACTIVE') AS active_memberships,
              (SELECT count(*) FROM clients WHERE status = 'ACTIVE') AS active_clients,
              (SELECT count(*) FROM visits WHERE checkin_at::date = CURRENT_DATE) AS visits_today,
              (SELECT count(*) FROM visits WHERE checkout_at IS NULL) AS in_club_now,
              (SELECT coalesce(sum(amount), 0) FROM payments WHERE status = 'PAID'
                 AND paid_at >= date_trunc('month', now())) AS revenue_month,
              (SELECT coalesce(sum(amount), 0) FROM payments WHERE status = 'PAID'
                 AND paid_at >= date_trunc('month', now()) - interval '1 month'
                 AND paid_at < now() - interval '1 month') AS revenue_prev_same_period,
              (SELECT count(*) FROM group_sessions WHERE starts_at::date = CURRENT_DATE
                 AND status <> 'CANCELLED') AS sessions_today,
              (SELECT count(*) FROM v_expiring_memberships) AS expiring_14d
        """)
        kpi = cur.fetchone()
        cur.execute("SELECT id, starts_at, activity_name, trainer_name, hall_name, booked, capacity, load_pct"
                    " FROM v_schedule WHERE starts_at >= now() AND status = 'PLANNED' ORDER BY starts_at LIMIT 8")
        kpi["upcoming"] = cur.fetchall()
    return JSONResponse(jsonable_encoder(kpi))


@router.get("/{name}", summary="Данные отчёта за период (format=csv — выгрузка)")
def report(name: str, date_from: date | None = None, date_to: date | None = None,
           format: str = Query("json", pattern="^(json|csv)$"),
           user: CurrentUser = Depends(require("reports", "r"))):
    if user.role == "accountant" and name not in ACCOUNTANT_REPORTS:
        raise ApiError(403, "FORBIDDEN", "Бухгалтеру доступен только отчёт по основным средствам")
    t = date_to or date.today()
    f = date_from or (t - timedelta(days=180))
    if format == "csv" and not user.can("reports", "e"):
        raise ApiError(403, "FORBIDDEN", "Недостаточно прав для экспорта")
    rep, rows = run_report(name, f, t)
    if format == "csv":
        cols = rep["columns"]
        if name == "attendance":
            cols = [("dow_name", "День недели"), ("hour", "Час"), ("visits", "Посещений")]
        return csv_response(f"{rep['title']} {f:%d.%m.%Y}-{t:%d.%m.%Y}.csv", [l for _, l in cols],
                            [c for c, _ in cols], rows)
    return JSONResponse(jsonable_encoder({"title": rep["title"], "date_from": f, "date_to": t,
                                          "columns": [{"key": c, "label": l} for c, l in rep["columns"]],
                                          "rows": rows}))
