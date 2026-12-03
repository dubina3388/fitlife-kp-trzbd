"""Тесты безопасности: аутентификация, RBAC, SQL-инъекции, шифрование и маскирование, права СУБД."""
import psycopg
import pytest

from conftest import ENV


def test_requires_token(api):
    assert api.get("/api/clients").status_code == 401
    assert api.get("/api/clients", headers={"Authorization": "Bearer abc.def.ghi"}).json()["error"]["code"] == "BAD_TOKEN"


def test_bad_password(api):
    r = api.post("/api/auth/login", json={"login": "trainer", "password": "wrong"})
    assert r.status_code == 401 and r.json()["error"]["code"] == "BAD_CREDENTIALS"


def test_lockout_after_failed_logins(api, tokens, db):
    login = "locktest"
    db.execute("DELETE FROM users WHERE login = %s", [login])
    db.execute("INSERT INTO users(login, password_hash, role_id) VALUES (%s, crypt('Lock12345', gen_salt('bf')),"
               " (SELECT id FROM roles WHERE code = 'trainer'))", [login])
    for _ in range(5):
        api.post("/api/auth/login", json={"login": login, "password": "bad"})
    r = api.post("/api/auth/login", json={"login": login, "password": "Lock12345"})
    assert r.status_code == 423
    db.execute("DELETE FROM users WHERE login = %s", [login])


@pytest.mark.parametrize("role,method,path,body", [
    ("trainer", "GET", "/api/users", None),
    ("trainer", "GET", "/api/payments", None),
    ("client", "GET", "/api/clients", None),
    ("client", "POST", "/api/visits/checkin", {"client_id": 1}),
    ("accountant", "POST", "/api/clients", {"last_name": "Х"}),
    ("accountant", "DELETE", "/api/clients/1", None),
    ("club_admin", "POST", "/api/payments/1/refund", {"reason": "попытка"}),
    ("club_admin", "DELETE", "/api/clients/1", None),
    ("club_admin", "GET", "/api/admin/backups", None),
    ("club_admin", "GET", "/api/audit", None),
    ("trainer", "POST", "/api/memberships/sell", {"client_id": 1, "membership_type_id": 2}),
    ("client", "GET", "/api/reports/revenue", None),
])
def test_rbac_forbidden(api, tokens, role, method, path, body):
    r = api.request(method, path, headers=tokens[role], json=body)
    assert r.status_code == 403, f"{role} {method} {path}: {r.status_code} {r.text}"


def test_forbidden_attempt_is_logged(api, tokens, db):
    api.get("/api/users", headers=tokens["trainer"])
    import time
    time.sleep(1)
    row = db.execute("SELECT level, status FROM action_log WHERE user_login = 'trainer' AND path = '/api/users'"
                     " ORDER BY id DESC LIMIT 1").fetchone()
    assert row == ("WARN", 403)


def test_trainer_sees_only_own_bookings(api, tokens):
    rows = api.get("/api/bookings", headers=tokens["trainer"], params={"size": 100}).json()["rows"]
    me = api.get("/api/me", headers=tokens["trainer"]).json()
    assert me["trainer_id"] == 16
    full = api.get("/api/bookings", headers=tokens["director"], params={"size": 1}).json()["total"]
    own = api.get("/api/bookings", headers=tokens["trainer"], params={"size": 1}).json()["total"]
    assert 0 < own < full
    assert all(r["trainer_name"].startswith("Виноградов") for r in rows)


def test_client_cannot_cancel_foreign_booking(api, tokens, db):
    bid = db.execute("SELECT id FROM bookings WHERE client_id <> 1 AND status = 'BOOKED' LIMIT 1").fetchone()[0]
    r = api.post(f"/api/bookings/{bid}/cancel", headers=tokens["client"])
    assert r.status_code == 403


@pytest.mark.parametrize("payload", ["' OR 1=1 --", "'; DROP TABLE clients; --", "\" OR \"\"=\"", "1; SELECT pg_sleep(5)"])
def test_sql_injection_in_search(api, tokens, payload):
    r = api.get("/api/clients", headers=tokens["club_admin"], params={"q": payload})
    assert r.status_code == 200 and r.json()["total"] == 0


@pytest.mark.parametrize("params", [{"sort": "id; DROP TABLE users"}, {"f_status; --": "x"},
                                    {"f_status": "ACTIVE' OR '1'='1"}])
def test_sql_injection_in_sort_and_filters(api, tokens, params, db):
    r = api.get("/api/clients", headers=tokens["club_admin"], params=params)
    assert r.status_code in (200, 422)
    if r.status_code == 200:
        assert r.json()["total"] == 0
    assert db.execute("SELECT count(*) FROM users").fetchone()[0] >= 5


def test_password_is_bcrypt(db):
    h = db.execute("SELECT password_hash FROM users WHERE login = 'director'").fetchone()[0]
    assert h.startswith("$2") and "Admin123" not in h


def test_pii_encrypted_at_rest(db):
    raw = db.execute("SELECT phone_enc, passport_enc FROM clients WHERE id = 5").fetchone()
    assert raw[0] is not None and b"+7" not in bytes(raw[0])
    phone = db.execute("SELECT fn_decrypt(phone_enc) FROM clients WHERE id = 5").fetchone()[0]
    assert phone.startswith("+7")


def test_pii_masked_for_trainer_decrypted_for_manager(api, tokens):
    t = api.get("/api/clients/5", headers=tokens["trainer"]).json()
    m = api.get("/api/clients/5", headers=tokens["club_admin"]).json()
    assert "*" in t["phone"] and t["passport"] == "**** ******"
    assert "*" not in m["phone"] and m["passport"]


def test_audit_log_excludes_secrets(db):
    n = db.execute("SELECT count(*) FROM audit_log WHERE new_data ? 'password_hash' OR new_data ? 'phone_enc'").fetchone()[0]
    assert n == 0


def _conn(user, pwd):
    return psycopg.connect(host="localhost", port=5433, dbname="fitlife", user=user, password=pwd, autocommit=True)


def test_db_role_readonly_cannot_read_tables():
    with _conn("fitlife_readonly", ENV["READONLY_DB_PASSWORD"]) as c:
        assert c.execute("SELECT count(*) FROM v_revenue_monthly").fetchone()[0] > 0
        with pytest.raises(psycopg.errors.InsufficientPrivilege):
            c.execute("SELECT * FROM clients LIMIT 1")


def test_db_role_app_cannot_tamper_audit():
    with _conn("fitlife_app", ENV["APP_DB_PASSWORD"]) as c:
        with pytest.raises(psycopg.errors.InsufficientPrivilege):
            c.execute("DELETE FROM audit_log")
        with pytest.raises(psycopg.errors.InsufficientPrivilege):
            c.execute("CREATE TABLE hack(id int)")


def test_security_headers(api):
    r = api.get("/")
    assert r.headers["x-frame-options"] == "DENY"
    assert "default-src 'self'" in r.headers["content-security-policy"]
