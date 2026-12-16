"""Работа с таблицами базы данных (паттерн «Репозиторий»).

Весь SQL собран здесь. Значения от пользователя никогда не вставляются
в текст запроса: они передаются отдельно через плейсхолдеры %s,
и драйвер psycopg сам защищает их от SQL-инъекций.
"""

from psycopg.types.json import Jsonb

from models import Doctor, Measurement, Patient, Product


def _like_pattern(text):
    """Шаблон для LIKE «содержит text»; % и _ в тексте — обычные символы."""
    escaped = (text.replace("\\", "\\\\")
               .replace("%", "\\%")
               .replace("_", "\\_"))
    return f"%{escaped}%"


class DoctorRepository:
    """Операции с таблицей doctors."""

    COLUMNS = "id, full_name, specialty, cabinet, reception_time"

    def __init__(self, connection):
        self.connection = connection

    def find_all(self, specialty=None):
        """Список врачей; specialty — поиск по части специальности."""
        query = f"SELECT {self.COLUMNS} FROM doctors"
        params = []
        if specialty:
            query += " WHERE lower(specialty) LIKE lower(%s)"
            params.append(_like_pattern(specialty))
        query += " ORDER BY specialty, reception_time, full_name"
        rows = self.connection.execute(query, params).fetchall()
        return [Doctor(**row) for row in rows]

    def find_by_id(self, doctor_id):
        """Врач по номеру или None, если такого нет."""
        row = self.connection.execute(
            f"SELECT {self.COLUMNS} FROM doctors WHERE id = %s",
            [doctor_id],
        ).fetchone()
        return Doctor(**row) if row else None

    def create(self, data):
        """Добавить врача и вернуть его вместе с присвоенным id."""
        row = self.connection.execute(
            "INSERT INTO doctors (full_name, specialty, cabinet,"
            " reception_time) VALUES (%(full_name)s, %(specialty)s,"
            f" %(cabinet)s, %(reception_time)s) RETURNING {self.COLUMNS}",
            data,
        ).fetchone()
        return Doctor(**row)

    def delete(self, doctor_id):
        """Удалить врача; True, если запись была."""
        cursor = self.connection.execute(
            "DELETE FROM doctors WHERE id = %s", [doctor_id])
        return cursor.rowcount > 0


class PatientRepository:
    """Операции с таблицей patients."""

    SELECT = (
        "SELECT p.id, p.full_name, p.birth_date, p.sex, p.policy_number,"
        " p.doctor_id, d.full_name AS doctor_name"
        " FROM patients p LEFT JOIN doctors d ON d.id = p.doctor_id"
    )

    def __init__(self, connection):
        self.connection = connection

    def find_all(self, doctor_id=None):
        """Список пациентов; doctor_id — только пациенты этого врача."""
        query = self.SELECT
        params = []
        if doctor_id:
            query += " WHERE p.doctor_id = %s"
            params.append(doctor_id)
        query += " ORDER BY p.full_name"
        rows = self.connection.execute(query, params).fetchall()
        return [Patient(**row) for row in rows]

    def find_by_id(self, patient_id):
        """Пациент по номеру или None."""
        row = self.connection.execute(
            self.SELECT + " WHERE p.id = %s", [patient_id]).fetchone()
        return Patient(**row) if row else None

    def create(self, data):
        """Добавить пациента и вернуть его (с ФИО лечащего врача)."""
        row = self.connection.execute(
            "INSERT INTO patients (full_name, birth_date, sex,"
            " policy_number, doctor_id) VALUES (%(full_name)s,"
            " %(birth_date)s, %(sex)s, %(policy_number)s, %(doctor_id)s)"
            " RETURNING id",
            data,
        ).fetchone()
        return self.find_by_id(row["id"])

    def delete(self, patient_id):
        """Удалить пациента (его расчёты удалит ON DELETE CASCADE)."""
        cursor = self.connection.execute(
            "DELETE FROM patients WHERE id = %s", [patient_id])
        return cursor.rowcount > 0


class MeasurementRepository:
    """Операции с таблицей measurements."""

    SELECT = (
        "SELECT m.id, m.patient_id, m.doctor_id, m.meal_type, m.products,"
        " m.total_kcal, m.measured_at,"
        " p.full_name AS patient_name, d.full_name AS doctor_name"
        " FROM measurements m"
        " JOIN patients p ON p.id = m.patient_id"
        " LEFT JOIN doctors d ON d.id = m.doctor_id"
    )

    def __init__(self, connection):
        self.connection = connection

    @staticmethod
    def _to_model(row):
        """Строка БД -> Measurement; JSON продуктов -> список Product."""
        row = dict(row)
        row["products"] = [Product(**item) for item in row["products"]]
        return Measurement(**row)

    def find_all(self, patient_id=None):
        """История расчётов, новые сверху; patient_id — один пациент."""
        query = self.SELECT
        params = []
        if patient_id:
            query += " WHERE m.patient_id = %s"
            params.append(patient_id)
        query += " ORDER BY m.measured_at DESC, m.id DESC"
        rows = self.connection.execute(query, params).fetchall()
        return [self._to_model(row) for row in rows]

    def find_by_id(self, measurement_id):
        """Расчёт по номеру или None."""
        row = self.connection.execute(
            self.SELECT + " WHERE m.id = %s", [measurement_id]).fetchone()
        return self._to_model(row) if row else None

    def create(self, patient_id, doctor_id, meal_type, products, total):
        """Сохранить расчёт и вернуть его с ФИО пациента и врача."""
        row = self.connection.execute(
            "INSERT INTO measurements (patient_id, doctor_id, meal_type,"
            " products, total_kcal) VALUES (%s, %s, %s, %s, %s)"
            " RETURNING id",
            [patient_id, doctor_id, meal_type,
             Jsonb([product.to_dict() for product in products]), total],
        ).fetchone()
        return self.find_by_id(row["id"])

    def delete(self, measurement_id):
        """Удалить расчёт; True, если запись была."""
        cursor = self.connection.execute(
            "DELETE FROM measurements WHERE id = %s", [measurement_id])
        return cursor.rowcount > 0
