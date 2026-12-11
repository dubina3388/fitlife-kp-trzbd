-- FitLife: начальное наполнение справочников и демонстрационные данные
-- Ключ шифрования передаётся в переменной psql :enc_key (см. 00_init.sh).
SELECT set_config('fitlife.enc_key', :'enc_key', false);
SELECT set_config('fitlife.user', 'seed', false);
SELECT setseed(0.42);

INSERT INTO roles(code, name) VALUES
 ('director',   'Управляющий / директор'),
 ('club_admin', 'Администратор фитнес-клуба'),
 ('accountant', 'Бухгалтер'),
 ('trainer',    'Тренер'),
 ('client',     'Клиент');

-- Демо-учётные записи (пароли — в README, хэш bcrypt формируется pgcrypto)
INSERT INTO users(login, password_hash, role_id) VALUES
 ('director',   crypt('Director123!',  gen_salt('bf', 10)), (SELECT id FROM roles WHERE code = 'director')),
 ('club_admin', crypt('Admin123!',     gen_salt('bf', 10)), (SELECT id FROM roles WHERE code = 'club_admin')),
 ('accountant', crypt('Account123!',   gen_salt('bf', 10)), (SELECT id FROM roles WHERE code = 'accountant')),
 ('trainer',    crypt('Trainer123!',   gen_salt('bf', 10)), (SELECT id FROM roles WHERE code = 'trainer')),
 ('client',     crypt('Client123!',    gen_salt('bf', 10)), (SELECT id FROM roles WHERE code = 'client'));

INSERT INTO halls(name, hall_type, capacity) VALUES
 ('Тренажёрный зал', 'GYM', 60),
 ('Студия «Аэро»', 'STUDIO', 25),
 ('Студия «Сайкл»', 'STUDIO', 20),
 ('Зал единоборств', 'MARTIAL', 20),
 ('Бассейн', 'POOL', 24),
 ('Кардиозона', 'GYM', 30);

INSERT INTO activity_types(name, description, hall_type, duration_min, intensity) VALUES
 ('Аэробика', 'Классическая танцевальная аэробика', 'STUDIO', 55, 3),
 ('Зумба', 'Фитнес-вечеринка под латиноамериканскую музыку', 'STUDIO', 55, 3),
 ('Пилатес', 'Укрепление мышц кора и осанка', 'STUDIO', 55, 2),
 ('Йога', 'Хатха-йога для всех уровней', 'STUDIO', 75, 1),
 ('Стретчинг', 'Растяжка и мобильность', 'STUDIO', 55, 1),
 ('Body Pump', 'Силовая тренировка со штангой под музыку', 'STUDIO', 55, 4),
 ('Сайкл', 'Интервальная тренировка на велотренажёрах', 'STUDIO', 45, 5),
 ('Бокс', 'Техника бокса и работа на мешках', 'MARTIAL', 60, 4),
 ('Кикбоксинг', 'Ударная техника руками и ногами', 'MARTIAL', 60, 5),
 ('Аквааэробика', 'Аэробная тренировка в воде', 'POOL', 45, 2),
 ('Плавание (группа)', 'Групповое обучение плаванию', 'POOL', 45, 3),
 ('Кроссфит', 'Функциональный высокоинтенсивный тренинг', 'GYM', 60, 5),
 ('Круговая тренировка', 'Силовые станции по кругу', 'GYM', 50, 3);

INSERT INTO membership_types(name, duration_days, visits_limit, price, freeze_days, includes_pool, description) VALUES
 ('Разовое посещение', 1, 1, 900, 0, FALSE, 'Одно посещение тренажёрного зала и групповых программ'),
 ('Месяц Безлимит', 30, NULL, 4500, 7, FALSE, 'Безлимитное посещение в течение 30 дней'),
 ('Квартал Безлимит', 90, NULL, 11900, 14, TRUE, 'Безлимит на 3 месяца, бассейн включён'),
 ('Полгода Безлимит', 180, NULL, 21000, 30, TRUE, 'Безлимит на 6 месяцев, бассейн включён'),
 ('Год Безлимит', 365, NULL, 36000, 45, TRUE, 'Безлимит на 12 месяцев, бассейн включён'),
 ('Утренний месяц', 30, NULL, 3200, 0, FALSE, 'Посещение до 16:00 в течение 30 дней'),
 ('12 посещений', 60, 12, 5400, 7, FALSE, '12 посещений за 60 дней'),
 ('Бассейн 8 посещений', 30, 8, 4000, 0, TRUE, '8 посещений бассейна за 30 дней');

