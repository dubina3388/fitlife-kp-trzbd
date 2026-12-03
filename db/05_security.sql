-- FitLife: роли СУБД и разграничение доступа (ПК 11.6)
-- Пароли ролей задаются из переменных окружения скриптом 00_init.sh.

-- Прикладная роль сервиса core-api: только DML и вызов функций, без DDL
CREATE ROLE fitlife_app LOGIN;
-- Аналитик: только чтение отчётных представлений
CREATE ROLE fitlife_readonly LOGIN;
-- Сервис резервного копирования: чтение всех данных для pg_dump + запись журналов
CREATE ROLE fitlife_backup LOGIN;

REVOKE ALL ON SCHEMA public FROM PUBLIC;
REVOKE CREATE ON SCHEMA public FROM PUBLIC;
GRANT USAGE ON SCHEMA public TO fitlife_app, fitlife_readonly, fitlife_backup;

-- fitlife_app
GRANT SELECT, INSERT, UPDATE, DELETE ON ALL TABLES IN SCHEMA public TO fitlife_app;
GRANT USAGE, SELECT ON ALL SEQUENCES IN SCHEMA public TO fitlife_app;
GRANT EXECUTE ON ALL FUNCTIONS IN SCHEMA public TO fitlife_app;
GRANT EXECUTE ON ALL PROCEDURES IN SCHEMA public TO fitlife_app;
-- журнал аудита нельзя править из приложения: только чтение (пишут триггеры)
REVOKE INSERT, UPDATE, DELETE ON audit_log FROM fitlife_app;
REVOKE UPDATE, DELETE ON action_log FROM fitlife_app;
-- триггер аудита выполняется с правами владельца
ALTER FUNCTION fn_audit() SECURITY DEFINER;

-- fitlife_readonly: только отчётные представления
GRANT SELECT ON v_revenue_monthly, v_membership_sales, v_trainer_load, v_attendance_heatmap,
                v_expiring_memberships, v_schedule, v_equipment_by_hall TO fitlife_readonly;
GRANT EXECUTE ON FUNCTION fn_attendance(DATE, DATE) TO fitlife_readonly;
ALTER FUNCTION fn_revenue(DATE, DATE) SECURITY DEFINER;
GRANT EXECUTE ON FUNCTION fn_revenue(DATE, DATE) TO fitlife_readonly;
-- представления читают базовые таблицы с правами владельца, прямого доступа к таблицам у роли нет

-- fitlife_backup
GRANT SELECT ON ALL TABLES IN SCHEMA public TO fitlife_backup;
GRANT SELECT ON ALL SEQUENCES IN SCHEMA public TO fitlife_backup;
GRANT INSERT, UPDATE ON backups, action_log TO fitlife_backup;
GRANT USAGE ON SEQUENCE backups_id_seq, action_log_id_seq TO fitlife_backup;

-- функции шифрования недоступны ролям чтения
REVOKE EXECUTE ON FUNCTION fn_decrypt(BYTEA) FROM PUBLIC, fitlife_readonly;
