-- FitLife: функции и хранимые процедуры
-- Коды ошибок бизнес-логики: SQLSTATE 'FL0xx' (передаются в API как человекочитаемые сообщения).

-- ===== Шифрование и маскирование =====
CREATE OR REPLACE FUNCTION fn_encrypt(p_text TEXT) RETURNS BYTEA
LANGUAGE plpgsql AS $$
DECLARE k TEXT := current_setting('fitlife.enc_key', true);
BEGIN
    IF p_text IS NULL OR p_text = '' THEN RETURN NULL; END IF;
    IF k IS NULL OR k = '' THEN
        RAISE EXCEPTION 'Ключ шифрования не задан' USING ERRCODE = 'FL000';
    END IF;
    RETURN pgp_sym_encrypt(p_text, k, 'cipher-algo=aes256');
END $$;

CREATE OR REPLACE FUNCTION fn_decrypt(p_data BYTEA) RETURNS TEXT
LANGUAGE plpgsql AS $$
DECLARE k TEXT := current_setting('fitlife.enc_key', true);
BEGIN
    IF p_data IS NULL THEN RETURN NULL; END IF;
    IF k IS NULL OR k = '' THEN
        RAISE EXCEPTION 'Ключ шифрования не задан' USING ERRCODE = 'FL000';
    END IF;
    RETURN pgp_sym_decrypt(p_data, k);
END $$;

-- +7 (916) 123-45-67 -> +7 (9**) ***-**-67
CREATE OR REPLACE FUNCTION fn_mask_phone(p_phone TEXT) RETURNS TEXT
LANGUAGE sql IMMUTABLE AS $$
    SELECT CASE WHEN p_phone IS NULL THEN NULL
           ELSE '+7 (' || substr(regexp_replace(p_phone, '\D', '', 'g'), 2, 1) || '**) ***-**-'
                || right(regexp_replace(p_phone, '\D', '', 'g'), 2) END
$$;

CREATE OR REPLACE FUNCTION fn_next_card_number() RETURNS VARCHAR
LANGUAGE sql AS $$
    SELECT 'FL' || lpad((COALESCE(max(substr(card_number, 3)::int), 100000) + 1)::text, 6, '0')
    FROM clients
$$;

-- ===== Действительность абонемента (срок, статус, остаток посещений для лимитных тарифов) =====
CREATE OR REPLACE FUNCTION fn_membership_is_valid(p_membership INT, p_on DATE DEFAULT CURRENT_DATE)
RETURNS BOOLEAN LANGUAGE sql STABLE AS $$
    SELECT EXISTS (
        SELECT 1 FROM memberships m
        WHERE m.id = p_membership AND m.status = 'ACTIVE'
          AND p_on BETWEEN m.start_date AND m.end_date
          AND (m.visits_left IS NULL OR m.visits_left > 0)
          AND NOT EXISTS (SELECT 1 FROM membership_freezes f
                          WHERE f.membership_id = m.id AND p_on BETWEEN f.date_from AND f.date_to))
$$;

CREATE OR REPLACE FUNCTION fn_active_membership(p_client INT, p_on DATE DEFAULT CURRENT_DATE)
RETURNS INT LANGUAGE sql STABLE AS $$
    SELECT m.id FROM memberships m
    WHERE m.client_id = p_client AND fn_membership_is_valid(m.id, p_on)
    ORDER BY m.end_date
    LIMIT 1
$$;

-- ===== Процедура 1: самостоятельная регистрация клиента (учётная запись + анкета) =====
CREATE OR REPLACE FUNCTION fn_register_client(
    p_login VARCHAR, p_password_hash TEXT, p_last VARCHAR, p_first VARCHAR, p_middle VARCHAR,
    p_birth DATE, p_gender CHAR, p_phone TEXT, p_email VARCHAR)