-- ===== Тренеры (22) =====
INSERT INTO trainers(last_name, first_name, middle_name, specialization, hire_date, hourly_rate, phone_enc, phone_mask)
SELECT x.ln, x.fn, x.mn, x.spec, DATE '2019-03-01' + (x.n * 97) % 1800, 1500 + (x.n % 6) * 250,
       fn_encrypt(x.ph), fn_mask_phone(x.ph)
  FROM (VALUES
   (1,'Смирнова','Анна','Игоревна','Групповые программы'),
   (2,'Кузнецова','Мария','Олеговна','Танцевальные направления'),
   (3,'Попова','Екатерина','Сергеевна','Пилатес и йога'),
   (4,'Васильева','Ольга','Андреевна','Йога и стретчинг'),
   (5,'Морозов','Дмитрий','Павлович','Силовые групповые программы'),
   (6,'Новиков','Алексей','Викторович','Сайкл'),
   (7,'Фёдорова','Юлия','Михайловна','Сайкл и функциональный тренинг'),
   (8,'Волков','Игорь','Николаевич','Сайкл'),
   (9,'Соколов','Артём','Евгеньевич','Бокс'),
   (10,'Лебедев','Максим','Александрович','Кикбоксинг'),
   (11,'Козлов','Роман','Сергеевич','Бокс и кикбоксинг'),
   (12,'Егоров','Павел','Денисович','Единоборства'),
   (13,'Павлова','Наталья','Владимировна','Аквааэробика'),
   (14,'Семёнов','Владимир','Петрович','Плавание'),
   (15,'Голубева','Ирина','Юрьевна','Плавание и аквафитнес'),
   (16,'Виноградов','Сергей','Олегович','Персональный тренинг, кроссфит'),
   (17,'Богданов','Евгений','Игоревич','Персональный тренинг'),
   (18,'Воробьёв','Кирилл','Андреевич','Кроссфит'),
   (19,'Михайлова','Дарья','Сергеевна','Функциональный тренинг'),
   (20,'Беляев','Антон','Витальевич','Бодибилдинг, персональный тренинг'),
   (21,'Тарасов','Николай','Ильич','Круговой тренинг'),
   (22,'Белова','Светлана','Романовна','Персональный тренинг, реабилитация')
  ) AS v(n, ln, fn, mn, spec)
  CROSS JOIN LATERAL (SELECT v.n, v.ln, v.fn, v.mn, v.spec,
        '+7 (9' || lpad(((v.n * 37) % 100)::text, 2, '0') || ') ' || lpad(((v.n * 7919) % 1000)::text, 3, '0')
        || '-' || lpad(((v.n * 13) % 100)::text, 2, '0') || '-' || lpad(((v.n * 71) % 100)::text, 2, '0') AS ph) x
 ORDER BY x.n;

UPDATE trainers SET user_id = (SELECT id FROM users WHERE login = 'trainer') WHERE id = 16;

-- Пулы тренеров по залам и квалификации (М:М)
CREATE TEMP TABLE hall_pool(hall_id INT, trainer_ids INT[], activity_ids INT[]);
INSERT INTO hall_pool VALUES
 (2, ARRAY[1,2,3,4,5],          ARRAY[1,2,3,4,5,6]),
 (3, ARRAY[6,7,8],              ARRAY[7]),
 (4, ARRAY[9,10,11,12],         ARRAY[8,9]),
 (5, ARRAY[13,14,15],           ARRAY[10,11]),
 (1, ARRAY[16,18,19,21],        ARRAY[12,13]);

