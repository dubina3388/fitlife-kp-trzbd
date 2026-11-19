"""Пулы соединений с PostgreSQL и контекст транзакции с атрибутами пользователя для аудита."""
from contextlib import contextmanager

from psycopg.rows import dict_row
from psycopg_pool import ConnectionPool

from .config import settings

app_pool = ConnectionPool(settings.dsn(), min_size=2, max_size=10, open=False,
                          kwargs={"row_factory": dict_row, "autocommit": False})
ro_pool = ConnectionPool(settings.dsn(readonly=True), min_size=1, max_size=4, open=False,
                         kwargs={"row_factory": dict_row, "autocommit": False})


def open_pools():
    app_pool.open(wait=True, timeout=60)
    ro_pool.open(wait=True, timeout=60)


def close_pools():
    app_pool.close()
    ro_pool.close()


@contextmanager
def tx(user: str = "anonymous", ip: str | None = None, readonly: bool = False):
    """Транзакция: при исключении — полный откат, иначе фиксация.

    В рамках транзакции выставляются переменные сеанса, которые читают триггеры аудита
    (fitlife.user, fitlife.ip) и функции шифрования (fitlife.enc_key, только для прикладной роли).
    """
    pool = ro_pool if readonly else app_pool
    with pool.connection() as conn:
        with conn.transaction():
            with conn.cursor() as cur:
                if readonly:
                    cur.execute("SET TRANSACTION READ ONLY")
                else:
                    cur.execute(
                        "SELECT set_config('fitlife.user', %s, true), set_config('fitlife.ip', %s, true),"
                        " set_config('fitlife.enc_key', %s, true)",
                        (user, ip or "", settings.enc_key),
                    )
                yield cur
