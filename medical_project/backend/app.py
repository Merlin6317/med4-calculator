"""REST API информационной системы «Калорийность питания пациентов».

Запуск из папки medical_project:
    python backend/app.py
После запуска интерфейс открывается по адресу http://localhost:5000,
а API доступно по адресам /api/...
"""

import psycopg
from flask import Flask, jsonify, request
from werkzeug.exceptions import HTTPException

from calculator import calculate_total_calories, round_kcal
from config import FLASK_PORT, FRONTEND_DIR
from db import get_connection
from repositories import (DoctorRepository, MeasurementRepository,
                          PatientRepository)
from validators import (MEAL_TYPES, SEXES, ValidationError, validate_doctor,
                        validate_measurement, validate_patient)


# Тексты стандартных ошибок Flask на русском
HTTP_MESSAGES = {
    404: "Адрес не найден",
    405: "Этот метод не поддерживается для данного адреса",
}


class NotFoundError(Exception):
    """Запрошенной записи нет в базе данных (ответ 404)."""


def error_response(status, message, details=None):
    """Единый формат ошибки: {"error": "...", "details": {...}}."""
    body = {"error": message}
    if details:
        body["details"] = details
    return jsonify(body), status


def create_app():
    """Создать и настроить Flask-приложение."""
    app = Flask(__name__, static_folder=str(FRONTEND_DIR),
                static_url_path="")
    # Кириллица в JSON без \u-последовательностей, поля в исходном порядке
    app.json.ensure_ascii = False
    app.json.sort_keys = False

    register_routes(app)
    register_error_handlers(app)
    return app


def register_routes(app):
    """Подключить все адреса API."""

    @app.get("/")
    def index():
        """Главная страница — интерфейс из папки frontend."""
        return app.send_static_file("index.html")

    @app.get("/api/health")
    def health():
        """Проверка, что сервер работает и видит базу данных."""
        with get_connection() as connection:
            connection.execute("SELECT 1")
        return jsonify({"status": "ok", "database": "ok"})

    @app.get("/api/dictionaries")
    def dictionaries():
        """Справочники для выпадающих списков интерфейса."""
        return jsonify({"meal_types": MEAL_TYPES, "sexes": SEXES})

    # ----------------------------- Врачи ------------------------------

    @app.get("/api/doctors")
    def list_doctors():
        """Список врачей; ?specialty=... — поиск по специальности."""
        specialty = request.args.get("specialty", "").strip()
        with get_connection() as connection:
            doctors = DoctorRepository(connection).find_all(specialty)
        return jsonify([doctor.to_dict() for doctor in doctors])

    @app.post("/api/doctors")
    def create_doctor():
        """Добавить врача."""
        data = validate_doctor(request.get_json(silent=True))
        with get_connection() as connection:
            doctor = DoctorRepository(connection).create(data)
        return jsonify(doctor.to_dict()), 201

    @app.delete("/api/doctors/<int:doctor_id>")
    def delete_doctor(doctor_id):
        """Удалить врача; его пациенты остаются без лечащего врача."""
        with get_connection() as connection:
            if not DoctorRepository(connection).delete(doctor_id):
                raise NotFoundError(f"Врач с id={doctor_id} не найден")
        return "", 204

    # ---------------------------- Пациенты ----------------------------

    @app.get("/api/patients")
    def list_patients():
        """Список пациентов; ?doctor_id=... — пациенты одного врача."""
        doctor_id = request.args.get("doctor_id", type=int)
        with get_connection() as connection:
            patients = PatientRepository(connection).find_all(doctor_id)
        return jsonify([patient.to_dict() for patient in patients])

    @app.post("/api/patients")
    def create_patient():
        """Добавить пациента."""
        data = validate_patient(request.get_json(silent=True))
        with get_connection() as connection:
            patient = PatientRepository(connection).create(data)
        return jsonify(patient.to_dict()), 201

    @app.delete("/api/patients/<int:patient_id>")
    def delete_patient(patient_id):
        """Удалить пациента вместе со всеми его расчётами."""
        with get_connection() as connection:
            if not PatientRepository(connection).delete(patient_id):
                raise NotFoundError(f"Пациент с id={patient_id} не найден")
        return "", 204

    # ----------------------------- Расчёты ----------------------------

    @app.get("/api/measurements")
    def list_measurements():
        """История расчётов; ?patient_id=... — одного пациента."""
        patient_id = request.args.get("patient_id", type=int)
        with get_connection() as connection:
            items = MeasurementRepository(connection).find_all(patient_id)
        return jsonify([item.to_dict() for item in items])

    @app.post("/api/measurements")
    def create_measurement():
        """Рассчитать калорийность приёма пищи и сохранить результат.

        Итог считает сервер (функции из задания 1), а не браузер:
        так в базу не попадёт неверная сумма.
        """
        data = validate_measurement(request.get_json(silent=True))
        products = data["products"]
        total = round_kcal(calculate_total_calories(
            [product.as_tuple() for product in products]))

        with get_connection() as connection:
            measurement = MeasurementRepository(connection).create(
                data["patient_id"], data["doctor_id"], data["meal_type"],
                products, total)
        return jsonify(measurement.to_dict()), 201

    @app.delete("/api/measurements/<int:measurement_id>")
    def delete_measurement(measurement_id):
        """Удалить расчёт."""
        with get_connection() as connection:
            if not MeasurementRepository(connection).delete(measurement_id):
                raise NotFoundError(
                    f"Расчёт с id={measurement_id} не найден")
        return "", 204


def register_error_handlers(app):
    """Превратить исключения в понятные JSON-ответы с кодами HTTP."""

    @app.errorhandler(ValidationError)
    def handle_validation(error):
        return error_response(400, "Ошибка в данных", error.errors)

    @app.errorhandler(NotFoundError)
    def handle_not_found(error):
        return error_response(404, str(error))

    @app.errorhandler(psycopg.errors.UniqueViolation)
    def handle_duplicate(error):
        return error_response(
            409, "Пациент с таким полисом ОМС уже зарегистрирован",
            {"policy_number": "Полис уже есть в базе"})

    @app.errorhandler(psycopg.errors.ForeignKeyViolation)
    def handle_missing_link(error):
        return error_response(
            400, "Указан несуществующий врач или пациент")

    @app.errorhandler(psycopg.errors.CheckViolation)
    def handle_check(error):
        return error_response(400, "Данные не прошли проверку базы данных")

    @app.errorhandler(psycopg.OperationalError)
    def handle_db_unavailable(error):
        app.logger.error("База данных недоступна: %s", error)
        return error_response(
            503, "База данных недоступна, повторите попытку позже")

    @app.errorhandler(HTTPException)
    def handle_http(error):
        message = HTTP_MESSAGES.get(error.code, error.description)
        return error_response(error.code, message)

    @app.errorhandler(Exception)
    def handle_unexpected(error):
        app.logger.exception("Непредвиденная ошибка")
        return error_response(500, "Внутренняя ошибка сервера")


if __name__ == "__main__":
    create_app().run(host="127.0.0.1", port=FLASK_PORT, debug=False)