INSERT INTO trainer_activities(trainer_id, activity_type_id)
SELECT DISTINCT t, a FROM hall_pool, unnest(trainer_ids) t, unnest(activity_ids) a
ON CONFLICT DO NOTHING;
INSERT INTO trainer_activities VALUES (20, 13), (22, 5), (17, 13) ON CONFLICT DO NOTHING;

-- ===== Клиенты (320) =====
CREATE TEMP TABLE names_m(n TEXT[]); CREATE TEMP TABLE names_f(n TEXT[]);
INSERT INTO names_m VALUES (ARRAY['Александр','Дмитрий','Максим','Сергей','Андрей','Алексей','Артём','Илья','Кирилл','Михаил','Никита','Матвей','Роман','Егор','Арсений','Иван','Денис','Евгений','Тимофей','Владислав']);
INSERT INTO names_f VALUES (ARRAY['Анастасия','Мария','Анна','Виктория','Екатерина','Наталья','Марина','Полина','София','Дарья','Алиса','Ксения','Елизавета','Александра','Вероника','Ольга','Татьяна','Юлия','Ирина','Светлана']);

CREATE TEMP TABLE surnames(n TEXT[]);
INSERT INTO surnames VALUES (ARRAY['Иванов','Петров','Сидоров','Орлов','Зайцев','Медведев','Ковалёв','Ильин','Гусев','Титов',
 'Кузьмин','Кудрявцев','Баранов','Куликов','Алексеев','Степанов','Яковлев','Сорокин','Сергеев','Романов',
 'Захаров','Борисов','Королёв','Герасимов','Пономарёв','Григорьев','Лазарев','Комаров','Широков','Макаров']);

INSERT INTO clients(card_number, last_name, first_name, middle_name, birth_date, gender,
                    phone_enc, phone_mask, passport_enc, email, registered_at, status)
SELECT 'FL' || lpad((100000 + g)::text, 6, '0'),
       (SELECT n[1 + (g * 17) % 30] FROM surnames) || CASE WHEN g % 2 = 0 THEN 'а' ELSE '' END,
       CASE WHEN g % 2 = 0 THEN (SELECT n[1 + (g * 7) % 20] FROM names_f) ELSE (SELECT n[1 + (g * 11) % 20] FROM names_m) END,
       CASE WHEN g % 2 = 0 THEN (ARRAY['Андреевна','Сергеевна','Игоревна','Олеговна','Дмитриевна'])[1 + g % 5]
                           ELSE (ARRAY['Андреевич','Сергеевич','Игоревич','Олегович','Дмитриевич'])[1 + g % 5] END,
       DATE '1965-01-01' + ((g * 2311) % 15000),
       CASE WHEN g % 2 = 0 THEN 'F' ELSE 'M' END,
       fn_encrypt(ph), fn_mask_phone(ph),
       fn_encrypt(lpad(((g * 31) % 10000)::text, 4, '0') || ' ' || lpad(((g * 104729) % 1000000)::text, 6, '0')),
       'client' || g || '@mail.ru',
       CURRENT_DATE - 400 + (g % 380),
       CASE WHEN g % 53 = 0 THEN 'BLOCKED' ELSE 'ACTIVE' END
  FROM generate_series(1, 320) g
  CROSS JOIN LATERAL (SELECT '+7 (9' || lpad(((g * 53) % 100)::text, 2, '0') || ') '
        || lpad(((g * 7907) % 1000)::text, 3, '0') || '-' || lpad(((g * 29) % 100)::text, 2, '0')
        || '-' || lpad(((g * 83) % 100)::text, 2, '0') AS ph) p;

UPDATE clients SET user_id = (SELECT id FROM users WHERE login = 'client'), status = 'ACTIVE' WHERE id = 1;

-- ===== Абонементы и оплаты =====
-- исторический абонемент (в основном истёкший)
INSERT INTO memberships(client_id, membership_type_id, start_date, end_date, visits_left, status, price_paid,
                        sold_by, sold_at)
