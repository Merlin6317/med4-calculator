"""Модели предметной области: врач, пациент, продукт, расчёт.

Каждая модель соответствует таблице базы данных (Product — элементу
поля measurements.products) и умеет превращаться в словарь для JSON.
"""

from dataclasses import dataclass, field
from datetime import date, datetime, time
from decimal import Decimal

from calculator import calculate_product_calories, round_kcal


@dataclass
class Doctor:
    """Врач (таблица doctors)."""

    id: int
    full_name: str
    specialty: str
    cabinet: str
    reception_time: time

    def to_dict(self):
        """Вернуть данные врача в виде словаря для ответа API."""
        return {
            "id": self.id,
            "full_name": self.full_name,
            "specialty": self.specialty,
            "cabinet": self.cabinet,
            "reception_time": self.reception_time.strftime("%H:%M"),
        }


@dataclass
class Patient:
    """Пациент (таблица patients)."""

    id: int
    full_name: str
    birth_date: date
    sex: str
    policy_number: str
    doctor_id: int | None = None
    doctor_name: str | None = None

    def age(self, today=None):
        """Вернуть полное число лет пациента на дату today."""
        today = today or date.today()
        had_birthday = (today.month, today.day) >= (
            self.birth_date.month, self.birth_date.day)
        return today.year - self.birth_date.year - (not had_birthday)

    def to_dict(self):
        """Вернуть данные пациента в виде словаря для ответа API."""
        return {
            "id": self.id,
            "full_name": self.full_name,
            "birth_date": self.birth_date.isoformat(),
            "age": self.age(),
            "sex": self.sex,
            "policy_number": self.policy_number,
            "doctor_id": self.doctor_id,
            "doctor_name": self.doctor_name,
        }


@dataclass
class Product:
    """Продукт в составе приёма пищи."""

    name: str
    mass_g: float
    kcal_per_100g: float

    @property
    def kcal(self):
        """Калорийность порции продукта, ккал."""
        return calculate_product_calories(self.mass_g, self.kcal_per_100g)

    def as_tuple(self):
        """Кортеж (название, масса, ккал на 100 г) — формат задания 1."""
        return self.name, self.mass_g, self.kcal_per_100g

    def to_dict(self):
        """Вернуть продукт в виде словаря (так он хранится в JSONB)."""
        return {
            "name": self.name,
            "mass_g": self.mass_g,
            "kcal_per_100g": self.kcal_per_100g,
        }


@dataclass
class Measurement:
    """Результат расчёта калорийности приёма пищи (measurements)."""

    id: int
    patient_id: int
    doctor_id: int | None
    meal_type: str
    total_kcal: Decimal
    measured_at: datetime
    products: list[Product] = field(default_factory=list)
    patient_name: str | None = None
    doctor_name: str | None = None

    def to_dict(self):
        """Вернуть расчёт в виде словаря для ответа API."""
        return {
            "id": self.id,
            "patient_id": self.patient_id,
            "patient_name": self.patient_name,
            "doctor_id": self.doctor_id,
            "doctor_name": self.doctor_name,
            "meal_type": self.meal_type,
            "products": [
                {**product.to_dict(), "kcal": float(round_kcal(product.kcal))}
                for product in self.products
            ],
            "total_kcal": float(self.total_kcal),
            "measured_at": self.measured_at.isoformat(timespec="minutes"),
        }
