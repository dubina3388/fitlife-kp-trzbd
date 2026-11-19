"""Модульные тесты серверной логики СУБД: процедуры, функции, триггеры, ограничения, транзакции."""
from datetime import date, timedelta

import psycopg
import pytest


@pytest.fixture()
def client_id(db):
    return db.execute("INSERT INTO clients(card_number, last_name, first_name, birth_date, gender, phone_enc, phone_mask)"
                      " VALUES (fn_next_card_number(), 'юнит', 'тест', '1990-01-01', 'M', fn_encrypt('+79990000000'),"
                      " fn_mask_phone('+79990000000')) RETURNING id").fetchone()[0]


def test_name_normalization_trigger(db, client_id):
    assert db.execute("SELECT last_name, first_name FROM clients WHERE id = %s", [client_id]).fetchone() == ("Юнит", "Тест")


def test_mask_phone_function(db):
    assert db.execute("SELECT fn_mask_phone('+7 (916) 123-45-67')").fetchone()[0] == "+7 (9**) ***-**-67"


def test_sell_is_atomic_on_error(db, client_id):
    before = db.execute("SELECT count(*) FROM payments").fetchone()[0]
    with pytest.raises(psycopg.Error) as ex:
        db.execute("SELECT fn_sell_membership(%s, 2, %s, 'BITCOIN', 1)", [client_id, date.today()])
    assert ex.value.sqlstate == "FL014"
    assert db.execute("SELECT count(*) FROM payments").fetchone()[0] == before
    assert db.execute("SELECT count(*) FROM memberships WHERE client_id = %s", [client_id]).fetchone()[0] == 0


def test_sell_calculates_dates_and_visits(db, client_id):
    mid = db.execute("SELECT fn_sell_membership(%s, 7, %s, 'CARD', 1)", [client_id, date.today()]).fetchone()[0]
    s, e, v = db.execute("SELECT start_date, end_date, visits_left FROM memberships WHERE id = %s", [mid]).fetchone()
    assert (e - s).days == 59 and v == 12


def test_sell_in_past_rejected(db, client_id):
    with pytest.raises(psycopg.Error) as ex:
        db.execute("SELECT fn_sell_membership(%s, 2, %s, 'CARD', 1)", [client_id, date.today() - timedelta(days=1)])
    assert ex.value.sqlstate == "FL013"


def test_transaction_rollback_explicit(db, client_id):
    with pytest.raises(psycopg.Error):
        with db.transaction():
            db.execute("SELECT fn_sell_membership(%s, 2, %s, 'CARD', 1)", [client_id, date.today()])
            db.execute("SELECT fn_checkin(%s)", [client_id])
            db.execute("SELECT 1/0")
    assert db.execute("SELECT count(*) FROM memberships WHERE client_id = %s", [client_id]).fetchone()[0] == 0
    assert db.execute("SELECT count(*) FROM visits WHERE client_id = %s", [client_id]).fetchone()[0] == 0


def test_limited_membership_expires_after_last_visit(db, client_id):
    mid = db.execute("SELECT fn_sell_membership(%s, 1, %s, 'CASH', 1)", [client_id, date.today()]).fetchone()[0]
    db.execute("SELECT fn_checkin(%s)", [client_id])
    db.execute("SELECT fn_checkout(%s)", [client_id])
    assert db.execute("SELECT visits_left FROM memberships WHERE id = %s", [mid]).fetchone()[0] == 0
    with pytest.raises(psycopg.Error) as ex:
        db.execute("SELECT fn_checkin(%s)", [client_id])
    assert ex.value.sqlstate == "FL052"
    db.execute("CALL sp_refresh_membership_statuses()")
    assert db.execute("SELECT status FROM memberships WHERE id = %s", [mid]).fetchone()[0] == "EXPIRED"


def test_refund_procedure(db, client_id):
    mid = db.execute("SELECT fn_sell_membership(%s, 2, %s, 'CARD', 1)", [client_id, date.today()]).fetchone()[0]
    pid = db.execute("SELECT id FROM payments WHERE membership_id = %s", [mid]).fetchone()[0]
    db.execute("CALL sp_refund_payment(%s, 'тест возврата', 1)", [pid])
    assert db.execute("SELECT status FROM payments WHERE id = %s", [pid]).fetchone()[0] == "REFUNDED"
    assert db.execute("SELECT status FROM memberships WHERE id = %s", [mid]).fetchone()[0] == "CANCELLED"
    with pytest.raises(psycopg.Error) as ex:
        db.execute("CALL sp_refund_payment(%s, 'повтор', 1)", [pid])
    assert ex.value.sqlstate == "FL031"


