"""Функциональные тесты API: CRUD, поиск, фильтры, сортировка, бизнес-операции, отчёты."""
from datetime import date, timedelta

import pytest

ENTITIES = ["clients", "trainers", "halls", "activity_types", "membership_types", "memberships", "payments",
            "sessions", "bookings", "visits", "personal_trainings", "equipment", "users", "audit", "action_log"]


@pytest.mark.parametrize("entity", ENTITIES)
def test_list_every_registry(api, tokens, entity):
    r = api.get(f"/api/{entity}", headers=tokens["director"], params={"size": 5})
    assert r.status_code == 200, r.text
    body = r.json()
    assert body["total"] >= 1 and len(body["rows"]) <= 5


def test_search_filter_sort_pagination(api, tokens):
    r = api.get("/api/clients", headers=tokens["club_admin"],
                params={"q": "ов", "f_status": "ACTIVE", "sort": "-birth_date,full_name", "page": 2, "size": 10})
    assert r.status_code == 200
    rows = r.json()["rows"]
    assert all(row["status"] == "ACTIVE" for row in rows)
    dates = [row["birth_date"] for row in rows]
    assert dates == sorted(dates, reverse=True)


def test_period_filter(api, tokens):
    f = (date.today() - timedelta(days=30)).isoformat()
    r = api.get("/api/payments", headers=tokens["club_admin"], params={"date_from": f, "size": 100})
    assert r.status_code == 200
    assert all(row["paid_at"][:10] >= f for row in r.json()["rows"])


def test_crud_cycle_hall(api, tokens):
    h = tokens["director"]
    r = api.post("/api/halls", headers=h, json={"name": "Тестовый зал PyTest", "hall_type": "STUDIO", "capacity": 15})
    assert r.status_code == 201, r.text
    hid = r.json()["id"]
    assert api.get(f"/api/halls/{hid}", headers=h).json()["capacity"] == 15
    assert api.put(f"/api/halls/{hid}", headers=h, json={"capacity": 18}).status_code == 200
    assert api.get(f"/api/halls/{hid}", headers=h).json()["capacity"] == 18
    assert api.delete(f"/api/halls/{hid}", headers=h).status_code == 200
    assert api.get(f"/api/halls/{hid}", headers=h).status_code == 404


def test_create_with_empty_optional_fields_like_ui_form(api, tokens):
    """Форма интерфейса отправляет все поля, пустые — как null: должны примениться значения по умолчанию."""
    import random
    n = random.randint(10 ** 5, 10 ** 6)
    r = api.post("/api/clients", headers=tokens["club_admin"], json={
        "card_number": None, "last_name": "Формина", "first_name": "Ольга", "middle_name": None,
        "birth_date": "1994-03-12", "gender": "F", "phone": "+7 (915) 222-33-44", "passport": None,
        "email": f"form{n}@mail.ru", "status": None, "notes": None})
    assert r.status_code == 201, r.text
    c = api.get(f"/api/clients/{r.json()['id']}", headers=tokens["club_admin"]).json()
    assert c["status"] == "ACTIVE" and c["card_number"].startswith("FL")


def test_import_accepts_label_abbreviations(api, tokens):
    import random
    n = random.randint(10 ** 5, 10 ** 6)
    text = f"Фамилия;Имя;Дата рождения;Пол;Телефон;E-mail\nСокращёнова;Анна;01.01.1990;Ж;+7 (900) 123-45-67;abbr{n}@mail.ru\n"
    r = api.post("/api/clients/import", headers=tokens["club_admin"], files={"file": ("a.csv", text.encode(), "text/csv")})
    assert r.json()["valid"] == 1 and r.json()["preview"][0]["gender"] == "F"


def test_validation_errors_are_readable(api, tokens):
    r = api.post("/api/clients", headers=tokens["club_admin"], json={"last_name": "123", "gender": "X"})
    assert r.status_code == 422
    det = r.json()["error"]["details"]
    assert {"last_name", "gender", "birth_date", "phone"} <= set(det)


def test_unique_violation_message(api, tokens, new_client):
    email = api.get(f"/api/clients/{new_client}", headers=tokens["director"]).json()["email"]
    r = api.post("/api/clients", headers=tokens["club_admin"], json={
        "last_name": "Дубль", "first_name": "Клиент", "birth_date": "1990-01-01", "gender": "M",
        "phone": "+7 (900) 000-00-00", "email": email})
    assert r.status_code == 409
    assert "e-mail" in r.json()["error"]["message"]


