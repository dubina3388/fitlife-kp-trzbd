-- FitLife: представления (виртуальные таблицы) для чтения и отчётности

-- Клиенты с маскированным телефоном и текущим абонементом
CREATE OR REPLACE VIEW v_clients AS
SELECT c.id, c.card_number, c.last_name, c.first_name, c.middle_name,
       c.last_name || ' ' || c.first_name || coalesce(' ' || c.middle_name, '') AS full_name,
       c.birth_date, c.gender, c.phone_mask, c.email, c.status, c.registered_at, c.user_id,
       am.id AS active_membership_id, mt.name AS active_membership, am.end_date AS active_until,
       am.status AS active_status, am.visits_left
  FROM clients c
  LEFT JOIN LATERAL (
        SELECT m.* FROM memberships m
         WHERE m.client_id = c.id AND m.status IN ('ACTIVE', 'FROZEN') AND m.end_date >= CURRENT_DATE
         ORDER BY m.end_date DESC LIMIT 1) am ON TRUE
  LEFT JOIN membership_types mt ON mt.id = am.membership_type_id;

CREATE OR REPLACE VIEW v_memberships AS
SELECT m.id, m.client_id, c.card_number,
       c.last_name || ' ' || c.first_name AS client_name,
       m.membership_type_id, mt.name AS type_name, m.start_date, m.end_date,
       m.status, m.visits_left, m.price_paid, m.freeze_days_used,
       mt.freeze_days - m.freeze_days_used AS freeze_days_left,
       m.sold_at, u.login AS sold_by_login
  FROM memberships m
  JOIN clients c ON c.id = m.client_id
  JOIN membership_types mt ON mt.id = m.membership_type_id
  LEFT JOIN users u ON u.id = m.sold_by;

CREATE OR REPLACE VIEW v_payments AS
SELECT p.id, p.client_id, c.card_number, c.last_name || ' ' || c.first_name AS client_name,
       p.membership_id, p.personal_training_id, p.amount, p.method, p.status, p.paid_at,
       u.login AS operator_login, p.comment
  FROM payments p
  JOIN clients c ON c.id = p.client_id
  LEFT JOIN users u ON u.id = p.operator_id;

-- Расписание с загрузкой
CREATE OR REPLACE VIEW v_schedule AS
SELECT s.id, s.starts_at, s.ends_at, s.status, s.capacity,
       s.activity_type_id, a.name AS activity_name, a.intensity,
       s.trainer_id, t.last_name || ' ' || t.first_name AS trainer_name,
       s.hall_id, h.name AS hall_name,
       coalesce(b.booked, 0) AS booked,
       s.capacity - coalesce(b.booked, 0) AS free_places,
       round(100.0 * coalesce(b.booked, 0) / s.capacity, 1) AS load_pct,
       s.description, s.materials_url,
       (SELECT string_agg(e.name || ' (' || e.inv_number || ')', ', ' ORDER BY e.inv_number)
          FROM session_equipment se JOIN equipment e ON e.id = se.equipment_id
         WHERE se.session_id = s.id) AS equipment_list
  FROM group_sessions s
  JOIN activity_types a ON a.id = s.activity_type_id
  JOIN trainers t ON t.id = s.trainer_id
  JOIN halls h ON h.id = s.hall_id
  LEFT JOIN (SELECT session_id, count(*) AS booked FROM bookings
              WHERE status = 'BOOKED' GROUP BY session_id) b ON b.session_id = s.id;

CREATE OR REPLACE VIEW v_bookings AS
SELECT b.id, b.session_id, b.client_id, c.card_number, c.last_name || ' ' || c.first_name AS client_name,
       s.starts_at, a.name AS activity_name, h.name AS hall_name, s.trainer_id,
       t.last_name || ' ' || t.first_name AS trainer_name, b.status, b.created_at
  FROM bookings b
  JOIN clients c ON c.id = b.client_id
  JOIN group_sessions s ON s.id = b.session_id
  JOIN activity_types a ON a.id = s.activity_type_id
  JOIN halls h ON h.id = s.hall_id
  JOIN trainers t ON t.id = s.trainer_id;

CREATE OR REPLACE VIEW v_visits AS
SELECT v.id, v.client_id, c.card_number, c.last_name || ' ' || c.first_name AS client_name,
       v.membership_id, mt.name AS type_name, v.checkin_at, v.checkout_at,
       round(extract(epoch FROM (v.checkout_at - v.checkin_at)) / 60)::int AS duration_min
  FROM visits v
  JOIN clients c ON c.id = v.client_id
  JOIN memberships m ON m.id = v.membership_id
  JOIN membership_types mt ON mt.id = m.membership_type_id;

CREATE OR REPLACE VIEW v_personal_trainings AS
SELECT p.id, p.client_id, c.last_name || ' ' || c.first_name AS client_name,
       p.trainer_id, t.last_name || ' ' || t.first_name AS trainer_name,
       p.starts_at, p.duration_min, p.price, p.status
  FROM personal_trainings p
  JOIN clients c ON c.id = p.client_id
  JOIN trainers t ON t.id = p.trainer_id;

CREATE OR REPLACE VIEW v_trainers AS
SELECT t.id, t.last_name, t.first_name, t.middle_name,
       t.last_name || ' ' || t.first_name || coalesce(' ' || t.middle_name, '') AS full_name,
       t.specialization, t.hire_date, t.hourly_rate, t.phone_mask, t.is_active, t.user_id,
       (SELECT string_agg(a.name, ', ' ORDER BY a.name) FROM trainer_activities ta
          JOIN activity_types a ON a.id = ta.activity_type_id WHERE ta.trainer_id = t.id) AS activities
  FROM trainers t;