RETURNS INT LANGUAGE plpgsql AS $$
DECLARE uid INT; cid INT;
BEGIN
    INSERT INTO users(login, password_hash, role_id)
    VALUES (p_login, p_password_hash, (SELECT id FROM roles WHERE code = 'client'))
    RETURNING id INTO uid;
    INSERT INTO clients(user_id, card_number, last_name, first_name, middle_name, birth_date, gender,
                        phone_enc, phone_mask, email)
    VALUES (uid, fn_next_card_number(), p_last, p_first, p_middle, p_birth, p_gender,
            fn_encrypt(p_phone), fn_mask_phone(p_phone), p_email)
    RETURNING id INTO cid;
    RETURN cid;
END $$;

-- ===== Процедура 2: продажа абонемента (абонемент + оплата атомарно) =====
-- p_operator = администратор фитнес-клуба; NULL — онлайн-покупка самим клиентом
CREATE OR REPLACE FUNCTION fn_sell_membership(
    p_client INT, p_type INT, p_start DATE, p_method VARCHAR, p_operator INT)
RETURNS INT LANGUAGE plpgsql AS $$
DECLARE
    t   membership_types%ROWTYPE;
    c   clients%ROWTYPE;
    mid INT;
BEGIN
    SELECT * INTO c FROM clients WHERE id = p_client FOR UPDATE;
    IF NOT FOUND THEN
        RAISE EXCEPTION 'Клиент % не найден', p_client USING ERRCODE = 'FL010';
    END IF;
    IF c.status <> 'ACTIVE' THEN
        RAISE EXCEPTION 'Клиент заблокирован, продажа невозможна' USING ERRCODE = 'FL011';
    END IF;
    SELECT * INTO t FROM membership_types WHERE id = p_type;
    IF NOT FOUND OR NOT t.is_active THEN
        RAISE EXCEPTION 'Тариф не найден или снят с продажи' USING ERRCODE = 'FL012';
    END IF;
    IF p_start IS NULL OR p_start < CURRENT_DATE THEN
        RAISE EXCEPTION 'Дата начала абонемента не может быть в прошлом' USING ERRCODE = 'FL013';
    END IF;
    IF p_method NOT IN ('CASH', 'CARD', 'ONLINE') THEN
        RAISE EXCEPTION 'Неизвестный способ оплаты: %', p_method USING ERRCODE = 'FL014';
    END IF;
    IF p_operator IS NULL AND p_method <> 'ONLINE' THEN
        RAISE EXCEPTION 'Самостоятельная покупка возможна только онлайн-оплатой' USING ERRCODE = 'FL016';
    END IF;
    IF EXISTS (SELECT 1 FROM memberships m
               WHERE m.client_id = p_client AND m.membership_type_id = p_type
                 AND m.status IN ('ACTIVE', 'FROZEN')
                 AND daterange(m.start_date, m.end_date, '[]')
                     && daterange(p_start, p_start + t.duration_days - 1, '[]')) THEN
        RAISE EXCEPTION 'У клиента уже есть действующий абонемент этого тарифа на выбранный период'
            USING ERRCODE = 'FL015';
    END IF;

    INSERT INTO memberships(client_id, membership_type_id, start_date, end_date, status, visits_left, price_paid, sold_by)
    VALUES (p_client, p_type, p_start, p_start + t.duration_days - 1, 'ACTIVE', t.visits_limit, t.price, p_operator)
    RETURNING id INTO mid;

    INSERT INTO payments(client_id, membership_id, amount, method, operator_id, comment)
    VALUES (p_client, mid, t.price, p_method, p_operator,
            CASE WHEN p_operator IS NULL THEN 'Онлайн-покупка абонемента «' ELSE 'Продажа абонемента «' END
            || t.name || '»');

    RETURN mid;
END $$;

-- ===== Процедура 3: заморозка абонемента на N дней с даты начала =====
CREATE OR REPLACE PROCEDURE sp_freeze_membership(
    p_membership INT, p_from DATE, p_days INT, p_reason TEXT, p_user INT)
LANGUAGE plpgsql AS $$
DECLARE
    m memberships%ROWTYPE;
    allowed INT;
    p_to DATE;