def test_capacity_trigger(db):
    sid = db.execute("SELECT id FROM group_sessions WHERE status = 'PLANNED' AND starts_at > now() + interval '1 day'"
                     " ORDER BY id LIMIT 1").fetchone()[0]
    db.execute("UPDATE group_sessions SET capacity = (SELECT count(*) FROM bookings WHERE session_id = %s"
               " AND status IN ('BOOKED','ATTENDED')) WHERE id = %s", [sid, sid])
    free = db.execute("SELECT id FROM clients WHERE id NOT IN (SELECT client_id FROM bookings WHERE session_id = %s)"
                      " LIMIT 1", [sid]).fetchone()[0]
    with pytest.raises(psycopg.Error) as ex:
        db.execute("INSERT INTO bookings(session_id, client_id) VALUES (%s, %s)", [sid, free])
    assert ex.value.sqlstate == "FL007"
    db.execute("UPDATE group_sessions SET capacity = 20 WHERE id = %s", [sid])


def test_hall_exclusion_constraint(db):
    """Свободный тренер (17) с нужной квалификацией не проходит в занятый зал — срабатывает EXCLUDE."""
    act, hall, st, en = db.execute("SELECT activity_type_id, hall_id, starts_at, ends_at FROM group_sessions"
                                   " WHERE status = 'PLANNED' AND hall_id = 2 LIMIT 1").fetchone()
    db.execute("INSERT INTO trainer_activities VALUES (17, %s) ON CONFLICT DO NOTHING", [act])
    with pytest.raises(psycopg.errors.ExclusionViolation):
        db.execute("INSERT INTO group_sessions(activity_type_id, trainer_id, hall_id, starts_at, ends_at, capacity)"
                   " VALUES (%s, 17, %s, %s, %s, 5)", [act, hall, st, en])


def test_check_constraints(db):
    with pytest.raises(psycopg.errors.CheckViolation):
        db.execute("INSERT INTO membership_types(name, duration_days, price) VALUES ('Бракованный', 30, -1)")
    with pytest.raises(psycopg.errors.CheckViolation):
        db.execute("INSERT INTO halls(name, hall_type, capacity) VALUES ('Зал Х', 'SPA', 10)")


def test_fk_restrict(db):
    with pytest.raises(psycopg.errors.ForeignKeyViolation):
        db.execute("DELETE FROM membership_types WHERE id = 2")


def test_membership_type_guard_trigger(db):
    with pytest.raises(psycopg.Error) as ex:
        db.execute("UPDATE membership_types SET duration_days = 31 WHERE id = 2")
    assert ex.value.sqlstate == "FL008"


def test_audit_trigger_records_user(db, client_id):
    db.execute("UPDATE clients SET notes = 'audit' WHERE id = %s", [client_id])
    row = db.execute("SELECT operation, changed_by, new_data->>'notes' FROM audit_log WHERE table_name = 'clients'"
                     " AND row_pk = %s ORDER BY id DESC LIMIT 1", [str(client_id)]).fetchone()
    assert row == ("UPDATE", "pytest", "audit")


def test_views_return_data(db):
    for v in ["v_clients", "v_memberships", "v_payments", "v_schedule", "v_bookings", "v_visits", "v_trainers",
              "v_equipment", "v_revenue_monthly", "v_membership_sales", "v_trainer_load", "v_attendance_heatmap",
              "v_expiring_memberships", "v_personal_trainings", "v_users"]:
        assert db.execute(f"SELECT count(*) FROM {v}").fetchone()[0] > 0, v


def test_normal_forms_no_duplicate_type_data(db):
    """3НФ: атрибуты тарифа хранятся только в membership_types, в абонементе — ссылка и фактическая цена продажи."""
    cols = {r[0] for r in db.execute("SELECT column_name FROM information_schema.columns WHERE table_name = 'memberships'")}
    assert "duration_days" not in cols and "name" not in cols and "membership_type_id" in cols
