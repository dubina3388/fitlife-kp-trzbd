"""Общие фикстуры: адрес API, токены ролей, прямое подключение к СУБД."""
import os
from pathlib import Path

import httpx
import psycopg
import pytest

ROOT = Path(__file__).resolve().parents[1]
BASE = os.getenv("FITLIFE_URL", "http://localhost:8080")
CREDS = {"director": "Director123!", "club_admin": "Admin123!", "accountant": "Account123!",
         "trainer": "Trainer123!", "client": "Client123!"}


def _env():
    env = {}
    p = ROOT / ".env"
    if p.exists():
        for line in p.read_text(encoding="utf-8").splitlines():
            if "=" in line and not line.startswith("#"):
                k, v = line.split("=", 1)
                env[k.strip()] = v.strip()
    env.update({k: v for k, v in os.environ.items() if k in ("POSTGRES_PASSWORD", "FITLIFE_ENC_KEY")})
    return env


ENV = _env()


@pytest.fixture(scope="session")
def api():
    with httpx.Client(base_url=BASE, timeout=120) as c:
        yield c


@pytest.fixture(scope="session")
def tokens(api):
    out = {}
    for role, pwd in CREDS.items():
        r = api.post("/api/auth/login", json={"login": role, "password": pwd})
        assert r.status_code == 200, r.text
        out[role] = {"Authorization": "Bearer " + r.json()["access_token"]}
    return out


@pytest.fixture(scope="session")
def db():
    conn = psycopg.connect(host=os.getenv("PGHOST", "localhost"), port=int(os.getenv("PGPORT", "5433")),
                           dbname="fitlife", user="postgres", password=ENV.get("POSTGRES_PASSWORD", ""),
                           autocommit=True)
    conn.execute("SELECT set_config('fitlife.enc_key', %s, false)", [ENV.get("FITLIFE_ENC_KEY", "")])
    conn.execute("SELECT set_config('fitlife.user', 'pytest', false)")
    yield conn
    conn.close()


@pytest.fixture()
def new_client(api, tokens):
    """Создаёт уникального клиента через API и возвращает его id."""
    import random
    n = random.randint(100000, 999999)
    r = api.post("/api/clients", headers=tokens["club_admin"], json={
        "last_name": "Тестовый", "first_name": "Клиент", "birth_date": "1995-05-05", "gender": "F",
        "phone": f"+7 (916) {n % 1000:03d}-{n % 100:02d}-11", "email": f"pytest{n}@mail.ru"})
    assert r.status_code == 201, r.text
    return r.json()["id"]