BEGIN
    SELECT * INTO m FROM memberships WHERE id = p_membership FOR UPDATE;
    IF NOT FOUND THEN
        RAISE EXCEPTION 'Абонемент % не найден', p_membership USING ERRCODE = 'FL020';
    END IF;
    IF m.status <> 'ACTIVE' THEN
        RAISE EXCEPTION 'Заморозить можно только активный абонемент (сейчас: %)', m.status
            USING ERRCODE = 'FL021';
    END IF;
    IF p_days IS NULL OR p_days < 1 OR p_days > 90 THEN
        RAISE EXCEPTION 'Число дней заморозки — от 1 до 90' USING ERRCODE = 'FL022';
    END IF;
    IF p_from IS NULL OR p_from < CURRENT_DATE OR p_from > m.end_date THEN
        RAISE EXCEPTION 'Дата начала заморозки должна быть в периоде действия абонемента'
            USING ERRCODE = 'FL023';
    END IF;
    p_to := p_from + p_days - 1;
    SELECT freeze_days INTO allowed FROM membership_types WHERE id = m.membership_type_id;
    IF m.freeze_days_used + p_days > allowed THEN
        RAISE EXCEPTION 'Превышен лимит заморозки по тарифу: доступно % дн.', allowed - m.freeze_days_used
            USING ERRCODE = 'FL024';
    END IF;
    IF EXISTS (SELECT 1 FROM membership_freezes f WHERE f.membership_id = p_membership
               AND daterange(f.date_from, f.date_to, '[]') && daterange(p_from, p_to, '[]')) THEN
        RAISE EXCEPTION 'Период пересекается с уже оформленной заморозкой' USING ERRCODE = 'FL025';
    END IF;

    INSERT INTO membership_freezes(membership_id, date_from, date_to, reason, created_by)
    VALUES (p_membership, p_from, p_to, coalesce(nullif(trim(p_reason), ''), 'По заявлению клиента'), p_user);

    UPDATE memberships
       SET end_date = end_date + p_days,
           freeze_days_used = freeze_days_used + p_days,
           status = CASE WHEN p_from <= CURRENT_DATE THEN 'FROZEN' ELSE status END
     WHERE id = p_membership;
END $$;

-- ===== Процедура 4: пакетное обновление статусов абонементов =====
CREATE OR REPLACE PROCEDURE sp_refresh_membership_statuses(INOUT p_expired INT DEFAULT 0,
                                                           INOUT p_unfrozen INT DEFAULT 0)
LANGUAGE plpgsql AS $$
BEGIN
    UPDATE memberships m SET status = 'FROZEN'
     WHERE m.status = 'ACTIVE'
       AND EXISTS (SELECT 1 FROM membership_freezes f
                   WHERE f.membership_id = m.id AND CURRENT_DATE BETWEEN f.date_from AND f.date_to);
    UPDATE memberships m SET status = 'ACTIVE'
     WHERE m.status = 'FROZEN'
       AND NOT EXISTS (SELECT 1 FROM membership_freezes f
                       WHERE f.membership_id = m.id AND CURRENT_DATE BETWEEN f.date_from AND f.date_to);
    GET DIAGNOSTICS p_unfrozen = ROW_COUNT;
    UPDATE memberships SET status = 'EXPIRED'
     WHERE status = 'ACTIVE' AND end_date < CURRENT_DATE;
    GET DIAGNOSTICS p_expired = ROW_COUNT;
END $$;

