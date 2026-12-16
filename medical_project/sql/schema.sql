-- =====================================================================
-- Информационная система «Калорийность питания пациентов» (вариант 11)
-- Схема базы данных PostgreSQL: три связанные таблицы
--   doctors       — врачи
--   patients      — пациенты
--   measurements  — результаты расчётов калорийности приёма пищи
--
-- Запуск:  psql -U postgres -d medical_project -f sql/schema.sql
-- Скрипт можно запускать повторно: старые таблицы удаляются.
-- =====================================================================

DROP TABLE IF EXISTS measurements;
DROP TABLE IF EXISTS patients;
DROP TABLE IF EXISTS doctors;


-- ---------------------------------------------------------------------
-- Врачи
-- ---------------------------------------------------------------------
CREATE TABLE doctors (
    id              SERIAL       PRIMARY KEY,
    full_name       VARCHAR(150) NOT NULL
                    CHECK (length(trim(full_name)) > 0),
    specialty       VARCHAR(100) NOT NULL
                    CHECK (length(trim(specialty)) > 0),
    cabinet         VARCHAR(10)  NOT NULL,
    reception_time  TIME         NOT NULL,
    created_at      TIMESTAMP    NOT NULL DEFAULT now()
);

COMMENT ON TABLE  doctors                IS 'Врачи';
COMMENT ON COLUMN doctors.full_name      IS 'ФИО врача';
COMMENT ON COLUMN doctors.specialty      IS 'Специальность (по ней работает поиск)';
COMMENT ON COLUMN doctors.cabinet        IS 'Номер кабинета';
COMMENT ON COLUMN doctors.reception_time IS 'Время начала приёма';


-- ---------------------------------------------------------------------
-- Пациенты
-- ---------------------------------------------------------------------
CREATE TABLE patients (
    id             SERIAL       PRIMARY KEY,
    full_name      VARCHAR(150) NOT NULL
                   CHECK (length(trim(full_name)) > 0),
    birth_date     DATE         NOT NULL
                   CHECK (birth_date >= DATE '1900-01-01'),
    sex            CHAR(1)      NOT NULL
                   CHECK (sex IN ('М', 'Ж')),
    -- Единый номер полиса ОМС: ровно 16 цифр
    policy_number  CHAR(16)     NOT NULL UNIQUE
                   CHECK (policy_number ~ '^[0-9]{16}$'),
    -- Лечащий врач. Если врача удалили, пациент остаётся без врача.
    doctor_id      INTEGER
                   REFERENCES doctors (id) ON DELETE SET NULL,
    created_at     TIMESTAMP    NOT NULL DEFAULT now()
);

COMMENT ON TABLE  patients               IS 'Пациенты';
COMMENT ON COLUMN patients.sex           IS 'Пол: М или Ж';
COMMENT ON COLUMN patients.policy_number IS 'Единый номер полиса ОМС (16 цифр)';
COMMENT ON COLUMN patients.doctor_id     IS 'Лечащий врач';


-- ---------------------------------------------------------------------
-- Результаты расчётов калорийности
-- Одна строка — один приём пищи. Состав блюда хранится в поле
-- products как JSON-массив:
--   [{"name": "Гречка", "mass_g": 150, "kcal_per_100g": 110}, ...]
-- Итог считает бэкенд: сумма (mass_g * kcal_per_100g / 100).
-- ---------------------------------------------------------------------
CREATE TABLE measurements (
    id           SERIAL       PRIMARY KEY,
    -- Если удалить пациента, удаляются и все его расчёты
    patient_id   INTEGER      NOT NULL
                 REFERENCES patients (id) ON DELETE CASCADE,
    -- Врач, который сделал расчёт
    doctor_id    INTEGER
                 REFERENCES doctors (id) ON DELETE SET NULL,
    meal_type    VARCHAR(10)  NOT NULL
                 CHECK (meal_type IN ('завтрак', 'обед', 'ужин', 'перекус')),
    products     JSONB        NOT NULL
                 CHECK (jsonb_typeof(products) = 'array'
                        AND jsonb_array_length(products) > 0),
    total_kcal   NUMERIC(8, 1) NOT NULL
                 CHECK (total_kcal > 0),
    measured_at  TIMESTAMP    NOT NULL DEFAULT now()
);

COMMENT ON TABLE  measurements             IS 'Результаты расчётов калорийности приёма пищи';
COMMENT ON COLUMN measurements.meal_type   IS 'Тип приёма пищи (справочник)';
COMMENT ON COLUMN measurements.products    IS 'Состав блюда: name, mass_g, kcal_per_100g';
COMMENT ON COLUMN measurements.total_kcal  IS 'Суммарная калорийность, ккал';
COMMENT ON COLUMN measurements.measured_at IS 'Дата и время расчёта';


-- Индексы для частых запросов: история пациента и поиск по специальности
CREATE INDEX idx_measurements_patient ON measurements (patient_id);
CREATE INDEX idx_patients_doctor      ON patients (doctor_id);
CREATE INDEX idx_doctors_specialty    ON doctors (lower(specialty));
