-- FitLife: схема базы данных (PostgreSQL 16)
-- Создание расширений, таблиц, ограничений целостности и индексов.

CREATE EXTENSION IF NOT EXISTS pgcrypto;
CREATE EXTENSION IF NOT EXISTS btree_gist;
CREATE EXTENSION IF NOT EXISTS pg_trgm;

-- Прибавление минут к моменту времени не зависит от часового пояса,
-- поэтому функция объявлена IMMUTABLE и может использоваться в ограничениях.
CREATE OR REPLACE FUNCTION fn_add_minutes(p_ts TIMESTAMPTZ, p_min INT) RETURNS TIMESTAMPTZ
LANGUAGE sql IMMUTABLE PARALLEL SAFE AS $$ SELECT p_ts + p_min * interval '1 minute' $$;

-- ===== Пользователи и роли =====
CREATE TABLE roles (
    id          SMALLSERIAL PRIMARY KEY,
    code        VARCHAR(20) NOT NULL UNIQUE
                CHECK (code IN ('director', 'club_admin', 'trainer', 'accountant', 'client')),
    name        VARCHAR(60) NOT NULL
);

CREATE TABLE users (
    id              SERIAL PRIMARY KEY,
    login           VARCHAR(50) NOT NULL UNIQUE CHECK (login ~ '^[A-Za-z0-9_.]{3,50}$'),
    password_hash   TEXT NOT NULL CHECK (password_hash LIKE '$2%'),
    role_id         SMALLINT NOT NULL REFERENCES roles(id) ON UPDATE CASCADE,
    is_active       BOOLEAN NOT NULL DEFAULT TRUE,
    failed_attempts INT NOT NULL DEFAULT 0 CHECK (failed_attempts >= 0),
    locked_until    TIMESTAMPTZ,
    created_at      TIMESTAMPTZ NOT NULL DEFAULT now(),
    last_login      TIMESTAMPTZ
);

