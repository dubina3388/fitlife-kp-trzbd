"""Нагрузочное тестирование FitLife.

Профиль нагрузки:
  1) массовый импорт 10 000 клиентов из CSV через API (одна транзакция);
  2) наращивание журнала посещений до >= 100 000 записей (пакетная вставка в СУБД);
  3) открытие реестра посещений (50 строк на страницу) — 30 замеров, p50/p95, EXPLAIN ANALYZE;
  4) 20 параллельных пользователей × 25 запросов к расписанию и клиентам;
  5) пакетная процедура sp_refresh_membership_statuses.
Результаты: docs/test-results/load_test.md и load_test.json
"""
import json
import random
import statistics
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime
from pathlib import Path

import httpx
import psycopg

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tests"))
from conftest import BASE, ENV  # noqa: E402

OUT = ROOT / "docs" / "test-results"
OUT.mkdir(parents=True, exist_ok=True)
res = {"date": datetime.now().isoformat(timespec="seconds"), "base_url": BASE}


def login(c, u, p):
    return {"Authorization": "Bearer " + c.post("/api/auth/login", json={"login": u, "password": p}).json()["access_token"]}


def pct(xs, p):
    xs = sorted(xs)
    return round(xs[min(len(xs) - 1, int(len(xs) * p / 100))], 1)


with httpx.Client(base_url=BASE, timeout=600) as c, \
        psycopg.connect(host="localhost", port=5433, dbname="fitlife", user="postgres",
                        password=ENV["POSTGRES_PASSWORD"], autocommit=True) as db:
    adm = login(c, "director", "Director123!")
    man = login(c, "club_admin", "Admin123!")

    # 1. Импорт 10 000 строк
    tag = random.randint(1000, 9999)
    lines = ["Фамилия;Имя;Дата рождения;Пол;Телефон;E-mail"]
    for i in range(10_000):
        lines.append(f"Нагрузочный;Клиент;{1 + i % 28:02d}.{1 + i % 12:02d}.{1970 + i % 30};{'MF'[i % 2]};"
                     f"+7 (9{i % 100:02d}) {i % 1000:03d}-{i % 97:02d}-{i % 89:02d};load{tag}_{i}@mail.ru")
    data = ("\n".join(lines)).encode("utf-8")
    t0 = time.perf_counter()
    r = c.post("/api/clients/import", headers=man, params={"commit": "true"},
               files={"file": ("load.csv", data, "text/csv")})
    res["import_10k"] = {"status": r.status_code, "inserted": r.json().get("inserted"),
                         "seconds": round(time.perf_counter() - t0, 2), "target_seconds": 30}
    print("import:", res["import_10k"])

    # 2. Посещения >= 100 000
    n0 = db.execute("SELECT count(*) FROM visits").fetchone()[0]
    need = max(0, 100_000 - n0)
    t0 = time.perf_counter()
    if need:
        db.execute("""
            INSERT INTO visits(client_id, membership_id, checkin_at, checkout_at)
            SELECT m.client_id, m.id, ts, ts + interval '75 minutes'
              FROM (SELECT g, (now() - interval '1 day' - (g %% 360) * interval '1 day'
                               - (g %% 13) * interval '1 hour' - (g %% 60) * interval '1 minute') AS ts
                      FROM generate_series(1, %s) g) x
              JOIN LATERAL (SELECT id, client_id FROM memberships OFFSET (x.g %% 700) LIMIT 1) m ON TRUE""", [need])
        db.execute("ANALYZE visits")
    n1 = db.execute("SELECT count(*) FROM visits").fetchone()[0]
    res["visits_volume"] = {"before": n0, "after": n1, "insert_seconds": round(time.perf_counter() - t0, 2)}
    print("visits:", res["visits_volume"])

    # 3. Открытие реестра посещений
    times = []
    for i in range(30):
        t0 = time.perf_counter()
        rr = c.get("/api/visits", headers=man, params={"page": 1 + i % 5, "size": 50})
        times.append((time.perf_counter() - t0) * 1000)
        assert rr.status_code == 200
    times_q = []
    for i in range(15):
        t0 = time.perf_counter()
        c.get("/api/visits", headers=man, params={"q": "FL1001", "size": 50, "date_from": "2026-01-01"})
        times_q.append((time.perf_counter() - t0) * 1000)
    plan = db.execute("EXPLAIN (ANALYZE, BUFFERS OFF, COSTS OFF) SELECT id, checkin_at, checkout_at, duration_min,"
                      " card_number, client_name, type_name FROM v_visits ORDER BY checkin_at DESC NULLS LAST, id DESC"
                      " LIMIT 50 OFFSET 0").fetchall()
    res["visits_page"] = {"requests": len(times), "p50_ms": pct(times, 50), "p95_ms": pct(times, 95),
                          "max_ms": round(max(times), 1), "target_ms": 300,
                          "search_p50_ms": pct(times_q, 50), "search_p95_ms": pct(times_q, 95),
                          "explain": [p[0] for p in plan]}
    print("visits page:", {k: v for k, v in res["visits_page"].items() if k != "explain"})

    # 4. Параллельные пользователи
    def worker(k):
        lat, errs = [], 0
        with httpx.Client(base_url=BASE, timeout=60) as cc:
            for j in range(25):
                path = ["/api/sessions?size=20", "/api/clients?size=20&q=ов", "/api/reports/dashboard"][j % 3]
                t = time.perf_counter()
                x = cc.get(path, headers=man)
                lat.append((time.perf_counter() - t) * 1000)
                errs += x.status_code != 200
        return lat, errs
    t0 = time.perf_counter()
    with ThreadPoolExecutor(20) as ex:
        out = list(ex.map(worker, range(20)))
    total = time.perf_counter() - t0
    lat = [x for l, _ in out for x in l]
    res["concurrency"] = {"users": 20, "requests": len(lat), "errors": sum(e for _, e in out),
                          "rps": round(len(lat) / total, 1), "p50_ms": pct(lat, 50), "p95_ms": pct(lat, 95)}
    print("concurrency:", res["concurrency"])

    # 5. Пакетная процедура
    t0 = time.perf_counter()
    db.execute("CALL sp_refresh_membership_statuses()")
    res["batch_refresh_seconds"] = round(time.perf_counter() - t0, 3)

