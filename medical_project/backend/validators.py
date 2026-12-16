"""Проверка данных, пришедших от пользователя.

Каждая функция validate_* принимает тело запроса (словарь из JSON)
и возвращает очищенные данные. Если данные неверны, она собирает
ВСЕ ошибки сразу и выбрасывает ValidationError: так пользователь
видит все неверные поля за один раз, а API отвечает кодом 400.
"""

import re
from datetime import date, time

from models import Product

# Справочники (их же проверяют ограничения CHECK в sql/schema.sql)
MEAL_TYPES = ("завтрак", "обед", "ужин", "перекус")
SEXES = ("М", "Ж")

POLICY_PATTERN = re.compile(r"^\d{16}$")
MIN_BIRTH_DATE = date(1900, 1, 1)

# Разумные границы для продукта: порция до 5 кг, калорийность до 900
# ккал на 100 г (столько примерно у чистого жира)
MAX_MASS_G = 5000
MAX_KCAL_PER_100G = 900
MAX_PRODUCTS = 50


class ValidationError(Exception):
    """Ошибка проверки данных; errors — словарь «поле: сообщение»."""

    def __init__(self, errors):
        super().__init__("Ошибка в данных")
        self.errors = errors


def _require_body(data):
    """Убедиться, что тело запроса — JSON-объект."""
    if not isinstance(data, dict):
        raise ValidationError({"body": "Ожидается JSON-объект"})


def _text(data, name, max_length, errors, title):
    """Проверить обязательное текстовое поле и вернуть его без пробелов."""
    value = data.get(name)
    if not isinstance(value, str) or not value.strip():
        errors[name] = f"Поле «{title}» обязательно"
        return None
    value = value.strip()
    if len(value) > max_length:
        errors[name] = f"Поле «{title}»: не длиннее {max_length} символов"
        return None
    return value


def _number(value, upper_limit):
    """Вернуть число из value или None, если это не число в (0; limit]."""
    if isinstance(value, bool):
        return None
    if isinstance(value, str):
        value = value.replace(",", ".")
    try:
        number = float(value)
    except (TypeError, ValueError):
        return None
    if not 0 < number <= upper_limit:
        return None
    return number


def _optional_id(data, name, errors):
    """Проверить необязательный идентификатор (целое число > 0)."""
    value = data.get(name)
    if value in (None, ""):
        return None
    try:
        number = int(value)
    except (TypeError, ValueError):
        number = 0
    if number <= 0:
        errors[name] = "Ожидается номер записи (целое число больше 0)"
        return None
    return number


def validate_doctor(data):
    """
    Функция для проверки данных нового врача.
    :param data: словарь с полями full_name, specialty, cabinet,
                 reception_time («ЧЧ:ММ»)
    :return: словарь с проверенными значениями
    """
    _require_body(data)
    errors = {}
    result = {
        "full_name": _text(data, "full_name", 150, errors, "ФИО"),
        "specialty": _text(data, "specialty", 100, errors,
                           "Специальность"),
        "cabinet": _text(data, "cabinet", 10, errors, "Кабинет"),
    }
    try:
        result["reception_time"] = time.fromisoformat(
            str(data.get("reception_time", "")))
    except ValueError:
        errors["reception_time"] = "Время приёма в формате ЧЧ:ММ"
    if errors:
        raise ValidationError(errors)
    return result


def validate_patient(data, today=None):
    """
    Функция для проверки данных нового пациента.
    :param data: словарь с полями full_name, birth_date («ГГГГ-ММ-ДД»),
                 sex («М»/«Ж»), policy_number (16 цифр), doctor_id
    :param today: текущая дата (для проверки «не в будущем»)
    :return: словарь с проверенными значениями
    """
    _require_body(data)
    today = today or date.today()
    errors = {}
    result = {
        "full_name": _text(data, "full_name", 150, errors, "ФИО"),
        "doctor_id": _optional_id(data, "doctor_id", errors),
    }

    try:
        birth_date = date.fromisoformat(str(data.get("birth_date", "")))
    except ValueError:
        errors["birth_date"] = "Дата рождения в формате ГГГГ-ММ-ДД"
    else:
        if not MIN_BIRTH_DATE <= birth_date <= today:
            errors["birth_date"] = (
                "Дата рождения: не раньше 1900 года и не в будущем")
        result["birth_date"] = birth_date

    sex = str(data.get("sex", "")).strip().upper()
    if sex not in SEXES:
        errors["sex"] = "Пол: «М» или «Ж»"
    result["sex"] = sex

    policy = re.sub(r"[\s-]", "", str(data.get("policy_number", "")))
    if not POLICY_PATTERN.match(policy):
        errors["policy_number"] = "Полис ОМС: ровно 16 цифр"
    result["policy_number"] = policy

    if errors:
        raise ValidationError(errors)
    return result


def validate_measurement(data):
    """
    Функция для проверки данных расчёта калорийности.
    :param data: словарь с полями patient_id, doctor_id, meal_type
                 и products — списком словарей
                 {name, mass_g, kcal_per_100g}
    :return: словарь с проверенными значениями; products — список Product
    """
    _require_body(data)
    errors = {}
    result = {
        "patient_id": _optional_id(data, "patient_id", errors),
        "doctor_id": _optional_id(data, "doctor_id", errors),
    }
    if result["patient_id"] is None and "patient_id" not in errors:
        errors["patient_id"] = "Выберите пациента"

    meal_type = data.get("meal_type")
    if meal_type not in MEAL_TYPES:
        errors["meal_type"] = "Тип приёма пищи: " + ", ".join(MEAL_TYPES)
    result["meal_type"] = meal_type

    raw_products = data.get("products")
    products = []
    if not isinstance(raw_products, list) or not raw_products:
        errors["products"] = "Добавьте хотя бы один продукт"
    elif len(raw_products) > MAX_PRODUCTS:
        errors["products"] = f"Не больше {MAX_PRODUCTS} продуктов"
    else:
        for index, item in enumerate(raw_products):
            product = _product(item, index, errors)
            if product:
                products.append(product)
    result["products"] = products

    if errors:
        raise ValidationError(errors)
    return result


def _product(item, index, errors):
    """Проверить один продукт; ошибки пишутся с ключом products[N]."""
    key = f"products[{index}]"
    if not isinstance(item, dict):
        errors[key] = "Продукт должен быть объектом"
        return None

    item_errors = {}
    name = _text(item, "name", 100, item_errors, "Название")
    mass = _number(item.get("mass_g"), MAX_MASS_G)
    if mass is None:
        item_errors["mass_g"] = f"Масса: число от 0 до {MAX_MASS_G} г"
    kcal = _number(item.get("kcal_per_100g"), MAX_KCAL_PER_100G)
    if kcal is None:
        item_errors["kcal_per_100g"] = (
            f"Ккал на 100 г: число от 0 до {MAX_KCAL_PER_100G}")

    if item_errors:
        errors[key] = "; ".join(item_errors.values())
        return None
    return Product(name=name, mass_g=mass, kcal_per_100g=kcal)