SELECT c.id, t.id, st, st + t.duration_days - 1,
       CASE WHEN t.visits_limit IS NULL THEN NULL ELSE 0 END,
       'EXPIRED', t.price, 2, st + time '11:00'
  FROM clients c
  CROSS JOIN LATERAL (SELECT CURRENT_DATE - 380 + (c.id * 7) % 120 AS st) d
  JOIN membership_types t ON t.id = 2 + (c.id % 7);

-- промежуточный абонемент (равномерные продажи в середине года)
INSERT INTO memberships(client_id, membership_type_id, start_date, end_date, visits_left, status, price_paid,
                        sold_by, sold_at)
SELECT c.id, t.id, st, st + t.duration_days - 1,
       CASE WHEN t.visits_limit IS NULL THEN NULL ELSE 0 END,
       'EXPIRED', t.price, 2 + c.id % 2, st + time '15:00'
  FROM clients c
  CROSS JOIN LATERAL (SELECT CURRENT_DATE - 250 + (c.id * 11) % 160 AS st) d
  JOIN membership_types t ON t.id = (ARRAY[2,2,6,7,3,2,7])[1 + c.id % 7]
 WHERE c.id % 3 <> 0 AND st + t.duration_days - 1 < CURRENT_DATE - 75 + (c.id * 13) % 75;

-- текущий абонемент у ~80% клиентов
INSERT INTO memberships(client_id, membership_type_id, start_date, end_date, visits_left, status, price_paid,
                        sold_by, sold_at)
SELECT c.id, t.id, st, st + t.duration_days - 1,
       CASE WHEN t.visits_limit IS NULL THEN NULL ELSE greatest(t.visits_limit - (c.id % 6), 1) END,
       CASE WHEN st + t.duration_days - 1 < CURRENT_DATE THEN 'EXPIRED' ELSE 'ACTIVE' END,
       t.price, 2 + c.id % 2, st + time '12:30'
  FROM clients c
  CROSS JOIN LATERAL (SELECT CURRENT_DATE - (c.id * 13) % 75 AS st) d
  JOIN membership_types t ON t.id = (ARRAY[2,3,4,5,7,3,2,5])[1 + c.id % 8]
 WHERE c.id % 5 <> 0 OR c.id = 1;

-- часть абонементов истекает в ближайшие 2 недели (для отчёта «Истекающие»)
UPDATE memberships SET end_date = CURRENT_DATE + (id % 14)
 WHERE status = 'ACTIVE' AND id % 9 = 0;

INSERT INTO payments(client_id, membership_id, amount, method, status, paid_at, operator_id, comment)
SELECT m.client_id, m.id, m.price_paid, (ARRAY['CARD','CARD','CASH','ONLINE'])[1 + m.id % 4],
       'PAID', m.sold_at, m.sold_by, 'Продажа абонемента «' || t.name || '»'
  FROM memberships m JOIN membership_types t ON t.id = m.membership_type_id;

-- разовые посещения (для структуры продаж)
INSERT INTO memberships(client_id, membership_type_id, start_date, end_date, visits_left, status, price_paid, sold_by, sold_at)
SELECT 1 + (g * 37) % 320, 1, d, d, 0, 'EXPIRED', 900, 3, d + time '18:00'
  FROM generate_series(1, 150) g CROSS JOIN LATERAL (SELECT CURRENT_DATE - (g * 2) % 300 - 1 AS d) x;
INSERT INTO payments(client_id, membership_id, amount, method, paid_at, operator_id, comment)
SELECT client_id, id, 900, 'CASH', sold_at, 3, 'Разовое посещение'
  FROM memberships WHERE membership_type_id = 1;