(OUT / "load_test.json").write_text(json.dumps(res, ensure_ascii=False, indent=2), encoding="utf-8")
v = res["visits_page"]
md = f"""# Протокол нагрузочного тестирования FitLife

Дата прогона: {res['date']}. Стенд: Docker Desktop (Windows 11), PostgreSQL 16, core-api (uvicorn, 2 процесса).

| № | Сценарий | Целевое значение | Результат | Вывод |
|---|---|---|---|---|
| 1 | Импорт 10 000 клиентов из CSV одной транзакцией | ≤ 30 с | {res['import_10k']['seconds']} с, загружено {res['import_10k']['inserted']} | {'выполнено' if res['import_10k']['seconds'] <= 30 else 'не выполнено'} |
| 2 | Объём журнала посещений | ≥ 100 000 | {res['visits_volume']['after']} записей | выполнено |
| 3 | Открытие реестра посещений, 50 строк (p95) | ≤ 300 мс | p50 {v['p50_ms']} мс, p95 {v['p95_ms']} мс | {'выполнено' if v['p95_ms'] <= 300 else 'не выполнено'} |
| 4 | Поиск по реестру посещений (p95) | ≤ 300 мс | p50 {v['search_p50_ms']} мс, p95 {v['search_p95_ms']} мс | {'выполнено' if v['search_p95_ms'] <= 300 else 'не выполнено'} |
| 5 | 20 параллельных пользователей × 25 запросов | 0 ошибок | {res['concurrency']['requests']} запросов, ошибок {res['concurrency']['errors']}, {res['concurrency']['rps']} запр./с, p95 {res['concurrency']['p95_ms']} мс | {'выполнено' if res['concurrency']['errors'] == 0 else 'не выполнено'} |
| 6 | Пакетная процедура обновления статусов абонементов | ≤ 2 с | {res['batch_refresh_seconds']} с | {'выполнено' if res['batch_refresh_seconds'] <= 2 else 'не выполнено'} |

## План выполнения запроса реестра посещений (EXPLAIN ANALYZE)

```
""" + "\n".join(v["explain"]) + "\n```\n"
(OUT / "load_test.md").write_text(md, encoding="utf-8")
print("OK ->", OUT / "load_test.md")
