-- FitLife: триггеры аудита и серверной валидации

-- ===== Универсальный триггер аудита (до/после, кто, IP) =====
CREATE OR REPLACE FUNCTION fn_audit() RETURNS TRIGGER
LANGUAGE plpgsql AS $$
DECLARE
    o JSONB;
    n JSONB;
    who TEXT := coalesce(nullif(current_setting('fitlife.user', true), ''), 'db:' || current_user);
    ip  TEXT := nullif(current_setting('fitlife.ip', true), '');
    pk  TEXT;
BEGIN
    IF TG_OP IN ('UPDATE', 'DELETE') THEN
        o := to_jsonb(OLD) - 'password_hash' - 'phone_enc' - 'passport_enc';
    END IF;
    IF TG_OP IN ('INSERT', 'UPDATE') THEN
        n := to_jsonb(NEW) - 'password_hash' - 'phone_enc' - 'passport_enc';
    END IF;
    -- изменения только служебных полей (последний вход, счётчик попыток) не журналируем
    IF TG_OP = 'UPDATE' AND (o - 'last_login' - 'failed_attempts' - 'locked_until')
                          = (n - 'last_login' - 'failed_attempts' - 'locked_until') THEN
        IF TG_TABLE_NAME = 'users' THEN RETURN NEW; END IF;
    END IF;
    pk := coalesce(n ->> 'id', o ->> 'id', n ->> 'user_id', o ->> 'user_id', n ->> 'session_id', o ->> 'session_id');
    INSERT INTO audit_log(table_name, operation, row_pk, old_data, new_data, changed_by, client_ip)
    VALUES (TG_TABLE_NAME, TG_OP, pk, o, n, who, ip);
    RETURN coalesce(NEW, OLD);
END $$;

