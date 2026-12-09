"""Учебная программа для расчёта калорийности приёма пищи.

Пользователь по очереди вводит продукты: название, массу порции
в граммах и калорийность на 100 г. Программа считает калорийность
каждого продукта и суммарную калорийность всего приёма пищи.
"""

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


def read_positive_number(prompt):
    """
    Функция для ввода положительного числа с повторным запросом.
    :param prompt: текст приглашения для пользователя
    :return: введённое положительное число
    """
    while True:
        text = input(prompt).replace(",", ".")
        try:
            value = float(text)
        except ValueError:
            print("Ошибка: введите число, например 150 или 52.5")
            continue

        # Нулевая или отрицательная масса и калорийность не имеют
        # физического смысла, поэтому такие значения не принимаем.
        if value <= 0:
            print("Ошибка: значение должно быть больше нуля")
            continue
        return value


if __name__ == "__main__":
    print("Программа для расчёта калорийности приёма пищи")
    print("Чтобы закончить ввод, оставьте название продукта пустым")

    products = []
    while True:
        name = input("\nПродукт (или Enter для завершения): ").strip()
        if not name:
            break
        mass = read_positive_number("Масса (г): ")
        kcal_per_100g = read_positive_number("Ккал на 100 г: ")
        products.append((name, mass, kcal_per_100g))

        kcal = calculate_product_calories(mass, kcal_per_100g)
        subtotal = calculate_total_calories(products)
        print(f"{name}: {kcal:.1f} ккал, итого пока: {subtotal:.1f} ккал")

    if not products:
        print("\nНе введено ни одного продукта")
    else:
        print("\nСостав приёма пищи:")
        for name, mass, kcal_per_100g in products:
            kcal = calculate_product_calories(mass, kcal_per_100g)
            print(f"  {name}: {mass:g} г — {kcal:.1f} ккал")

        total = calculate_total_calories(products)

        print(f"\nСуммарная калорийность: {total:.1f} ккал")

    # При запуске двойным щелчком в Windows окно консоли закрывается
    # сразу после завершения программы, поэтому ждём нажатия Enter.
    input("\nНажмите Enter, чтобы выйти...")