CREATE OR REPLACE VIEW v_equipment AS
SELECT e.id, e.hall_id, h.name AS hall_name, e.name, e.inv_number, e.status,
       e.purchase_date, e.cost, e.useful_life_months,
       round(e.cost / e.useful_life_months, 2) AS monthly_depreciation,
       fn_equipment_depreciation(e.cost, e.purchase_date, e.useful_life_months) AS accumulated_depreciation,
       e.cost - fn_equipment_depreciation(e.cost, e.purchase_date, e.useful_life_months) AS residual_value,
       e.last_service_date,
       (e.last_service_date IS NULL OR e.last_service_date < CURRENT_DATE - 180) AS service_due
  FROM equipment e JOIN halls h ON h.id = e.hall_id;

-- Основные средства по залам (отчёт бухгалтера)
CREATE OR REPLACE VIEW v_equipment_by_hall AS
SELECT hall_name, count(*) AS items,
       count(*) FILTER (WHERE status = 'OK') AS in_service,
       count(*) FILTER (WHERE status = 'REPAIR') AS in_repair,
       sum(cost) AS cost, sum(accumulated_depreciation) AS accumulated_depreciation,
       sum(residual_value) AS residual_value
  FROM v_equipment WHERE status <> 'DECOMMISSIONED'
 GROUP BY hall_name;

CREATE OR REPLACE VIEW v_users AS
SELECT u.id, u.login, r.code AS role_code, r.name AS role_name, u.is_active,
       u.failed_attempts, u.locked_until, u.created_at, u.last_login
  FROM users u JOIN roles r ON r.id = u.role_id;

-- ===== Отчётные представления =====
CREATE OR REPLACE VIEW v_revenue_monthly AS
SELECT date_trunc('month', paid_at)::date AS month,
       count(*) AS payments_count,
       sum(amount) AS total,
       sum(amount) FILTER (WHERE method = 'CASH')   AS cash,
       sum(amount) FILTER (WHERE method = 'CARD')   AS card,
       sum(amount) FILTER (WHERE method = 'ONLINE') AS online,
       round(avg(amount), 2) AS avg_check
  FROM payments WHERE status = 'PAID'
 GROUP BY 1;

CREATE OR REPLACE VIEW v_membership_sales AS
SELECT mt.id AS membership_type_id, mt.name AS type_name,
       date_trunc('month', m.sold_at)::date AS month,
       count(*) AS sold, sum(m.price_paid) AS revenue
  FROM memberships m JOIN membership_types mt ON mt.id = m.membership_type_id
 WHERE m.status <> 'CANCELLED'
 GROUP BY 1, 2, 3;

CREATE OR REPLACE VIEW v_trainer_load AS
WITH g AS (
    SELECT sc.trainer_id, date_trunc('month', sc.starts_at)::date AS month,
           count(*) AS sessions, round(avg(sc.load_pct), 1) AS avg_load_pct
      FROM v_schedule sc WHERE sc.status <> 'CANCELLED'
     GROUP BY 1, 2),
p AS (
    SELECT trainer_id, date_trunc('month', starts_at)::date AS month,
           count(*) AS personal_done, sum(price) AS personal_revenue
      FROM personal_trainings WHERE status = 'DONE'
     GROUP BY 1, 2)
SELECT t.id AS trainer_id, t.last_name || ' ' || t.first_name AS trainer_name,
       coalesce(g.month, p.month) AS month,
       coalesce(g.sessions, 0) AS sessions,
       coalesce(g.avg_load_pct, 0) AS avg_load_pct,
       coalesce(p.personal_done, 0) AS personal_done,
       coalesce(p.personal_revenue, 0) AS personal_revenue
  FROM g FULL JOIN p ON p.trainer_id = g.trainer_id AND p.month = g.month
  JOIN trainers t ON t.id = coalesce(g.trainer_id, p.trainer_id);

CREATE OR REPLACE VIEW v_attendance_heatmap AS
SELECT extract(isodow FROM checkin_at)::int AS dow,
       extract(hour FROM checkin_at)::int AS hour,
       count(*) AS visits
  FROM visits
 GROUP BY 1, 2;

CREATE OR REPLACE FUNCTION fn_attendance(p_from DATE, p_to DATE)
RETURNS TABLE (dow INT, hour INT, visits BIGINT)
LANGUAGE sql STABLE SECURITY DEFINER AS $$
    SELECT extract(isodow FROM checkin_at)::int, extract(hour FROM checkin_at)::int, count(*)
      FROM visits WHERE checkin_at >= p_from AND checkin_at < p_to + 1
     GROUP BY 1, 2
$$;

CREATE OR REPLACE VIEW v_expiring_memberships AS
SELECT m.id, m.client_id, c.card_number, c.last_name || ' ' || c.first_name AS client_name,
       c.phone_mask, c.email, mt.name AS type_name, m.end_date, m.end_date - CURRENT_DATE AS days_left,
       m.visits_left
  FROM memberships m
  JOIN clients c ON c.id = m.client_id
  JOIN membership_types mt ON mt.id = m.membership_type_id
 WHERE m.status = 'ACTIVE' AND m.end_date BETWEEN CURRENT_DATE AND CURRENT_DATE + 14;