-- ===== Расписание групповых занятий: 180 дней назад и 14 дней вперёд =====
ALTER TABLE group_sessions DISABLE TRIGGER trg_audit_group_sessions;
INSERT INTO group_sessions(activity_type_id, trainer_id, hall_id, starts_at, ends_at, capacity, status)
SELECT act, tr, hp.hall_id, st, st + make_interval(mins => a.duration_min),
       least(h.capacity, 20),
       CASE WHEN (d * 31 + k * 7 + hp.hall_id) % 50 = 0 THEN 'CANCELLED'
            WHEN st < now() THEN 'DONE' ELSE 'PLANNED' END
  FROM generate_series(CURRENT_DATE - 180, CURRENT_DATE + 14, interval '1 day') day
  CROSS JOIN LATERAL (SELECT (day::date - DATE '2000-01-01') AS d) dd
  CROSS JOIN generate_series(0, 4) k
  CROSS JOIN hall_pool hp
  JOIN halls h ON h.id = hp.hall_id
  CROSS JOIN LATERAL (SELECT hp.trainer_ids[1 + (d + k) % array_length(hp.trainer_ids, 1)] AS tr,
                             hp.activity_ids[1 + (d * 3 + k) % array_length(hp.activity_ids, 1)] AS act,
                             day::date + make_time((ARRAY[8,10,12,18,20])[k + 1], 0, 0) AS st) x
  JOIN activity_types a ON a.id = x.act
 WHERE NOT (hp.hall_id = 1 AND k IN (1, 2))          -- в тренажёрном зале группы только утром и вечером
   AND NOT (hp.hall_id = 5 AND k = 4)
   AND (extract(isodow FROM day) < 7 OR k IN (1, 2));
ALTER TABLE group_sessions ENABLE TRIGGER trg_audit_group_sessions;

-- ===== Записи на занятия (статусы только BOOKED / CANCELLED — присутствие не отмечается) =====
ALTER TABLE bookings DISABLE TRIGGER trg_audit_bookings;
INSERT INTO bookings(session_id, client_id, status, created_at)
SELECT s.id, cl.id,
       CASE WHEN s.status = 'CANCELLED' OR (s.id + cl.id) % 20 = 0 THEN 'CANCELLED'
            ELSE 'BOOKED' END,
       s.starts_at - interval '1 day' * (1 + (s.id + cl.id) % 3)
  FROM group_sessions s
  CROSS JOIN LATERAL (
        SELECT c.id FROM clients c
         WHERE c.status = 'ACTIVE'
         ORDER BY md5(c.id::text || s.id::text)
         LIMIT (s.capacity * (CASE WHEN s.status = 'PLANNED' THEN 0.3 ELSE 0.45 END
                              + ((s.id * 7) % 50) / 100.0))::int) cl;
ALTER TABLE bookings ENABLE TRIGGER trg_audit_bookings;

-- ===== Персональные тренировки =====
INSERT INTO personal_trainings(client_id, trainer_id, starts_at, duration_min, price, status)
SELECT 1 + (d * 7 + tr * 13 + hh) % 320, tr, day::date + make_time(hh, 0, 0), 60,
       2500 + (tr % 3) * 500,
       CASE WHEN day::date + make_time(hh, 0, 0) < now() THEN
            CASE WHEN (d + tr) % 15 = 0 THEN 'CANCELLED' ELSE 'DONE' END ELSE 'PLANNED' END
  FROM generate_series(CURRENT_DATE - 180, CURRENT_DATE + 7, interval '1 day') day
  CROSS JOIN LATERAL (SELECT (day::date - DATE '2000-01-01') AS d) dd
  CROSS JOIN unnest(ARRAY[16,17,18,19,20,21,22]) tr
  CROSS JOIN unnest(ARRAY[14,15,16]) hh
 WHERE (d * 5 + tr * 3 + hh) % 7 = 0;

INSERT INTO payments(client_id, personal_training_id, amount, method, paid_at, operator_id, comment)
SELECT client_id, id, price, (ARRAY['CARD','CASH','ONLINE'])[1 + id % 3], starts_at - interval '2 hours', 2,
       'Персональная тренировка'
  FROM personal_trainings WHERE status = 'DONE';

