# Информационная система «Калорийность питания пациентов» (Вариант 11)

Развитие консольного калькулятора калорийности (`../calories.py`)
в информационную систему с фронтендом, бэкендом и базой данных.

Врач ведёт список пациентов и для каждого пациента рассчитывает
калорийность приёма пищи: вводит продукты (название, масса в граммах,
калорийность на 100 г), система считает итог и сохраняет результат
в базу данных.

> Проект в разработке: фронтенд и диаграммы будут добавлены позже.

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
│   ├── app.py                # адреса API и обработка ошибок
│   ├── calculator.py         # расчёт калорийности (из задания 1)
│   ├── config.py             # настройки из .env
│   ├── db.py                 # подключение к PostgreSQL
│   ├── init_db.py            # создание базы без psql
│   ├── models.py             # Doctor, Patient, Product, Measurement
│   ├── repositories.py       # SQL-запросы к таблицам
│   └── validators.py         # проверка входных данных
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

## Установка и запуск

1. Установите Python 3.10+ и PostgreSQL 14+.
2. Перейдите в папку проекта и установите зависимости:

   ```bash
   cd medical_project
   python -m venv venv
   venv\Scripts\activate          # Windows
   source venv/bin/activate       # Linux/macOS
   pip install -r requirements.txt
   ```

3. Скопируйте `.env.example` в `.env` и впишите свой пароль
   от PostgreSQL в `DB_PASSWORD`.
4. Создайте базу, таблицы и тестовые данные:

   ```bash
   python backend/init_db.py
   ```

5. Запустите сервер:

   ```bash
   python backend/app.py
   ```

6. Откройте в браузере http://localhost:5000
   (проверка связи с базой: http://localhost:5000/api/health).

## API

Все ответы в формате JSON. Ошибка всегда имеет вид
`{"error": "текст", "details": {"поле": "что не так"}}`.

| Метод | Адрес | Что делает | Успех |
| --- | --- | --- | --- |
| GET | `/api/health` | Проверка сервера и базы данных | 200 |
| GET | `/api/dictionaries` | Справочники: типы приёма пищи, пол | 200 |
| GET | `/api/doctors?specialty=терап` | Врачи; поиск по части специальности | 200 |
| POST | `/api/doctors` | Добавить врача | 201 |
| DELETE | `/api/doctors/{id}` | Удалить врача | 204 |
| GET | `/api/patients?doctor_id=1` | Пациенты; фильтр по врачу | 200 |
| POST | `/api/patients` | Добавить пациента | 201 |
| DELETE | `/api/patients/{id}` | Удалить пациента и его расчёты | 204 |
| GET | `/api/measurements?patient_id=1` | История расчётов; фильтр по пациенту | 200 |
| POST | `/api/measurements` | Рассчитать калорийность и сохранить | 201 |
| DELETE | `/api/measurements/{id}` | Удалить расчёт | 204 |

Пример запроса на расчёт (итог считает сервер, в ответе — калорийность
каждого продукта и `total_kcal`):

```json
POST /api/measurements
{
  "patient_id": 1,
  "doctor_id": 1,
  "meal_type": "обед",
  "products": [
    {"name": "Гречка", "mass_g": 150, "kcal_per_100g": 110},
    {"name": "Курица", "mass_g": 120.5, "kcal_per_100g": 113}
  ]
}
```

Ответ `201`: `... "total_kcal": 301.2 ...`

Коды ошибок:

| Код | Когда |
| --- | --- |
| 400 | Неверные данные (пустое поле, полис не из 16 цифр, масса ≤ 0, несуществующий врач или пациент) |
| 404 | Запись или адрес не найдены |
| 405 | Метод не поддерживается для адреса |
| 409 | Пациент с таким полисом ОМС уже есть |
| 503 | База данных недоступна — повторить позже |
| 500 | Непредвиденная ошибка сервера |

## Проверка стиля

```bash
flake8 backend
```

### Создание базы через psql

Вместо `init_db.py` можно выполнить SQL-скрипты вручную:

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