-- 1:1 с users
CREATE TABLE user_settings (
    user_id       INT PRIMARY KEY REFERENCES users(id) ON DELETE CASCADE,
    theme         VARCHAR(10) NOT NULL DEFAULT 'light' CHECK (theme IN ('light', 'dark')),
    date_format   VARCHAR(12) NOT NULL DEFAULT 'DD.MM.YYYY'
                  CHECK (date_format IN ('DD.MM.YYYY', 'YYYY-MM-DD', 'MM/DD/YYYY')),
    number_format VARCHAR(5) NOT NULL DEFAULT 'ru' CHECK (number_format IN ('ru', 'en')),
    page_size     INT NOT NULL DEFAULT 20 CHECK (page_size BETWEEN 10 AND 100),
    updated_at    TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE TABLE saved_filters (
    id         SERIAL PRIMARY KEY,
    user_id    INT NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    section    VARCHAR(40) NOT NULL,
    name       VARCHAR(60) NOT NULL CHECK (length(trim(name)) > 0),
    params     JSONB NOT NULL DEFAULT '{}'::jsonb,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    UNIQUE (user_id, section, name)
);

-- ===== Клиенты и тренеры =====
CREATE TABLE clients (
    id            SERIAL PRIMARY KEY,
    user_id       INT UNIQUE REFERENCES users(id) ON DELETE SET NULL,   -- 1:1 с users
    card_number   VARCHAR(8) NOT NULL UNIQUE CHECK (card_number ~ '^FL[0-9]{6}$'),
    last_name     VARCHAR(60) NOT NULL CHECK (length(trim(last_name)) > 0),
    first_name    VARCHAR(60) NOT NULL CHECK (length(trim(first_name)) > 0),
    middle_name   VARCHAR(60),
    birth_date    DATE NOT NULL CHECK (birth_date > DATE '1920-01-01'),
    gender        CHAR(1) NOT NULL CHECK (gender IN ('M', 'F')),
    phone_enc     BYTEA NOT NULL,                 -- зашифровано pgcrypto
    phone_mask    VARCHAR(20) NOT NULL,           -- маска для показа без права расшифровки
    passport_enc  BYTEA,                          -- зашифровано pgcrypto
    email         VARCHAR(120) UNIQUE CHECK (email ~* '^[^@\s]+@[^@\s]+\.[^@\s]+$'),
    status        VARCHAR(10) NOT NULL DEFAULT 'ACTIVE' CHECK (status IN ('ACTIVE', 'BLOCKED')),
    registered_at DATE NOT NULL DEFAULT CURRENT_DATE,
    notes         TEXT
);

CREATE TABLE trainers (
    id             SERIAL PRIMARY KEY,
    user_id        INT UNIQUE REFERENCES users(id) ON DELETE SET NULL,  -- 1:1 с users
    last_name      VARCHAR(60) NOT NULL CHECK (length(trim(last_name)) > 0),
    first_name     VARCHAR(60) NOT NULL CHECK (length(trim(first_name)) > 0),
    middle_name    VARCHAR(60),
    specialization VARCHAR(100) NOT NULL,
    hire_date      DATE NOT NULL DEFAULT CURRENT_DATE,
    hourly_rate    NUMERIC(10, 2) NOT NULL CHECK (hourly_rate > 0),
    phone_enc      BYTEA,
    phone_mask     VARCHAR(20),
    is_active      BOOLEAN NOT NULL DEFAULT TRUE
);

-- ===== Справочники услуг =====
CREATE TABLE halls (
    id        SERIAL PRIMARY KEY,
    name      VARCHAR(60) NOT NULL UNIQUE,
    hall_type VARCHAR(10) NOT NULL CHECK (hall_type IN ('GYM', 'STUDIO', 'POOL', 'MARTIAL')),
    capacity  INT NOT NULL CHECK (capacity BETWEEN 1 AND 200)
);

CREATE TABLE activity_types (
    id           SERIAL PRIMARY KEY,
    name         VARCHAR(60) NOT NULL UNIQUE,
    description  TEXT,
    hall_type    VARCHAR(10) NOT NULL CHECK (hall_type IN ('GYM', 'STUDIO', 'POOL', 'MARTIAL')),
    duration_min INT NOT NULL CHECK (duration_min BETWEEN 15 AND 180),
    intensity    SMALLINT NOT NULL CHECK (intensity BETWEEN 1 AND 5)
);

-- М:М тренеры × виды занятий (квалификация)
CREATE TABLE trainer_activities (
    trainer_id       INT NOT NULL REFERENCES trainers(id) ON DELETE CASCADE,
    activity_type_id INT NOT NULL REFERENCES activity_types(id) ON DELETE CASCADE,
    PRIMARY KEY (trainer_id, activity_type_id)
);

CREATE TABLE membership_types (
    id            SERIAL PRIMARY KEY,
    name          VARCHAR(80) NOT NULL UNIQUE,
    duration_days INT NOT NULL CHECK (duration_days BETWEEN 1 AND 730),
    visits_limit  INT CHECK (visits_limit IS NULL OR visits_limit > 0),
    price         NUMERIC(10, 2) NOT NULL CHECK (price > 0),
    freeze_days   INT NOT NULL DEFAULT 0 CHECK (freeze_days BETWEEN 0 AND 90),
    includes_pool BOOLEAN NOT NULL DEFAULT FALSE,
    is_active     BOOLEAN NOT NULL DEFAULT TRUE,
    description   TEXT
);

-- ===== Абонементы и оплаты =====
CREATE TABLE memberships (
    id                 SERIAL PRIMARY KEY,
    client_id          INT NOT NULL REFERENCES clients(id) ON DELETE RESTRICT,
    membership_type_id INT NOT NULL REFERENCES membership_types(id) ON DELETE RESTRICT,
    start_date         DATE NOT NULL,
    end_date           DATE NOT NULL,
    status             VARCHAR(10) NOT NULL DEFAULT 'ACTIVE'
                       CHECK (status IN ('ACTIVE', 'FROZEN', 'EXPIRED', 'CANCELLED')),
    visits_left        INT CHECK (visits_left IS NULL OR visits_left >= 0),
    price_paid         NUMERIC(10, 2) NOT NULL CHECK (price_paid >= 0),
    freeze_days_used   INT NOT NULL DEFAULT 0 CHECK (freeze_days_used >= 0),
    sold_by            INT REFERENCES users(id) ON DELETE SET NULL,
    sold_at            TIMESTAMPTZ NOT NULL DEFAULT now(),
    CHECK (end_date >= start_date)
);

CREATE TABLE membership_freezes (
    id            SERIAL PRIMARY KEY,
    membership_id INT NOT NULL REFERENCES memberships(id) ON DELETE CASCADE,
    date_from     DATE NOT NULL,
    date_to       DATE NOT NULL,
    reason        VARCHAR(200) NOT NULL,
    created_by    INT REFERENCES users(id) ON DELETE SET NULL,
    created_at    TIMESTAMPTZ NOT NULL DEFAULT now(),
    CHECK (date_to >= date_from)
);

-- ===== Расписание и посещения =====
CREATE TABLE group_sessions (
    id               SERIAL PRIMARY KEY,
    activity_type_id INT NOT NULL REFERENCES activity_types(id) ON DELETE RESTRICT,
    trainer_id       INT NOT NULL REFERENCES trainers(id) ON DELETE RESTRICT,
    hall_id          INT NOT NULL REFERENCES halls(id) ON DELETE RESTRICT,
    starts_at        TIMESTAMPTZ NOT NULL,
    ends_at          TIMESTAMPTZ NOT NULL,
    capacity         INT NOT NULL CHECK (capacity > 0),
    status           VARCHAR(10) NOT NULL DEFAULT 'PLANNED'
                     CHECK (status IN ('PLANNED', 'DONE', 'CANCELLED')),
    description      VARCHAR(500),                                         -- программа занятия
    materials_url    VARCHAR(300) CHECK (materials_url IS NULL OR materials_url ~ '^https?://'),  -- видеоряд
    created_by       INT REFERENCES users(id) ON DELETE SET NULL,          -- тренер, создавший занятие
    CHECK (ends_at > starts_at),
    -- в одном зале не может идти два занятия одновременно
    CONSTRAINT ex_hall_overlap EXCLUDE USING gist (
        hall_id WITH =, tstzrange(starts_at, ends_at) WITH &&
    ) WHERE (status <> 'CANCELLED')
);

-- М:М клиенты × занятия (присутствие не отмечается: занятие проводится независимо от числа записавшихся)
CREATE TABLE bookings (
    id         SERIAL PRIMARY KEY,
    session_id INT NOT NULL REFERENCES group_sessions(id) ON DELETE CASCADE,
    client_id  INT NOT NULL REFERENCES clients(id) ON DELETE CASCADE,
    status     VARCHAR(10) NOT NULL DEFAULT 'BOOKED'
               CHECK (status IN ('BOOKED', 'CANCELLED')),
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    UNIQUE (session_id, client_id)
);

CREATE TABLE personal_trainings (
    id           SERIAL PRIMARY KEY,
    client_id    INT NOT NULL REFERENCES clients(id) ON DELETE RESTRICT,
    trainer_id   INT NOT NULL REFERENCES trainers(id) ON DELETE RESTRICT,
    starts_at    TIMESTAMPTZ NOT NULL,
    duration_min INT NOT NULL DEFAULT 60 CHECK (duration_min BETWEEN 30 AND 180),
    price        NUMERIC(10, 2) NOT NULL CHECK (price > 0),
    status       VARCHAR(10) NOT NULL DEFAULT 'PLANNED'
                 CHECK (status IN ('PLANNED', 'DONE', 'CANCELLED')),
    CONSTRAINT ex_pt_trainer_overlap EXCLUDE USING gist (
        trainer_id WITH =,
        tstzrange(starts_at, fn_add_minutes(starts_at, duration_min)) WITH &&
    ) WHERE (status <> 'CANCELLED')
);

CREATE TABLE payments (
    id                   SERIAL PRIMARY KEY,
    client_id            INT NOT NULL REFERENCES clients(id) ON DELETE RESTRICT,
    membership_id        INT REFERENCES memberships(id) ON DELETE RESTRICT,
    personal_training_id INT REFERENCES personal_trainings(id) ON DELETE RESTRICT,
    amount               NUMERIC(10, 2) NOT NULL CHECK (amount > 0),
    method               VARCHAR(10) NOT NULL CHECK (method IN ('CASH', 'CARD', 'ONLINE')),
    status               VARCHAR(10) NOT NULL DEFAULT 'PAID' CHECK (status IN ('PAID', 'REFUNDED')),
    paid_at              TIMESTAMPTZ NOT NULL DEFAULT now(),
    operator_id          INT REFERENCES users(id) ON DELETE SET NULL,
    comment              VARCHAR(255),
    CHECK (membership_id IS NOT NULL OR personal_training_id IS NOT NULL)
);

CREATE TABLE visits (
    id            BIGSERIAL PRIMARY KEY,
    client_id     INT NOT NULL REFERENCES clients(id) ON DELETE CASCADE,
    membership_id INT NOT NULL REFERENCES memberships(id) ON DELETE CASCADE,
    checkin_at    TIMESTAMPTZ NOT NULL DEFAULT now(),
    checkout_at   TIMESTAMPTZ,
    CHECK (checkout_at IS NULL OR checkout_at > checkin_at)
);

CREATE TABLE equipment (
    id                SERIAL PRIMARY KEY,
    hall_id           INT NOT NULL REFERENCES halls(id) ON DELETE RESTRICT,
    name              VARCHAR(100) NOT NULL,
    inv_number        VARCHAR(20) NOT NULL UNIQUE CHECK (inv_number ~ '^INV-[0-9]{5}$'),
    status            VARCHAR(15) NOT NULL DEFAULT 'OK'
                      CHECK (status IN ('OK', 'REPAIR', 'DECOMMISSIONED')),
    purchase_date     DATE NOT NULL,                                       -- ввод в эксплуатацию
    cost              NUMERIC(12, 2) NOT NULL CHECK (cost > 0),            -- первоначальная стоимость
    useful_life_months INT NOT NULL CHECK (useful_life_months BETWEEN 12 AND 360),  -- срок полезного использования
    last_service_date DATE,
    created_by        INT REFERENCES users(id) ON DELETE SET NULL,         -- бухгалтер
    CHECK (last_service_date IS NULL OR last_service_date >= purchase_date)
);

-- М:М занятия × оборудование (что тренер использует на занятии)
CREATE TABLE session_equipment (
    session_id   INT NOT NULL REFERENCES group_sessions(id) ON DELETE CASCADE,
    equipment_id INT NOT NULL REFERENCES equipment(id) ON DELETE RESTRICT,
    PRIMARY KEY (session_id, equipment_id)
);

-- ===== Служебные таблицы =====
CREATE TABLE audit_log (
    id         BIGSERIAL PRIMARY KEY,
    table_name VARCHAR(40) NOT NULL,
    operation  VARCHAR(6) NOT NULL CHECK (operation IN ('INSERT', 'UPDATE', 'DELETE')),
    row_pk     TEXT,
    old_data   JSONB,
    new_data   JSONB,
    changed_by VARCHAR(50) NOT NULL DEFAULT 'db:' || current_user,
    client_ip  VARCHAR(45),
    changed_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE TABLE action_log (
    id         BIGSERIAL PRIMARY KEY,
    user_login VARCHAR(50),
    role_code  VARCHAR(20),
    method     VARCHAR(8) NOT NULL,
    path       VARCHAR(255) NOT NULL,
    status     INT NOT NULL,
    duration_ms INT,
    client_ip  VARCHAR(45),
    level      VARCHAR(8) NOT NULL DEFAULT 'INFO' CHECK (level IN ('INFO', 'WARN', 'ERROR', 'AUDIT')),
    message    VARCHAR(500),
    created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE TABLE backups (
    id         SERIAL PRIMARY KEY,
    file_name  VARCHAR(200) NOT NULL UNIQUE,
    kind       VARCHAR(10) NOT NULL CHECK (kind IN ('FULL', 'SCHEMA', 'AUTO')),
    size_bytes BIGINT NOT NULL DEFAULT 0 CHECK (size_bytes >= 0),
    status     VARCHAR(10) NOT NULL DEFAULT 'OK' CHECK (status IN ('OK', 'FAILED', 'RESTORED')),
    created_by VARCHAR(50) NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    comment    VARCHAR(255)
);

-- ===== Индексы =====
CREATE INDEX ix_users_role ON users(role_id);
CREATE INDEX ix_clients_last_name_trgm ON clients USING gin (last_name gin_trgm_ops);
CREATE INDEX ix_clients_status ON clients(status);
CREATE INDEX ix_memberships_client_status ON memberships(client_id, status);
CREATE INDEX ix_memberships_end_date ON memberships(end_date) WHERE status IN ('ACTIVE', 'FROZEN');
CREATE INDEX ix_payments_paid_at ON payments(paid_at);
CREATE INDEX ix_payments_client ON payments(client_id);
CREATE INDEX ix_sessions_starts ON group_sessions(starts_at);
CREATE INDEX ix_sessions_trainer ON group_sessions(trainer_id, starts_at);
CREATE INDEX ix_bookings_client ON bookings(client_id);
CREATE INDEX ix_visits_checkin ON visits(checkin_at DESC);
CREATE INDEX ix_visits_client ON visits(client_id, checkin_at DESC);
CREATE UNIQUE INDEX ux_visits_open ON visits(client_id) WHERE checkout_at IS NULL;  -- один открытый визит
CREATE INDEX ix_pt_trainer ON personal_trainings(trainer_id, starts_at);
CREATE INDEX ix_session_equipment_eq ON session_equipment(equipment_id);
CREATE INDEX ix_equipment_hall ON equipment(hall_id);
CREATE INDEX ix_audit_table_time ON audit_log(table_name, changed_at DESC);
CREATE INDEX ix_action_log_time ON action_log(created_at DESC);
