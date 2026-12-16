-- =====================================================================
-- Примеры запросов к базе (вариант 11)
-- Запускать после schema.sql и seed.sql:
--   psql -U postgres -d medical_project -f sql/queries.sql
-- Изменяющие запросы (UPDATE, DELETE) выполняются внутри транзакции
-- с ROLLBACK, поэтому тестовые данные после скрипта не меняются.
-- =====================================================================


-- ---------------------------------------------------------------------
-- 1. CRUD: Create, Read, Update, Delete
--    Create -> INSERT, Read -> SELECT, Update -> UPDATE, Delete -> DELETE
-- ---------------------------------------------------------------------
BEGIN;

-- Create: добавить врача
INSERT INTO doctors (full_name, specialty, cabinet, reception_time)
VALUES ('Лебедев Артём Олегович', 'Кардиолог', '401', '11:00')
RETURNING id, full_name, specialty;

-- Read: поиск врачей по специальности без учёта регистра
-- (так же ищет фронтенд из методички по JavaScript)
SELECT full_name, cabinet, reception_time
FROM doctors
WHERE lower(specialty) LIKE lower('%терапевт%')
ORDER BY reception_time;

-- Update: перенести приём. WHERE обязателен, иначе изменятся ВСЕ врачи
UPDATE doctors
SET reception_time = '12:00'
WHERE full_name = 'Лебедев Артём Олегович';

-- Delete: удалить врача. WHERE обязателен, иначе удалятся ВСЕ врачи
DELETE FROM doctors
WHERE full_name = 'Лебедев Артём Олегович';

ROLLBACK;


-- ---------------------------------------------------------------------
-- 2. INNER JOIN: история расчётов с ФИО пациента и врача
--    Попадают только строки, у которых нашлась пара во всех таблицах
-- ---------------------------------------------------------------------
SELECT m.measured_at,
       p.full_name  AS patient,
       d.full_name  AS doctor,
       m.meal_type,
       m.total_kcal
FROM measurements m
JOIN patients p ON p.id = m.patient_id
JOIN doctors  d ON d.id = m.doctor_id
ORDER BY m.measured_at;


-- ---------------------------------------------------------------------
-- 3. LEFT JOIN против INNER JOIN
--    LEFT JOIN показывает ВСЕХ пациентов, даже без расчётов и без врача
--    (у них в правых столбцах будет NULL). INNER JOIN таких отбросит:
--    Зайцевой И. П. (нет врача и нет расчётов) в нём не будет.
-- ---------------------------------------------------------------------
SELECT p.full_name          AS patient,
       d.full_name          AS doctor,
       count(m.id)          AS meals
FROM patients p
LEFT JOIN doctors      d ON d.id = p.doctor_id
LEFT JOIN measurements m ON m.patient_id = p.id
GROUP BY p.id, p.full_name, d.full_name
ORDER BY p.full_name;


-- ---------------------------------------------------------------------
-- 4. GROUP BY и агрегатные функции
-- ---------------------------------------------------------------------

-- 4.1. Суммарная и средняя калорийность по каждому пациенту за день
SELECT p.full_name,
       m.measured_at::date        AS day,
       count(*)                   AS meals,
       sum(m.total_kcal)          AS total_kcal,
       round(avg(m.total_kcal), 1) AS avg_kcal_per_meal
FROM measurements m
JOIN patients p ON p.id = m.patient_id
GROUP BY p.full_name, m.measured_at::date
ORDER BY day, p.full_name;

-- 4.2. Средняя калорийность по типу приёма пищи
SELECT meal_type,
       count(*)                 AS meals,
       round(avg(total_kcal), 1) AS avg_kcal,
       max(total_kcal)          AS max_kcal
FROM measurements
GROUP BY meal_type
ORDER BY avg_kcal DESC;

-- 4.3. Нагрузка врачей: сколько пациентов закреплено (HAVING — фильтр
--      уже после группировки)
SELECT d.full_name, d.specialty, count(p.id) AS patients
FROM doctors d
LEFT JOIN patients p ON p.doctor_id = d.id
GROUP BY d.id, d.full_name, d.specialty
HAVING count(p.id) > 0
ORDER BY patients DESC;


-- ---------------------------------------------------------------------
-- 5. Работа с составом блюда (JSONB): разворачиваем массив продуктов
--    и пересчитываем итог — он должен совпасть с total_kcal
-- ---------------------------------------------------------------------
SELECT m.id,
       m.total_kcal,
       round(sum((item ->> 'mass_g')::numeric
                 * (item ->> 'kcal_per_100g')::numeric / 100), 1)
           AS recalculated_kcal
FROM measurements m
CROSS JOIN LATERAL jsonb_array_elements(m.products) AS item
GROUP BY m.id, m.total_kcal
ORDER BY m.id;

-- Самые калорийные продукты во всех расчётах
SELECT item ->> 'name'                                   AS product,
       (item ->> 'mass_g')::numeric                      AS mass_g,
       round((item ->> 'mass_g')::numeric
             * (item ->> 'kcal_per_100g')::numeric / 100, 1) AS kcal
FROM measurements m
CROSS JOIN LATERAL jsonb_array_elements(m.products) AS item
ORDER BY kcal DESC
LIMIT 5;


-- ---------------------------------------------------------------------
-- 6. Ссылочная целостность и ON DELETE CASCADE
-- ---------------------------------------------------------------------
BEGIN;

-- У пациента с id = 1 три расчёта
SELECT count(*) AS before_delete FROM measurements WHERE patient_id = 1;

-- Удаляем пациента: его расчёты удаляются автоматически (CASCADE)
DELETE FROM patients WHERE id = 1;
SELECT count(*) AS after_delete FROM measurements WHERE patient_id = 1;

-- Удаляем врача: пациенты и расчёты остаются, doctor_id = NULL
-- (ON DELETE SET NULL)
DELETE FROM doctors WHERE id = 3;
SELECT full_name, doctor_id FROM patients WHERE full_name LIKE 'Соколов%';

ROLLBACK;

-- Нарушение внешнего ключа: пациента с id = 999 нет, поэтому СУБД
-- отклонит запрос с ошибкой foreign_key_violation (раскомментируйте,
-- чтобы проверить):
-- INSERT INTO measurements (patient_id, meal_type, products, total_kcal)
-- VALUES (999, 'обед', '[{"name": "Суп", "mass_g": 300,
--         "kcal_per_100g": 40}]', 120);