DO $$
DECLARE t TEXT;
BEGIN
    FOREACH t IN ARRAY ARRAY['users', 'clients', 'trainers', 'halls', 'activity_types',
                             'membership_types', 'memberships', 'membership_freezes', 'payments',
                             'group_sessions', 'bookings', 'personal_trainings', 'equipment',
                             'trainer_activities', 'session_equipment']
    LOOP
        EXECUTE format('CREATE TRIGGER trg_audit_%1$s AFTER INSERT OR UPDATE OR DELETE ON %1$I
                        FOR EACH ROW EXECUTE FUNCTION fn_audit()', t);
    END LOOP;
END $$;

-- ===== Клиенты: нормализация ФИО и проверка возраста =====
CREATE OR REPLACE FUNCTION fn_clients_validate() RETURNS TRIGGER
LANGUAGE plpgsql AS $$
BEGIN
    NEW.last_name   := initcap(trim(NEW.last_name));
    NEW.first_name  := initcap(trim(NEW.first_name));
    NEW.middle_name := nullif(initcap(trim(NEW.middle_name)), '');
    NEW.email       := nullif(lower(trim(NEW.email)), '');
    IF NEW.birth_date > CURRENT_DATE - interval '14 years' THEN
        RAISE EXCEPTION 'Клиенту должно быть не меньше 14 лет' USING ERRCODE = 'FL001';
    END IF;
    RETURN NEW;
END $$;

CREATE TRIGGER trg_clients_validate BEFORE INSERT OR UPDATE ON clients
FOR EACH ROW EXECUTE FUNCTION fn_clients_validate();

-- ===== Групповые занятия: вместимость зала, тип зала, квалификация и занятость тренера =====
CREATE OR REPLACE FUNCTION fn_sessions_validate() RETURNS TRIGGER
LANGUAGE plpgsql AS $$
DECLARE
    h halls%ROWTYPE;
    a activity_types%ROWTYPE;
BEGIN
    IF NEW.status = 'CANCELLED' THEN RETURN NEW; END IF;
    SELECT * INTO h FROM halls WHERE id = NEW.hall_id;
    SELECT * INTO a FROM activity_types WHERE id = NEW.activity_type_id;
    IF NEW.capacity > h.capacity THEN
        RAISE EXCEPTION 'Вместимость занятия (%) больше вместимости зала «%» (%)',
            NEW.capacity, h.name, h.capacity USING ERRCODE = 'FL002';
    END IF;
    IF a.hall_type <> h.hall_type THEN
        RAISE EXCEPTION 'Занятие «%» нельзя проводить в зале «%»', a.name, h.name USING ERRCODE = 'FL003';
    END IF;
    IF NOT EXISTS (SELECT 1 FROM trainer_activities
                   WHERE trainer_id = NEW.trainer_id AND activity_type_id = NEW.activity_type_id) THEN
        RAISE EXCEPTION 'Тренер не имеет квалификации для занятия «%»', a.name USING ERRCODE = 'FL004';
    END IF;
    IF EXISTS (SELECT 1 FROM group_sessions s
               WHERE s.trainer_id = NEW.trainer_id AND s.id <> coalesce(NEW.id, -1)
                 AND s.status <> 'CANCELLED'
                 AND tstzrange(s.starts_at, s.ends_at) && tstzrange(NEW.starts_at, NEW.ends_at))
       OR EXISTS (SELECT 1 FROM personal_trainings p
               WHERE p.trainer_id = NEW.trainer_id AND p.status <> 'CANCELLED'
                 AND tstzrange(p.starts_at, p.starts_at + make_interval(mins => p.duration_min))
                     && tstzrange(NEW.starts_at, NEW.ends_at)) THEN
        RAISE EXCEPTION 'У тренера уже есть занятие в это время' USING ERRCODE = 'FL005';
    END IF;
    -- при переносе занятия выбранное оборудование не должно оказаться занятым
    IF TG_OP = 'UPDATE' AND EXISTS (
        SELECT 1 FROM session_equipment se
          JOIN session_equipment se2 ON se2.equipment_id = se.equipment_id AND se2.session_id <> se.session_id
          JOIN group_sessions s2 ON s2.id = se2.session_id AND s2.status <> 'CANCELLED'
         WHERE se.session_id = NEW.id
           AND tstzrange(s2.starts_at, s2.ends_at) && tstzrange(NEW.starts_at, NEW.ends_at)) THEN
        RAISE EXCEPTION 'Оборудование занятия в это время используется на другом занятии' USING ERRCODE = 'FL009';
    END IF;
    RETURN NEW;
END $$;

CREATE TRIGGER trg_sessions_validate BEFORE INSERT OR UPDATE ON group_sessions
FOR EACH ROW EXECUTE FUNCTION fn_sessions_validate();

-- ===== Персональные тренировки: тренер не занят групповым занятием =====
CREATE OR REPLACE FUNCTION fn_pt_validate() RETURNS TRIGGER
LANGUAGE plpgsql AS $$
BEGIN
    IF NEW.status = 'CANCELLED' THEN RETURN NEW; END IF;
    IF EXISTS (SELECT 1 FROM group_sessions s
               WHERE s.trainer_id = NEW.trainer_id AND s.status <> 'CANCELLED'
                 AND tstzrange(s.starts_at, s.ends_at)
                     && tstzrange(NEW.starts_at, NEW.starts_at + make_interval(mins => NEW.duration_min))) THEN
        RAISE EXCEPTION 'У тренера в это время групповое занятие' USING ERRCODE = 'FL006';
    END IF;
    RETURN NEW;
END $$;

CREATE TRIGGER trg_pt_validate BEFORE INSERT OR UPDATE ON personal_trainings
FOR EACH ROW EXECUTE FUNCTION fn_pt_validate();

-- ===== Записи: контроль вместимости при любом способе вставки =====
CREATE OR REPLACE FUNCTION fn_bookings_capacity() RETURNS TRIGGER
LANGUAGE plpgsql AS $$
DECLARE cap INT; taken INT;
BEGIN
    IF NEW.status <> 'BOOKED' THEN RETURN NEW; END IF;
    IF TG_OP = 'UPDATE' AND OLD.status = 'BOOKED' THEN RETURN NEW; END IF;
    SELECT capacity INTO cap FROM group_sessions WHERE id = NEW.session_id FOR UPDATE;
    SELECT count(*) INTO taken FROM bookings
     WHERE session_id = NEW.session_id AND status = 'BOOKED' AND id <> coalesce(NEW.id, -1);
    IF taken >= cap THEN
        RAISE EXCEPTION 'Занятие заполнено (вместимость %)', cap USING ERRCODE = 'FL007';
    END IF;
    RETURN NEW;
END $$;

CREATE TRIGGER trg_bookings_capacity BEFORE INSERT OR UPDATE ON bookings
FOR EACH ROW EXECUTE FUNCTION fn_bookings_capacity();

-- ===== Тарифы: нельзя менять срок у тарифа с проданными абонементами =====
CREATE OR REPLACE FUNCTION fn_membership_types_guard() RETURNS TRIGGER
LANGUAGE plpgsql AS $$
BEGIN
    IF NEW.duration_days <> OLD.duration_days
       AND EXISTS (SELECT 1 FROM memberships WHERE membership_type_id = OLD.id) THEN
        RAISE EXCEPTION 'Нельзя менять срок тарифа, по которому есть продажи. Создайте новый тариф.'
            USING ERRCODE = 'FL008';
    END IF;
    RETURN NEW;
END $$;

CREATE TRIGGER trg_membership_types_guard BEFORE UPDATE ON membership_types
FOR EACH ROW EXECUTE FUNCTION fn_membership_types_guard();

-- ===== Настройки создаются автоматически вместе с пользователем (1:1) =====
CREATE OR REPLACE FUNCTION fn_users_settings() RETURNS TRIGGER
LANGUAGE plpgsql AS $$
BEGIN
    INSERT INTO user_settings(user_id) VALUES (NEW.id) ON CONFLICT DO NOTHING;
    RETURN NEW;
END $$;

CREATE TRIGGER trg_users_settings AFTER INSERT ON users
FOR EACH ROW EXECUTE FUNCTION fn_users_settings();

-- ===== Оборудование занятия: исправно и не занято на другом занятии в это же время =====
CREATE OR REPLACE FUNCTION fn_session_equipment_validate() RETURNS TRIGGER
LANGUAGE plpgsql AS $$
DECLARE
    s group_sessions%ROWTYPE;
    e equipment%ROWTYPE;
    busy RECORD;
BEGIN
    SELECT * INTO s FROM group_sessions WHERE id = NEW.session_id;
    SELECT * INTO e FROM equipment WHERE id = NEW.equipment_id FOR UPDATE;   -- блокировка от одновременного выбора
    IF e.status <> 'OK' THEN
        RAISE EXCEPTION 'Оборудование «%» (%) недоступно: %', e.name, e.inv_number,
            CASE e.status WHEN 'REPAIR' THEN 'в ремонте' ELSE 'списано' END USING ERRCODE = 'FL080';
    END IF;
    IF s.status = 'CANCELLED' THEN RETURN NEW; END IF;
    SELECT s2.id, s2.starts_at, h.name AS hall INTO busy
      FROM session_equipment se JOIN group_sessions s2 ON s2.id = se.session_id
      JOIN halls h ON h.id = s2.hall_id
     WHERE se.equipment_id = NEW.equipment_id AND se.session_id <> NEW.session_id
       AND s2.status <> 'CANCELLED'
       AND tstzrange(s2.starts_at, s2.ends_at) && tstzrange(s.starts_at, s.ends_at)
     LIMIT 1;
    IF FOUND THEN
        RAISE EXCEPTION 'Оборудование «%» (%) в это время уже используется на занятии в зале «%»',
            e.name, e.inv_number, busy.hall USING ERRCODE = 'FL081';
    END IF;
    RETURN NEW;
END $$;

CREATE TRIGGER trg_session_equipment_validate BEFORE INSERT OR UPDATE ON session_equipment
FOR EACH ROW EXECUTE FUNCTION fn_session_equipment_validate();