-- ===== Посещения клуба (в периоды действия абонементов) =====
INSERT INTO visits(client_id, membership_id, checkin_at, checkout_at)
SELECT m.client_id, m.id, ci, ci + make_interval(mins => 45 + (m.id * day_n) % 90)
  FROM memberships m
  CROSS JOIN LATERAL generate_series(m.start_date, least(m.end_date, CURRENT_DATE - 1), interval '1 day') day
  CROSS JOIN LATERAL (SELECT (day::date - m.start_date) AS day_n) n
  CROSS JOIN LATERAL (SELECT day::date + make_time((ARRAY[7,8,8,9,10,11,12,13,17,18,18,19,19,19,20,20,21,21])
                         [1 + (m.id * 7 + day_n * 13) % 18], (m.id + day_n) % 60, 0) AS ci) c
 WHERE m.membership_type_id <> 1
   AND (m.id * 3 + day_n * 7) % 10 < 4;

-- клиент client сейчас без открытого визита; один клиент сейчас в клубе
INSERT INTO visits(client_id, membership_id, checkin_at)
SELECT m.client_id, m.id, now() - interval '40 minutes'
  FROM memberships m WHERE m.status = 'ACTIVE' AND m.client_id = 2 LIMIT 1;

-- ===== Оборудование (основные средства: стоимость и срок полезного использования ведёт бухгалтер) =====
INSERT INTO equipment(hall_id, name, inv_number, status, purchase_date, cost, useful_life_months,
                      last_service_date, created_by)
SELECT h, nm, 'INV-' || lpad(g::text, 5, '0'),
       CASE WHEN g % 17 = 0 THEN 'REPAIR' WHEN g % 29 = 0 THEN 'DECOMMISSIONED' ELSE 'OK' END,
       pd,
       CASE h WHEN 1 THEN 85000 + (g % 7) * 15000
              WHEN 6 THEN 180000 + (g % 5) * 25000
              WHEN 3 THEN 95000 + (g % 4) * 10000
              WHEN 4 THEN 25000 + (g % 3) * 5000
              WHEN 2 THEN 6000 + (g % 3) * 1500
              ELSE 12000 + (g % 3) * 2000 END,
       CASE WHEN h IN (1, 6, 3) THEN 84 ELSE 36 END,
       pd + 30 + (g * 53) % 300,
       (SELECT id FROM users WHERE login = 'accountant')
  FROM generate_series(1, 60) g
  CROSS JOIN LATERAL (SELECT (ARRAY[1,1,1,1,6,6,2,3,4,5])[1 + g % 10] AS h) hh
  CROSS JOIN LATERAL (SELECT DATE '2020-01-15' + (g * 37) % 1500 AS pd) d
  CROSS JOIN LATERAL (SELECT CASE h
        WHEN 1 THEN (ARRAY['Силовая рама','Скамья регулируемая','Тренажёр «Жим ногами»','Блочная станция','Гантельный ряд'])[1 + g % 5]
        WHEN 6 THEN (ARRAY['Беговая дорожка','Эллиптический тренажёр','Гребной тренажёр'])[1 + g % 3]
        WHEN 2 THEN 'Степ-платформа'
        WHEN 3 THEN 'Велотренажёр для сайкла'
        WHEN 4 THEN 'Боксёрский мешок'
        ELSE 'Аквагантели (комплект)' END AS nm) n;

-- ===== Связь занятий с оборудованием (М:М): тренер указывает используемое оборудование =====
ALTER TABLE session_equipment DISABLE TRIGGER trg_audit_session_equipment;
INSERT INTO session_equipment(session_id, equipment_id)
SELECT s.id, e.id
  FROM group_sessions s
  JOIN LATERAL (SELECT id FROM equipment
                 WHERE hall_id = s.hall_id AND status = 'OK'
                 ORDER BY md5(id::text || s.id::text) LIMIT 2) e ON TRUE
 WHERE s.status <> 'CANCELLED'
   AND NOT EXISTS (SELECT 1 FROM session_equipment se
                     JOIN group_sessions s2 ON s2.id = se.session_id AND s2.status <> 'CANCELLED'
                    WHERE se.equipment_id = e.id
                      AND tstzrange(s2.starts_at, s2.ends_at) && tstzrange(s.starts_at, s.ends_at));
ALTER TABLE session_equipment ENABLE TRIGGER trg_audit_session_equipment;

-- обновить статусы по текущей дате
CALL sp_refresh_membership_statuses();

ANALYZE;
