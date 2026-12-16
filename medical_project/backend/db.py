"""Подключение к базе данных PostgreSQL."""

import psycopg
from psycopg.rows import dict_row

from config import DB_CONNECT_TIMEOUT, DB_SETTINGS


def get_connection(dbname=None, autocommit=False):
    """
    Функция для открытия подключения к базе данных.
    :param dbname: имя базы; по умолчанию берётся из .env
    :param autocommit: True — каждая команда сразу фиксируется
    :return: подключение psycopg; строки результата — словари
    """
    settings = dict(DB_SETTINGS)
    if dbname:
        settings["dbname"] = dbname
    return psycopg.connect(
        **settings,
        row_factory=dict_row,
        autocommit=autocommit,
        connect_timeout=DB_CONNECT_TIMEOUT,
    )
