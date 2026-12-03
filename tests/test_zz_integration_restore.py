"""Интеграционные тесты core-api <-> backup-service и отказоустойчивость (выполняются последними)."""
import time


def test_backup_service_health(api, tokens):
    r = api.get("/api/admin/backup-service/health", headers=tokens["director"])
    assert r.status_code == 200 and r.json()["status"] == "ok"


def test_action_log_delivered_through_service(api, tokens, db):
    marker = f"/api/clients?size=1&probe={time.time()}"
    api.get(marker, headers=tokens["trainer"])
    time.sleep(1.5)
    assert db.execute("SELECT count(*) FROM action_log WHERE user_login = 'trainer' AND path = '/api/clients'"
                      " AND created_at > now() - interval '10 seconds'").fetchone()[0] >= 1


def test_sql_export(api, tokens):
    with api.stream("GET", "/api/admin/export-sql", headers=tokens["director"], params={"mode": "schema"}) as r:
        assert r.status_code == 200
        text = r.read().decode()
    assert "CREATE TABLE public.clients" in text and "CREATE FUNCTION public.fn_sell_membership" in text


def test_failure_and_restore(api, tokens, db):
    """Имитация инцидента: удаление данных -> восстановление из копии -> проверка целостности."""
    a = tokens["director"]
    counts = lambda: db.execute("SELECT (SELECT count(*) FROM clients), (SELECT count(*) FROM payments),"
                                " (SELECT count(*) FROM visits), (SELECT sum(amount) FROM payments)").fetchone()
    before = counts()
    b = api.post("/api/admin/backups", headers=a, json={"kind": "FULL", "comment": "pytest restore"})
    assert b.status_code == 201, b.text
    name = b.json()["file_name"]
    # инцидент: «случайное» удаление посещений и оплат персональных тренировок
    db.execute("DELETE FROM visits")
    db.execute("DELETE FROM payments WHERE personal_training_id IS NOT NULL")
    assert counts() != before
    r = api.post(f"/api/admin/backups/{name}/restore", headers=a, json={"confirm": "RESTORE"})
    assert r.status_code == 200, r.text
    assert r.json()["safety_copy"].startswith("fitlife_PRERESTORE_")
    assert counts() == before
    # ключевые объекты и права на месте
    assert db.execute("SELECT count(*) FROM pg_trigger WHERE tgname LIKE 'trg_audit_%'").fetchone()[0] >= 14
    assert api.get("/api/clients", headers=tokens["club_admin"], params={"size": 1}).status_code == 200


def test_restore_requires_confirmation(api, tokens):
    r = api.post("/api/admin/backups/fitlife_FULL_20200101_000000.dump/restore", headers=tokens["director"], json={})
    assert r.status_code == 422