def test_sell_checkin_checkout_flow(api, tokens, new_client):
    m = tokens["club_admin"]
    r = api.post("/api/memberships/sell", headers=m, json={"client_id": new_client, "membership_type_id": 7, "method": "CASH"})
    assert r.status_code == 201, r.text
    ms = r.json()
    assert ms["status"] == "ACTIVE" and ms["visits_left"] == 12
    pays = api.get("/api/payments", headers=m, params={"f_client_id": new_client}).json()["rows"]
    assert len(pays) == 1 and pays[0]["amount"] == ms["price_paid"]
    assert api.post("/api/visits/checkin", headers=m, json={"client_id": new_client}).status_code == 201
    again = api.post("/api/visits/checkin", headers=m, json={"client_id": new_client})
    assert again.status_code == 422 and again.json()["error"]["code"] == "FL051"
    assert api.post("/api/visits/checkout", headers=m, json={"client_id": new_client}).status_code == 200
    left = api.get(f"/api/memberships/{ms['id']}", headers=m).json()["visits_left"]
    assert left == 11


def test_checkin_without_membership_denied(api, tokens, new_client):
    r = api.post("/api/visits/checkin", headers=tokens["club_admin"], json={"client_id": new_client})
    assert r.status_code == 422 and r.json()["error"]["code"] == "FL052"


def test_freeze_membership(api, tokens, new_client):
    m = tokens["club_admin"]
    ms = api.post("/api/memberships/sell", headers=m, json={"client_id": new_client, "membership_type_id": 3}).json()
    r = api.post(f"/api/memberships/{ms['id']}/freeze", headers=m, json={"days": 5, "reason": "Командировка"})
    assert r.status_code == 200, r.text
    frozen = r.json()
    assert frozen["status"] == "FROZEN"
    assert frozen["end_date"] > ms["end_date"]
    over = api.post(f"/api/memberships/{ms['id']}/freeze", headers=m, json={"days": 50, "reason": "Слишком долго"})
    assert over.status_code == 422


def test_booking_rules(api, tokens, new_client):
    m = tokens["club_admin"]
    api.post("/api/memberships/sell", headers=m, json={"client_id": new_client, "membership_type_id": 2})
    s = api.get("/api/sessions", headers=m, params={"f_status": "PLANNED", "sort": "starts_at", "order": "asc",
                                                   "date_from": (date.today() + timedelta(days=2)).isoformat(),
                                                   "size": 50}).json()["rows"]
    sid = next(x["id"] for x in s if x["free_places"] > 0)
    r = api.post(f"/api/sessions/{sid}/book", headers=m, json={"client_id": new_client})
    assert r.status_code == 201
    dup = api.post(f"/api/sessions/{sid}/book", headers=m, json={"client_id": new_client})
    assert dup.json()["error"]["code"] == "FL044"
    bid = r.json()["booking_id"]
    assert api.post(f"/api/bookings/{bid}/cancel", headers=m).status_code == 200


def test_session_overlap_and_qualification(api, tokens):
    a = tokens["director"]
    day = (date.today() + timedelta(days=20)).isoformat()
    ok = api.post("/api/sessions", headers=a, json={"activity_type_id": 4, "trainer_id": 3, "hall_id": 2,
                                                    "starts_at": f"{day} 14:00", "capacity": 15})
    assert ok.status_code == 201, ok.text
    hall_busy = api.post("/api/sessions", headers=a, json={"activity_type_id": 1, "trainer_id": 1, "hall_id": 2,
                                                           "starts_at": f"{day} 14:30", "capacity": 10})
    assert hall_busy.status_code == 409 and hall_busy.json()["error"]["code"] == "OVERLAP"
    not_qualified = api.post("/api/sessions", headers=a, json={"activity_type_id": 8, "trainer_id": 1, "hall_id": 4,
                                                               "starts_at": f"{day} 16:00", "capacity": 10})
    assert not_qualified.json()["error"]["code"] == "FL004"
    too_big = api.post("/api/sessions", headers=a, json={"activity_type_id": 4, "trainer_id": 3, "hall_id": 2,
                                                         "starts_at": f"{day} 17:00", "capacity": 99})
    assert too_big.json()["error"]["code"] == "FL002"
    api.delete(f"/api/sessions/{ok.json()['id']}", headers=a)


@pytest.mark.parametrize("name", ["revenue", "revenue_methods", "sales", "trainer_load", "hall_load", "attendance",
                                  "expiring"])
def test_reports(api, tokens, name):
    r = api.get(f"/api/reports/{name}", headers=tokens["director"], params={"date_from": "2025-01-01"})
    assert r.status_code == 200
    assert "rows" in r.json()
    csv_r = api.get(f"/api/reports/{name}", headers=tokens["director"], params={"format": "csv"})
    assert csv_r.status_code == 200 and csv_r.text.startswith("﻿")


def test_dashboard(api, tokens):
    k = api.get("/api/reports/dashboard", headers=tokens["club_admin"]).json()
    assert k["active_memberships"] > 0 and k["revenue_month"] > 0


def test_export_csv(api, tokens):
    r = api.get("/api/memberships/export", headers=tokens["club_admin"], params={"f_status": "ACTIVE"})
    assert r.status_code == 200
    lines = r.text.strip().splitlines()
    assert lines[0].lstrip("﻿").startswith("№;Карта;Клиент")
    assert len(lines) > 10


