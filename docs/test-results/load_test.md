# Протокол нагрузочного тестирования FitLife

Дата прогона: 2026-11-19T19:37:32. Стенд: Docker Desktop (Windows 11), PostgreSQL 16, core-api (uvicorn, 2 процесса).

| № | Сценарий | Целевое значение | Результат | Вывод |
|---|---|---|---|---|
| 1 | Импорт 10 000 клиентов из CSV одной транзакцией | ≤ 30 с | 23.85 с, загружено 10000 | выполнено |
| 2 | Объём журнала посещений | ≥ 100 000 | 100000 записей | выполнено |
| 3 | Открытие реестра посещений, 50 строк (p95) | ≤ 300 мс | p50 85.1 мс, p95 90.0 мс | выполнено |
| 4 | Поиск по реестру посещений (p95) | ≤ 300 мс | p50 65.9 мс, p95 70.0 мс | выполнено |
| 5 | 20 параллельных пользователей × 25 запросов | 0 ошибок | 500 запросов, ошибок 0, 83.5 запр./с, p95 186.2 мс | выполнено |
| 6 | Пакетная процедура обновления статусов абонементов | ≤ 2 с | 0.002 с | выполнено |

## План выполнения запроса реестра посещений (EXPLAIN ANALYZE)

```
Limit (actual time=77.439..77.446 rows=50 loops=1)
  ->  Sort (actual time=77.437..77.442 rows=50 loops=1)
        Sort Key: v.checkin_at DESC NULLS LAST, v.id DESC
        Sort Method: top-N heapsort  Memory: 37kB
        ->  Hash Join (actual time=6.178..63.669 rows=100000 loops=1)
              Hash Cond: (m.membership_type_id = mt.id)
              ->  Hash Join (actual time=6.159..32.441 rows=100000 loops=1)
                    Hash Cond: (v.membership_id = m.id)
                    ->  Hash Join (actual time=6.016..22.289 rows=100000 loops=1)
                          Hash Cond: (v.client_id = c.id)
                          ->  Seq Scan on visits v (actual time=0.002..4.455 rows=100000 loops=1)
                          ->  Hash (actual time=6.002..6.002 rows=20352 loops=1)
                                Buckets: 32768 (originally 16384)  Batches: 1 (originally 1)  Memory Usage: 1923kB
                                ->  Seq Scan on clients c (actual time=0.003..2.255 rows=20352 loops=1)
                    ->  Hash (actual time=0.140..0.141 rows=938 loops=1)
                          Buckets: 1024  Batches: 1  Memory Usage: 45kB
                          ->  Seq Scan on memberships m (actual time=0.002..0.081 rows=938 loops=1)
              ->  Hash (actual time=0.008..0.008 rows=8 loops=1)
                    Buckets: 1024  Batches: 1  Memory Usage: 9kB
                    ->  Seq Scan on membership_types mt (actual time=0.005..0.006 rows=8 loops=1)
Planning Time: 0.459 ms
Execution Time: 77.479 ms
```
