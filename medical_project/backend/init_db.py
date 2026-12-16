"""Подготовка базы данных без psql.

Создаёт базу (если её нет), таблицы из sql/schema.sql и загружает
тестовые данные из sql/seed.sql. Параметры подключения — из .env.

Запуск из папки medical_project:
    python backend/init_db.py              # таблицы + тестовые данные
    python backend/init_db.py --no-seed    # только пустые таблицы

ВНИМАНИЕ: schema.sql удаляет старые таблицы вместе с данными.
"""

import sys

from psycopg import sql

from config import DB_SETTINGS, SQL_DIR
from db import get_connection


def create_database_if_missing(name):
    """Создать базу name, подключившись к служебной базе postgres."""
    with get_connection(dbname="postgres", autocommit=True) as connection:
        exists = connection.execute(
            "SELECT 1 FROM pg_database WHERE datname = %s", [name]
        ).fetchone()
        if exists:
            print(f"База {name} уже существует")
            return
        connection.execute(
            sql.SQL("CREATE DATABASE {}").format(sql.Identifier(name)))
        print(f"Создана база {name}")


def run_sql_file(file_name):
    """Выполнить SQL-скрипт из папки sql целиком."""
    script = (SQL_DIR / file_name).read_text(encoding="utf-8")
    with get_connection(autocommit=True) as connection:
        connection.execute(script)
    print(f"Выполнен {file_name}")


def main():
    """Подготовить базу: создать, накатить схему и тестовые данные."""
    create_database_if_missing(DB_SETTINGS["dbname"])
    run_sql_file("schema.sql")
    if "--no-seed" not in sys.argv:
        run_sql_file("seed.sql")
    print("База данных готова")


if __name__ == "__main__":
    main()