def test_import_preview_and_commit(api, tokens):
    h = tokens["club_admin"]
    good = "Фамилия;Имя;Дата рождения;Пол;Телефон;E-mail\n" \
           "Импортов;Иван;01.02.1990;M;+7 (911) 111-22-33;imp1_{n}@mail.ru\n" \
           "Импортова;Анна;03.04.1992;Женский;+7 (911) 111-22-44;imp2_{n}@mail.ru\n"
    import random
    n = random.randint(1, 10 ** 6)
    good = good.replace("{n}", str(n))
    files = {"file": ("clients.csv", good.encode("utf-8"), "text/csv")}
    pre = api.post("/api/clients/import", headers=h, files=files, params={"commit": "false"}).json()
    assert pre["valid"] == 2 and not pre["errors"] and not pre["committed"]
    files = {"file": ("clients.csv", good.encode("utf-8"), "text/csv")}
    done = api.post("/api/clients/import", headers=h, files=files, params={"commit": "true"}).json()
    assert done["committed"] and done["inserted"] == 2


def test_import_is_atomic(api, tokens):
    h = tokens["director"]
    before = api.get("/api/halls", headers=h).json()["total"]
    # вторая строка дублирует название первой — БД отклонит, весь импорт откатывается
    csv_text = "name;hall_type;capacity\nАтомарный зал;STUDIO;10\nАтомарный зал;STUDIO;12\n"
    r = api.post("/api/halls/import", headers=h, params={"commit": "true"},
                 files={"file": ("h.csv", csv_text.encode(), "text/csv")})
    assert r.status_code == 409 and r.json()["error"]["code"] == "IMPORT_ROLLED_BACK"
    assert r.json()["error"]["details"]["row"] == 3
    assert api.get("/api/halls", headers=h).json()["total"] == before


def test_import_reports_row_errors(api, tokens):
    bad = "Фамилия;Имя;Дата рождения;Пол;Телефон\nОк;Ок;01.01.1990;M;+7 (900) 111-11-11\n;Без фамилии;99.99.1990;Z;123\n"
    r = api.post("/api/clients/import", headers=tokens["club_admin"], files={"file": ("c.csv", bad.encode(), "text/csv")})
    errs = r.json()["errors"]
    assert {e["row"] for e in errs} == {3}
    assert {"last_name", "birth_date", "gender", "phone"} <= {e["field"] for e in errs}


def test_user_settings_persist_on_server(api, tokens):
    h = tokens["trainer"]
    assert api.put("/api/me/settings", headers=h, json={"theme": "dark", "page_size": 50,
                                                        "date_format": "YYYY-MM-DD"}).status_code == 200
    st = api.get("/api/me", headers=h).json()["settings"]
    assert st["theme"] == "dark" and st["page_size"] == 50 and st["date_format"] == "YYYY-MM-DD"
    api.put("/api/me/settings", headers=h, json={"theme": "light", "page_size": 20, "date_format": "DD.MM.YYYY"})


def test_saved_filters(api, tokens):
    h = tokens["club_admin"]
    r = api.post("/api/me/filters", headers=h, json={"section": "clients", "name": "PyTest", "params": {"q": "ов"}})
    fid = r.json()["id"]
    assert any(f["id"] == fid for f in api.get("/api/me/filters", headers=h, params={"section": "clients"}).json())
    assert api.delete(f"/api/me/filters/{fid}", headers=h).status_code == 200


def test_client_cabinet_and_self_booking(api, tokens):
    c = tokens["client"]
    cab = api.get("/api/me/cabinet", headers=c).json()
    assert cab["profile"]["card_number"] == "FL100001"
    s = api.get("/api/sessions", headers=c, params={"f_status": "PLANNED", "date_from": (date.today() + timedelta(days=3)).isoformat(),
                                                   "size": 100}).json()["rows"]
    booked = {b["session_id"] for b in cab["bookings"]}
    sid = next(x["id"] for x in s if x["free_places"] > 0 and x["id"] not in booked)
    r = api.post(f"/api/sessions/{sid}/book", headers=c)
    assert r.status_code == 201, r.text
    assert api.post(f"/api/bookings/{r.json()['booking_id']}/cancel", headers=c).status_code == 200


def test_audit_history_written(api, tokens, new_client):
    h = tokens["director"]
    api.put(f"/api/clients/{new_client}", headers=tokens["club_admin"], json={"notes": "изменено тестом"})
    hist = api.get(f"/api/clients/{new_client}/history", headers=h).json()
    assert hist[0]["operation"] == "UPDATE" and hist[0]["changed_by"] == "club_admin"
    assert hist[0]["new_data"]["notes"] == "изменено тестом" and hist[0]["old_data"]["notes"] is None
    assert "phone_enc" not in hist[0]["new_data"]


def test_openapi_spec(api):
    spec = api.get("/api/openapi.json").json()
    assert spec["info"]["title"] == "FitLife API"
    assert "/api/memberships/sell" in spec["paths"]
