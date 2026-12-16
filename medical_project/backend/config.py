"""Настройки приложения.

Параметры подключения к базе данных не хранятся в коде: они читаются
из файла .env в корне medical_project (образец — .env.example).
"""

import os
from pathlib import Path

from dotenv import load_dotenv

PROJECT_DIR = Path(__file__).resolve().parent.parent
FRONTEND_DIR = PROJECT_DIR / "frontend"
SQL_DIR = PROJECT_DIR / "sql"

load_dotenv(PROJECT_DIR / ".env")

DB_SETTINGS = {
    "host": os.getenv("DB_HOST", "localhost"),
    "port": int(os.getenv("DB_PORT", "5432")),
    "dbname": os.getenv("DB_NAME", "medical_project"),
    "user": os.getenv("DB_USER", "postgres"),
    "password": os.getenv("DB_PASSWORD", ""),
}

FLASK_PORT = int(os.getenv("FLASK_PORT", "5000"))

# Сколько секунд ждать ответа PostgreSQL, прежде чем вернуть ошибку 503
DB_CONNECT_TIMEOUT = 3
