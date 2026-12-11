"""Описание реестров (сущностей): поля, проверки, поиск, сортировка, фильтры.

Конфигурация используется общим CRUD, импортом/экспортом CSV и генерацией форм в клиенте (/api/meta).
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field
from datetime import date, datetime
from decimal import Decimal, InvalidOperation

from .errors import ApiError


@dataclass
class F:
    name: str
    label: str
    type: str = "str"          # str text int num date datetime bool enum ref password secret
    required: bool = False
    max: int | None = None
    min_val: float | None = None
    max_val: float | None = None
    choices: dict | None = None
    ref: str | None = None      # сущность-справочник для type=ref
    pattern: str | None = None
    pattern_msg: str | None = None
    editable: bool = True       # можно задавать через API
    in_form: bool = True
    column: str | None = None   # столбец таблицы (по умолчанию name)


@dataclass
class Entity:
    name: str
    label: str
    table: str
    view: str
    fields: list[F]
    columns: list[tuple[str, str]]               # столбцы списка (столбец представления, подпись)
    search: list[str] = field(default_factory=list)
    filters: dict[str, str] = field(default_factory=dict)   # столбец представления -> подпись
    date_field: str | None = None
    default_sort: str = "id"
    default_order: str = "desc"
    importable: bool = False
    creatable: bool = True
    title_expr: str = "id::text"                  # подпись для выпадающих списков

    def field(self, name: str) -> F | None:
        return next((f for f in self.fields if f.name == name), None)

    @property
    def sortable(self) -> set[str]:
        return {c for c, _ in self.columns}


STATUS_CLIENT = {"ACTIVE": "Активен", "BLOCKED": "Заблокирован"}
STATUS_MEMB = {"ACTIVE": "Активен", "FROZEN": "Заморожен", "EXPIRED": "Истёк", "CANCELLED": "Отменён"}
STATUS_SESSION = {"PLANNED": "Запланировано", "DONE": "Проведено", "CANCELLED": "Отменено"}
STATUS_BOOKING = {"BOOKED": "Записан", "CANCELLED": "Отменена"}
STATUS_PAY = {"PAID": "Оплачен", "REFUNDED": "Возвращён"}
METHODS = {"CASH": "Наличные", "CARD": "Карта", "ONLINE": "Онлайн"}
HALL_TYPES = {"GYM": "Тренажёрный", "STUDIO": "Студия", "POOL": "Бассейн", "MARTIAL": "Единоборства"}
EQUIP_STATUS = {"OK": "Исправно", "REPAIR": "В ремонте", "DECOMMISSIONED": "Списано"}
GENDER = {"M": "Мужской", "F": "Женский"}
ROLES = {"director": "Управляющий", "club_admin": "Администратор клуба", "accountant": "Бухгалтер",
         "trainer": "Тренер", "client": "Клиент"}
NAME_RE = r"^[A-Za-zА-Яа-яЁё\- ]{1,60}$"
NAME_MSG = "допустимы только буквы, пробел и дефис"

ENTITIES: dict[str, Entity] = {}


def reg(e: Entity):
    ENTITIES[e.name] = e


reg(Entity(
    "clients", "Клиенты", "clients", "v_clients",
    fields=[
        F("card_number", "Номер карты", pattern=r"^FL\d{6}$", pattern_msg="формат FL000000 (пусто — автоматически)"),
        F("last_name", "Фамилия", required=True, max=60, pattern=NAME_RE, pattern_msg=NAME_MSG),
        F("first_name", "Имя", required=True, max=60, pattern=NAME_RE, pattern_msg=NAME_MSG),
        F("middle_name", "Отчество", max=60, pattern=r"^[A-Za-zА-Яа-яЁё\- ]{0,60}$", pattern_msg=NAME_MSG),
        F("birth_date", "Дата рождения", "date", required=True),
        F("gender", "Пол", "enum", required=True, choices=GENDER),
        F("phone", "Телефон", "secret", required=True, pattern=r"^\+?[78][\d\-\s()]{10,16}$",
          pattern_msg="формат +7 (999) 123-45-67"),
        F("passport", "Паспорт (серия номер)", "secret", pattern=r"^\d{4}\s?\d{6}$", pattern_msg="формат 4510 123456"),
        F("email", "E-mail", max=120, pattern=r"^[^@\s]+@[^@\s]+\.[^@\s]+$", pattern_msg="некорректный e-mail"),
        F("status", "Статус", "enum", choices=STATUS_CLIENT),
        F("notes", "Примечание", "text", max=1000),
    ],
    columns=[("card_number", "Карта"), ("full_name", "ФИО"), ("birth_date", "Дата рожд."),
             ("phone_mask", "Телефон"), ("email", "E-mail"), ("active_membership", "Абонемент"),
             ("active_until", "Действует до"), ("status", "Статус"), ("registered_at", "Регистрация")],
    search=["full_name", "card_number", "email"],
    filters={"status": "Статус", "gender": "Пол"},
    date_field="registered_at", default_sort="id", importable=True,
    title_expr="card_number || ' — ' || last_name || ' ' || first_name",
))

reg(Entity(
    "trainers", "Тренеры", "trainers", "v_trainers",
    fields=[
        F("last_name", "Фамилия", required=True, max=60, pattern=NAME_RE, pattern_msg=NAME_MSG),
        F("first_name", "Имя", required=True, max=60, pattern=NAME_RE, pattern_msg=NAME_MSG),
        F("middle_name", "Отчество", max=60),
        F("specialization", "Специализация", required=True, max=100),
        F("hire_date", "Дата приёма", "date", required=True),
        F("hourly_rate", "Ставка, ₽/ч", "num", required=True, min_val=1, max_val=100000),
        F("phone", "Телефон", "secret", pattern=r"^\+?[78][\d\-\s()]{10,16}$", pattern_msg="формат +7 (999) 123-45-67"),
        F("is_active", "Работает", "bool"),
        F("user_id", "Учётная запись", "ref", ref="users"),
    ],
    columns=[("full_name", "ФИО"), ("specialization", "Специализация"), ("activities", "Направления"),
             ("hire_date", "Принят"), ("hourly_rate", "Ставка"), ("phone_mask", "Телефон"), ("is_active", "Работает")],
    search=["full_name", "specialization", "activities"], filters={"is_active": "Работает"},
    default_sort="full_name", default_order="asc", importable=True,
    title_expr="last_name || ' ' || first_name",
))

reg(Entity(
    "halls", "Залы", "halls", "halls",
    fields=[F("name", "Название", required=True, max=60),
            F("hall_type", "Тип", "enum", required=True, choices=HALL_TYPES),
            F("capacity", "Вместимость", "int", required=True, min_val=1, max_val=200)],
    columns=[("id", "№"), ("name", "Название"), ("hall_type", "Тип"), ("capacity", "Вместимость")],
    search=["name"], filters={"hall_type": "Тип"}, default_sort="id", default_order="asc",
    importable=True, title_expr="name",
))

reg(Entity(
    "activity_types", "Виды занятий", "activity_types", "activity_types",
    fields=[F("name", "Название", required=True, max=60),
            F("description", "Описание", "text", max=500),
            F("hall_type", "Тип зала", "enum", required=True, choices=HALL_TYPES),
            F("duration_min", "Длительность, мин", "int", required=True, min_val=15, max_val=180),
            F("intensity", "Интенсивность (1–5)", "int", required=True, min_val=1, max_val=5)],
    columns=[("name", "Название"), ("hall_type", "Тип зала"), ("duration_min", "Мин"),
             ("intensity", "Интенсивность"), ("description", "Описание")],
    search=["name", "description"], filters={"hall_type": "Тип зала", "intensity": "Интенсивность"},
    default_sort="name", default_order="asc", importable=True, title_expr="name",
))

reg(Entity(
    "membership_types", "Тарифы", "membership_types", "membership_types",
    fields=[F("name", "Название", required=True, max=80),
            F("duration_days", "Срок, дней", "int", required=True, min_val=1, max_val=730),
            F("visits_limit", "Лимит посещений (пусто — безлимит)", "int", min_val=1, max_val=1000),
            F("price", "Цена, ₽", "num", required=True, min_val=1, max_val=1000000),
            F("freeze_days", "Дней заморозки", "int", min_val=0, max_val=90),
            F("includes_pool", "Бассейн включён", "bool"),
            F("is_active", "В продаже", "bool"),
            F("description", "Описание", "text", max=500)],
    columns=[("name", "Название"), ("duration_days", "Дней"), ("visits_limit", "Посещений"),
             ("price", "Цена"), ("freeze_days", "Заморозка"), ("includes_pool", "Бассейн"), ("is_active", "В продаже")],
    search=["name", "description"], filters={"is_active": "В продаже", "includes_pool": "Бассейн"},
    default_sort="price", default_order="asc", importable=True, title_expr="name || ' — ' || price || ' ₽'",
))

reg(Entity(
    "memberships", "Абонементы", "memberships", "v_memberships",
    fields=[F("status", "Статус", "enum", choices=STATUS_MEMB),
            F("visits_left", "Осталось посещений", "int", min_val=0, max_val=1000)],
    columns=[("id", "№"), ("card_number", "Карта"), ("client_name", "Клиент"), ("type_name", "Тариф"),
             ("start_date", "Начало"), ("end_date", "Окончание"), ("visits_left", "Осталось"),
             ("status", "Статус"), ("price_paid", "Цена"), ("freeze_days_left", "Заморозка, дн."),
             ("sold_by_login", "Продал")],
    search=["client_name", "card_number", "type_name"],
    filters={"status": "Статус", "membership_type_id": "Тариф", "client_id": "Клиент"},
    date_field="start_date", creatable=False,
    title_expr="'№' || id || ' ' || status",
))

reg(Entity(
    "payments", "Оплаты", "payments", "v_payments",
    fields=[],
    columns=[("id", "№"), ("paid_at", "Дата"), ("card_number", "Карта"), ("client_name", "Клиент"),
             ("amount", "Сумма"), ("method", "Способ"), ("status", "Статус"), ("operator_login", "Оператор"),
             ("comment", "Назначение")],
    search=["client_name", "card_number", "comment"],
    filters={"status": "Статус", "method": "Способ", "client_id": "Клиент"},
    date_field="paid_at", default_sort="paid_at", creatable=False,
))

reg(Entity(
    "sessions", "Расписание", "group_sessions", "v_schedule",
    fields=[F("activity_type_id", "Вид занятия", "ref", required=True, ref="activity_types"),
            F("trainer_id", "Тренер", "ref", required=True, ref="trainers"),
            F("hall_id", "Зал", "ref", required=True, ref="halls"),
            F("starts_at", "Начало", "datetime", required=True),
            F("capacity", "Мест", "int", required=True, min_val=1, max_val=200),
            F("description", "Программа занятия", "text", max=500),
            F("materials_url", "Видеоряд (ссылка)", pattern=r"^https?://.+$",
              pattern_msg="ссылка http(s)://…"),
            F("status", "Статус", "enum", choices=STATUS_SESSION)],
    columns=[("starts_at", "Начало"), ("activity_name", "Занятие"), ("trainer_name", "Тренер"),
             ("hall_name", "Зал"), ("capacity", "Мест"), ("booked", "Записано"), ("free_places", "Свободно"),
             ("load_pct", "Загрузка, %"), ("equipment_list", "Оборудование"), ("status", "Статус")],
    search=["activity_name", "trainer_name", "hall_name"],
    filters={"status": "Статус", "hall_id": "Зал", "trainer_id": "Тренер", "activity_type_id": "Занятие"},
    date_field="starts_at", default_sort="starts_at", default_order="asc",
    title_expr="to_char(starts_at, 'DD.MM HH24:MI') || ' ' || id",
))

reg(Entity(
    "bookings", "Записи на занятия", "bookings", "v_bookings",
    fields=[F("status", "Статус", "enum", required=True, choices=STATUS_BOOKING)],
    columns=[("starts_at", "Занятие"), ("activity_name", "Вид"), ("hall_name", "Зал"), ("trainer_name", "Тренер"),
             ("card_number", "Карта"), ("client_name", "Клиент"), ("status", "Статус"), ("created_at", "Записан")],
    search=["client_name", "card_number", "activity_name"],
    filters={"status": "Статус", "session_id": "Занятие", "client_id": "Клиент"},
    date_field="starts_at", default_sort="starts_at", creatable=False,
))

reg(Entity(
    "visits", "Посещения", "visits", "v_visits",
    fields=[],
    columns=[("id", "№"), ("checkin_at", "Вход"), ("checkout_at", "Выход"), ("duration_min", "Мин"),
             ("card_number", "Карта"), ("client_name", "Клиент"), ("type_name", "Абонемент")],
    search=["client_name", "card_number"], filters={"client_id": "Клиент"},
    date_field="checkin_at", default_sort="checkin_at", creatable=False,
))

reg(Entity(
    "personal_trainings", "Персональные тренировки", "personal_trainings", "v_personal_trainings",
    fields=[F("client_id", "Клиент", "ref", required=True, ref="clients"),
            F("trainer_id", "Тренер", "ref", required=True, ref="trainers"),
            F("starts_at", "Начало", "datetime", required=True),
            F("duration_min", "Длительность, мин", "int", required=True, min_val=30, max_val=180),
            F("price", "Стоимость, ₽", "num", required=True, min_val=1, max_val=100000),
            F("status", "Статус", "enum", choices=STATUS_SESSION)],
    columns=[("starts_at", "Начало"), ("client_name", "Клиент"), ("trainer_name", "Тренер"),
             ("duration_min", "Мин"), ("price", "Стоимость"), ("status", "Статус")],
    search=["client_name", "trainer_name"], filters={"status": "Статус", "trainer_id": "Тренер"},
    date_field="starts_at", default_sort="starts_at",
))

reg(Entity(
    "equipment", "Оборудование (ОС)", "equipment", "v_equipment",
    fields=[F("hall_id", "Зал закрепления", "ref", required=True, ref="halls"),
            F("name", "Наименование", required=True, max=100),
            F("inv_number", "Инв. номер", required=True, pattern=r"^INV-\d{5}$", pattern_msg="формат INV-00001"),
            F("status", "Состояние", "enum", required=True, choices=EQUIP_STATUS),
            F("purchase_date", "Ввод в эксплуатацию", "date", required=True),
            F("cost", "Первоначальная стоимость, ₽", "num", required=True, min_val=1, max_val=100000000),
            F("useful_life_months", "Срок полезного использования, мес", "int", required=True,
              min_val=12, max_val=360),
            F("last_service_date", "Последнее ТО", "date")],
    columns=[("inv_number", "Инв. №"), ("name", "Наименование"), ("hall_name", "Зал"), ("status", "Состояние"),
             ("cost", "Стоимость"), ("monthly_depreciation", "Амортизация/мес"),
             ("residual_value", "Остаточная стоимость"), ("last_service_date", "ТО"), ("service_due", "Нужно ТО")],
    search=["name", "inv_number", "hall_name"], filters={"status": "Состояние", "hall_id": "Зал"},
    default_sort="inv_number", default_order="asc", importable=True,
    title_expr="name || ' (' || inv_number || ')'",
))

reg(Entity(
    "users", "Пользователи", "users", "v_users",
    fields=[F("login", "Логин", required=True, pattern=r"^[A-Za-z0-9_.]{3,50}$", pattern_msg="латиница, цифры, _ и ."),
            F("password", "Пароль", "password"),
            F("role_code", "Роль", "enum", required=True, choices=ROLES),
            F("is_active", "Активен", "bool")],
    columns=[("login", "Логин"), ("role_name", "Роль"), ("is_active", "Активен"), ("last_login", "Последний вход"),
             ("failed_attempts", "Неудачных входов"), ("created_at", "Создан")],
    search=["login"], filters={"role_code": "Роль", "is_active": "Активен"},
    default_sort="id", default_order="asc", title_expr="login",
))

reg(Entity(
    "audit", "Журнал аудита", "audit_log", "audit_log",
    fields=[],
    columns=[("changed_at", "Когда"), ("changed_by", "Кто"), ("client_ip", "IP"), ("table_name", "Таблица"),
             ("operation", "Операция"), ("row_pk", "Запись"), ("old_data", "Было"), ("new_data", "Стало")],
    search=["changed_by", "table_name", "row_pk"], filters={"table_name": "Таблица", "operation": "Операция"},
    date_field="changed_at", default_sort="changed_at", creatable=False,
))

reg(Entity(
    "action_log", "Журнал действий", "action_log", "action_log",
    fields=[],
    columns=[("created_at", "Когда"), ("user_login", "Пользователь"), ("role_code", "Роль"), ("method", "Метод"),
             ("path", "Адрес"), ("status", "Код"), ("duration_ms", "мс"), ("level", "Уровень"),
             ("client_ip", "IP"), ("message", "Сообщение")],
    search=["user_login", "path", "message"], filters={"level": "Уровень", "status": "Код"},
    date_field="created_at", default_sort="created_at", creatable=False,
))


# ===== Проверка и приведение значений =====
def _coerce(f: F, v):
    if v is None or (isinstance(v, str) and v.strip() == ""):
        return None
    if f.type in ("str", "text", "password", "secret", "enum"):
        v = str(v).strip()
        if f.max and len(v) > f.max:
            raise ValueError(f"не длиннее {f.max} символов")
        if f.type == "enum" and v not in (f.choices or {}):
            # допускаем подпись вместо кода (удобно для импорта)
            rev = {str(lbl).lower(): k for k, lbl in (f.choices or {}).items()}
            pref = [k for lbl, k in rev.items() if v and lbl.startswith(v.lower())]
            if v.lower() in rev:
                v = rev[v.lower()]
            elif len(set(pref)) == 1:   # однозначное сокращение подписи: «Ж» -> F
                v = pref[0]
            else:
                raise ValueError("допустимые значения: " + ", ".join(f.choices))
        if f.pattern and not re.match(f.pattern, v):
            raise ValueError(f.pattern_msg or "неверный формат")
        return v
    if f.type in ("int", "ref"):
        try:
            v = int(str(v).strip())
        except ValueError:
            raise ValueError("ожидается целое число")
    elif f.type == "num":
        try:
            v = Decimal(str(v).replace(",", ".").replace(" ", ""))
        except InvalidOperation:
            raise ValueError("ожидается число")
    elif f.type == "bool":
        if isinstance(v, bool):
            return v
        s = str(v).strip().lower()
        if s in ("1", "true", "да", "yes", "y", "on"):
            return True
        if s in ("0", "false", "нет", "no", "n", "off"):
            return False
        raise ValueError("ожидается да/нет")
    elif f.type == "date":
        s = str(v).strip()
        for fmt in ("%Y-%m-%d", "%d.%m.%Y"):
            try:
                return datetime.strptime(s, fmt).date()
            except ValueError:
                pass
        raise ValueError("дата в формате ДД.ММ.ГГГГ или ГГГГ-ММ-ДД")
    elif f.type == "datetime":
        s = str(v).strip().replace("T", " ")
        for fmt in ("%Y-%m-%d %H:%M:%S", "%Y-%m-%d %H:%M", "%d.%m.%Y %H:%M"):
            try:
                return datetime.strptime(s[:19] if fmt.endswith("%S") else s[:16], fmt)
            except ValueError:
                pass
        raise ValueError("дата и время в формате ДД.ММ.ГГГГ ЧЧ:ММ")
    if f.min_val is not None and v < f.min_val:
        raise ValueError(f"не меньше {f.min_val:g}")
    if f.max_val is not None and v > f.max_val:
        raise ValueError(f"не больше {f.max_val:g}")
    return v


def validate(entity: Entity, data: dict, partial: bool = False) -> dict:
    """Проверяет входные данные. Возвращает очищенный словарь или выбрасывает ApiError 422 со списком ошибок."""
    out, errors = {}, {}
    unknown = set(data) - {f.name for f in entity.fields}
    for k in unknown:
        errors[k] = "неизвестное поле"
    for f in entity.fields:
        if not f.editable:
            continue
        if f.name not in data:
            if f.required and not partial and not (entity.name == "clients" and f.name == "card_number"):
                errors[f.name] = "обязательное поле"
            continue
        try:
            v = _coerce(f, data[f.name])
        except ValueError as e:
            errors[f.name] = str(e)
            continue
        if v is None and f.required:
            errors[f.name] = "обязательное поле"
            continue
        out[f.name] = v
    if errors:
        raise ApiError(422, "VALIDATION", "Проверьте правильность заполнения полей", errors)
    return out


def to_columns(entity: Entity, clean: dict) -> list[tuple[str, str, list]]:
    """Преобразует очищенные значения в столбцы таблицы с SQL-выражениями (шифрование, хэш пароля)."""
    from .security import hash_password, validate_password_policy
    cols = []
    for k, v in clean.items():
        f = entity.field(k)
        if f.type == "secret":
            if k == "phone":
                cols.append(("phone_enc", "fn_encrypt(%s)", [v]))
                cols.append(("phone_mask", "fn_mask_phone(%s)", [v]))
            else:
                cols.append((f"{k}_enc", "fn_encrypt(%s)", [v]))
        elif f.type == "password":
            if v is None:
                continue
            validate_password_policy(v)
            cols.append(("password_hash", "%s", [hash_password(v)]))
        elif k == "role_code":
            cols.append(("role_id", "(SELECT id FROM roles WHERE code = %s)", [v]))
        else:
            cols.append((f.column or k, "%s", [v]))
    return cols


def meta_for(entity: Entity) -> dict:
    return {
        "name": entity.name, "label": entity.label,
        "columns": [{"key": c, "label": l} for c, l in entity.columns],
        "fields": [{"name": f.name, "label": f.label, "type": f.type, "required": f.required,
                    "choices": f.choices, "ref": f.ref, "max": f.max, "min": f.min_val, "maxv": f.max_val,
                    "pattern": f.pattern, "pattern_msg": f.pattern_msg}
                   for f in entity.fields if f.in_form],
        "filters": [{"key": k, "label": l,
                     "choices": (entity.field(k).choices if entity.field(k) else _filter_choices(entity, k)),
                     "ref": _filter_ref(k)} for k, l in entity.filters.items()],
        "search": bool(entity.search), "date_field": entity.date_field, "importable": entity.importable,
        "creatable": entity.creatable and bool(entity.fields),
        "default_sort": entity.default_sort, "default_order": entity.default_order,
    }


def _filter_ref(k: str):
    return {"client_id": "clients", "trainer_id": "trainers", "hall_id": "halls",
            "activity_type_id": "activity_types", "membership_type_id": "membership_types",
            "session_id": None}.get(k)


def _filter_choices(entity: Entity, k: str):
    known = {"status": {"payments": STATUS_PAY, "memberships": STATUS_MEMB, "sessions": STATUS_SESSION,
                        "bookings": STATUS_BOOKING, "personal_trainings": STATUS_SESSION,
                        "equipment": EQUIP_STATUS, "clients": STATUS_CLIENT}.get(entity.name),
             "method": METHODS, "gender": GENDER, "hall_type": HALL_TYPES, "role_code": ROLES,
             "is_active": {"true": "Да", "false": "Нет"}, "includes_pool": {"true": "Да", "false": "Нет"},
             "operation": {"INSERT": "Добавление", "UPDATE": "Изменение", "DELETE": "Удаление"},
             "level": {"INFO": "INFO", "WARN": "WARN", "ERROR": "ERROR", "AUDIT": "AUDIT"},
             "intensity": {str(i): str(i) for i in range(1, 6)}}
    return known.get(k)


LABELS = {**STATUS_CLIENT, **STATUS_MEMB, **STATUS_SESSION, **STATUS_BOOKING, **STATUS_PAY, **METHODS,
          **HALL_TYPES, **EQUIP_STATUS}