-- ===== Процедура 5: возврат платежа (бухгалтер) =====
CREATE OR REPLACE PROCEDURE sp_refund_payment(p_payment INT, p_reason TEXT, p_user INT)
LANGUAGE plpgsql AS $$
DECLARE p payments%ROWTYPE;
BEGIN
    SELECT * INTO p FROM payments WHERE id = p_payment FOR UPDATE;
    IF NOT FOUND THEN
        RAISE EXCEPTION 'Платёж % не найден', p_payment USING ERRCODE = 'FL030';
    END IF;
    IF p.status = 'REFUNDED' THEN
        RAISE EXCEPTION 'Платёж уже возвращён' USING ERRCODE = 'FL031';
    END IF;
    IF length(trim(coalesce(p_reason, ''))) = 0 THEN
        RAISE EXCEPTION 'Укажите причину возврата' USING ERRCODE = 'FL032';
    END IF;
    UPDATE payments SET status = 'REFUNDED',
           comment = left(coalesce(comment, '') || ' | Возврат: ' || p_reason, 255)
     WHERE id = p_payment;
    IF p.membership_id IS NOT NULL THEN
        UPDATE memberships SET status = 'CANCELLED' WHERE id = p.membership_id;
    END IF;
    IF p.personal_training_id IS NOT NULL THEN
        UPDATE personal_trainings SET status = 'CANCELLED' WHERE id = p.personal_training_id;
    END IF;
END $$;

-- ===== Процедура 6: запись на групповое занятие =====
CREATE OR REPLACE FUNCTION fn_book_session(p_session INT, p_client INT) RETURNS INT
LANGUAGE plpgsql AS $$
DECLARE
    s group_sessions%ROWTYPE;
    taken INT;
    bid INT;
BEGIN
    SELECT * INTO s FROM group_sessions WHERE id = p_session FOR UPDATE;   -- блокировка от гонок
    IF NOT FOUND THEN
        RAISE EXCEPTION 'Занятие % не найдено', p_session USING ERRCODE = 'FL040';
    END IF;
    IF s.status <> 'PLANNED' OR s.starts_at <= now() THEN
        RAISE EXCEPTION 'Запись возможна только на будущее запланированное занятие' USING ERRCODE = 'FL041';
    END IF;
    IF fn_active_membership(p_client, s.starts_at::date) IS NULL THEN
        RAISE EXCEPTION 'Нет действующего абонемента на дату занятия' USING ERRCODE = 'FL042';
    END IF;
    SELECT count(*) INTO taken FROM bookings WHERE session_id = p_session AND status = 'BOOKED';
    IF taken >= s.capacity THEN
        RAISE EXCEPTION 'Свободных мест нет (вместимость %)', s.capacity USING ERRCODE = 'FL043';
    END IF;

    INSERT INTO bookings(session_id, client_id, status) VALUES (p_session, p_client, 'BOOKED')
    ON CONFLICT (session_id, client_id) DO UPDATE SET status = 'BOOKED', created_at = now()
        WHERE bookings.status = 'CANCELLED'
    RETURNING id INTO bid;
    IF bid IS NULL THEN
        RAISE EXCEPTION 'Клиент уже записан на это занятие' USING ERRCODE = 'FL044';
    END IF;
    RETURN bid;
END $$;

CREATE OR REPLACE FUNCTION fn_cancel_booking(p_booking INT, p_by_client BOOLEAN DEFAULT FALSE)
RETURNS VOID LANGUAGE plpgsql AS $$
DECLARE b RECORD;
BEGIN
    SELECT bk.*, s.starts_at INTO b FROM bookings bk JOIN group_sessions s ON s.id = bk.session_id
     WHERE bk.id = p_booking FOR UPDATE OF bk;
    IF NOT FOUND THEN
        RAISE EXCEPTION 'Запись % не найдена', p_booking USING ERRCODE = 'FL045';
    END IF;
    IF b.status <> 'BOOKED' THEN
        RAISE EXCEPTION 'Отменить можно только активную запись' USING ERRCODE = 'FL046';
    END IF;
    IF p_by_client AND b.starts_at - now() < interval '2 hours' THEN
        RAISE EXCEPTION 'Отмена возможна не позднее чем за 2 часа до начала' USING ERRCODE = 'FL047';
    END IF;
    UPDATE bookings SET status = 'CANCELLED' WHERE id = p_booking;
END $$;

