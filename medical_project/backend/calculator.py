"""Расчёт калорийности приёма пищи.

Функции calculate_product_calories и calculate_total_calories перенесены
без изменений из консольной программы calories.py (задание 1).
Добавлено только округление итога для хранения в базе данных.
"""

from decimal import ROUND_HALF_UP, Decimal

# Калорийность на этикетках продуктов указывается на 100 г,
# поэтому массу порции нужно делить на это значение.
GRAMS_PER_PORTION_UNIT = 100


def calculate_product_calories(mass, kcal_per_100g):
    """
    Функция для расчёта калорийности одного продукта.
    :param mass: масса порции в граммах
    :param kcal_per_100g: калорийность продукта на 100 г (ккал)
    :return: калорийность порции (число с плавающей точкой)
    """
    return mass * kcal_per_100g / GRAMS_PER_PORTION_UNIT


def calculate_total_calories(products):
    """
    Функция для расчёта суммарной калорийности приёма пищи.
    :param products: список кортежей (название, масса, ккал на 100 г)
    :return: суммарная калорийность всех продуктов (ккал)
    """
    total = 0
    for _, mass, kcal_per_100g in products:
        total += calculate_product_calories(mass, kcal_per_100g)
    return total


def round_kcal(value):
    """
    Функция для округления калорийности до 0,1 ккал.
    Округление «как в школе» (0,05 -> 0,1), а не банковское.
    :param value: калорийность (число)
    :return: Decimal с одним знаком после запятой
    """
    return Decimal(str(value)).quantize(Decimal("0.1"), ROUND_HALF_UP)
