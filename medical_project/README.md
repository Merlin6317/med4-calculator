# Информационная система «Калорийность питания пациентов» (Вариант 11)

Развитие консольного калькулятора калорийности (`../calories.py`)
в информационную систему с фронтендом, бэкендом и базой данных.

Врач ведёт список пациентов и для каждого пациента рассчитывает
калорийность приёма пищи: вводит продукты (название, масса в граммах,
калорийность на 100 г), система считает итог и сохраняет результат
в базу данных.

> Проект в разработке. Разделы «Установка», «Запуск» и «API»
> будут дополнены по мере готовности бэкенда и фронтенда.

## Технологии

| Слой | Технология |
| --- | --- |
| База данных | PostgreSQL |
| Бэкенд | Python 3, Flask, psycopg 3 |
| Фронтенд | HTML, CSS, JavaScript (без фреймворков) |
| Диаграммы | PlantUML |
| Проверка стиля | flake8 (PEP 8) |

## Структура проекта

```
medical_project/
├── backend/                  # Flask-приложение (REST API)
├── frontend/                 # index.html, style.css, script.js
├── sql/
│   ├── schema.sql            # создание таблиц
│   ├── seed.sql              # тестовые данные
│   └── queries.sql           # примеры запросов (CRUD, JOIN, GROUP BY)
├── diagrams/
│   ├── class_diagram.puml
│   ├── class_diagram.png
│   ├── sequence_diagram.puml
│   └── sequence_diagram.png
├── .env.example              # пример настроек подключения к БД
├── .gitignore
├── README.md
└── requirements.txt
```

## База данных

Три связанные таблицы:

| Таблица | Что хранит |
| --- | --- |
| `doctors` | Врачи: ФИО, специальность, кабинет, время приёма |
| `patients` | Пациенты: ФИО, дата рождения, пол, полис ОМС, лечащий врач |
| `measurements` | Результаты расчётов: пациент, врач, тип приёма пищи, состав блюда, итоговая калорийность |

Одна строка `measurements` — один приём пищи. Состав блюда хранится
в поле `products` (тип JSONB) как список продуктов.

Связи и целостность:

* `patients.doctor_id` → `doctors.id`, `ON DELETE SET NULL`: если врача
  удалили, пациент остаётся без лечащего врача;
* `measurements.patient_id` → `patients.id`, `ON DELETE CASCADE`: если
  удалили пациента, удаляются и его расчёты;
* `measurements.doctor_id` → `doctors.id`, `ON DELETE SET NULL`;
* проверки (`CHECK`): полис ОМС ровно 16 цифр и уникален, пол «М» / «Ж»,
  тип приёма пищи из справочника (завтрак, обед, ужин, перекус),
  состав блюда не пустой, итоговая калорийность больше нуля.

### Создание базы

```bash
createdb -U postgres medical_project
psql -U postgres -d medical_project -f sql/schema.sql
psql -U postgres -d medical_project -f sql/seed.sql
```

Примеры запросов (CRUD, INNER/LEFT JOIN, GROUP BY, каскадное удаление):

```bash
psql -U postgres -d medical_project -f sql/queries.sql
```

В Windows, если `psql` не находится, используйте полный путь, например
`"C:\Program Files\PostgreSQL\16\bin\psql.exe"`, или SQL Shell (psql)
из меню «Пуск».

## Автор

Фокеев Павел Владимирович