-- ===== Процедура 7: идентификация клиента на входе и выход =====
-- Для лимитных тарифов одно посещение списывается при входе; при нулевом остатке проход запрещён.
CREATE OR REPLACE FUNCTION fn_checkin(p_client INT) RETURNS BIGINT
LANGUAGE plpgsql AS $$
DECLARE
    mid INT;
    vid BIGINT;
BEGIN
    IF NOT EXISTS (SELECT 1 FROM clients WHERE id = p_client AND status = 'ACTIVE') THEN
        RAISE EXCEPTION 'Клиент не найден или заблокирован' USING ERRCODE = 'FL050';
    END IF;
    IF EXISTS (SELECT 1 FROM visits WHERE client_id = p_client AND checkout_at IS NULL) THEN
        RAISE EXCEPTION 'Клиент уже находится в клубе (нет отметки выхода)' USING ERRCODE = 'FL051';
    END IF;
    mid := fn_active_membership(p_client);
    IF mid IS NULL THEN
        RAISE EXCEPTION 'Нет действующего абонемента (истёк, заморожен, исчерпан или не куплен) — проход запрещён'
            USING ERRCODE = 'FL052';
    END IF;
    UPDATE memberships SET visits_left = visits_left - 1
     WHERE id = mid AND visits_left IS NOT NULL;
    INSERT INTO visits(client_id, membership_id) VALUES (p_client, mid) RETURNING id INTO vid;
    RETURN vid;
END $$;

CREATE OR REPLACE FUNCTION fn_checkout(p_client INT) RETURNS BIGINT
LANGUAGE plpgsql AS $$
DECLARE vid BIGINT;
BEGIN
    UPDATE visits SET checkout_at = now()
     WHERE client_id = p_client AND checkout_at IS NULL
    RETURNING id INTO vid;
    IF vid IS NULL THEN
        RAISE EXCEPTION 'У клиента нет открытого посещения' USING ERRCODE = 'FL053';
    END IF;
    RETURN vid;
END $$;

-- ===== Процедура 8: завершение занятия тренером =====
-- Занятие проводится независимо от числа записавшихся (оплата тренера — за часы).
CREATE OR REPLACE PROCEDURE sp_complete_session(p_session INT)
LANGUAGE plpgsql AS $$
BEGIN
    UPDATE group_sessions SET status = 'DONE'
     WHERE id = p_session AND status = 'PLANNED' AND starts_at <= now();
    IF NOT FOUND THEN
        RAISE EXCEPTION 'Завершить можно только начавшееся запланированное занятие' USING ERRCODE = 'FL060';
    END IF;
END $$;

-- ===== Бухгалтерия: линейная амортизация основных средств =====
CREATE OR REPLACE FUNCTION fn_equipment_depreciation(p_cost NUMERIC, p_start DATE, p_months INT,
                                                     p_on DATE DEFAULT CURRENT_DATE)
RETURNS NUMERIC LANGUAGE sql STABLE AS $$
    SELECT round(least(p_cost, p_cost / p_months *
           greatest(0, (extract(year FROM age(p_on, p_start)) * 12 + extract(month FROM age(p_on, p_start)))::int)), 2)
$$;

-- ===== Аналитические функции =====
CREATE OR REPLACE FUNCTION fn_revenue(p_from DATE, p_to DATE)
RETURNS TABLE (month DATE, method VARCHAR, payments_count BIGINT, total NUMERIC)
LANGUAGE sql STABLE AS $$
    SELECT date_trunc('month', paid_at)::date, p.method, count(*), sum(amount)
      FROM payments p
     WHERE p.status = 'PAID' AND paid_at::date BETWEEN p_from AND p_to
     GROUP BY 1, 2 ORDER BY 1, 2
$$;

CREATE OR REPLACE FUNCTION fn_client_ltv(p_client INT) RETURNS NUMERIC
LANGUAGE sql STABLE AS $$
    SELECT coalesce(sum(amount), 0) FROM payments WHERE client_id = p_client AND status = 'PAID'
$$;
