import numpy as np
from flask_restx import Namespace, Resource, fields

from data.data import medical_services_data


api = Namespace("medical_statistics", description="Статистика по врачебным услугам")

STATISTIC_MODEL = api.model(
    "MedicalServiceStatistic",
    {
        "min": fields.Float(description="Минимальное значение"),
        "max": fields.Float(description="Максимальное значение"),
        "mean": fields.Float(description="Среднее значение"),
        "median": fields.Float(description="Медиана"),
        "std_dev": fields.Float(description="Стандартное отклонение"),
        "count": fields.Integer(description="Количество значений"),
    },
)


def calculate_statistics(field):
    values = [float(item[field]) for item in medical_services_data if item.get(field) is not None]
    if not values:
        api.abort(400, f"Нет данных для поля '{field}'")
    array = np.asarray(values, dtype=np.float64)
    return {
        "min": float(np.min(array)),
        "max": float(np.max(array)),
        "mean": float(np.mean(array)),
        "median": float(np.median(array)),
        "std_dev": float(np.std(array)),
        "count": len(values),
    }


def grouped_values(group_field, value_field):
    groups = {}
    for service in medical_services_data:
        group = service.get(group_field)
        value = service.get(value_field)
        if group is not None and value is not None:
            groups.setdefault(group, []).append(float(value))
    return groups


@api.route("/of/price")
class StatisticOfPrice(Resource):
    @api.marshal_with(STATISTIC_MODEL, envelope="statistics")
    def get(self):
        """Получить статистику стоимости услуг"""
        return calculate_statistics("price")


@api.route("/of/duration")
class StatisticOfDuration(Resource):
    @api.marshal_with(STATISTIC_MODEL, envelope="statistics")
    def get(self):
        """Получить статистику продолжительности услуг"""
        return calculate_statistics("duration_minutes")


@api.route("/of/rating")
class StatisticOfRating(Resource):
    @api.marshal_with(STATISTIC_MODEL, envelope="statistics")
    def get(self):
        """Получить статистику рейтингов услуг"""
        return calculate_statistics("rating")


@api.route("/of/age_limit")
class StatisticOfAgeLimit(Resource):
    @api.marshal_with(STATISTIC_MODEL, envelope="statistics")
    def get(self):
        """Получить статистику возрастных ограничений"""
        return calculate_statistics("age_limit")


@api.route("/by/specialty")
class StatisticBySpecialty(Resource):
    def get(self):
        """Получить распределение услуг по специальностям"""
        result = {}
        for service in medical_services_data:
            specialty = service["specialty"]
            result[specialty] = result.get(specialty, 0) + 1
        return {"specialties": result, "total": len(medical_services_data)}


@api.route("/by/doctor")
class StatisticByDoctor(Resource):
    def get(self):
        """Получить распределение услуг по врачам"""
        result = {}
        for service in medical_services_data:
            doctor = service["doctor"]
            result[doctor] = result.get(doctor, 0) + 1
        return {"doctors": result, "total": len(medical_services_data)}


@api.route("/by/referral")
class StatisticByReferral(Resource):
    def get(self):
        """Получить распределение услуг по необходимости направления"""
        required = sum(1 for item in medical_services_data if item["requires_referral"])
        return {
            "referral_required": required,
            "referral_not_required": len(medical_services_data) - required,
            "total": len(medical_services_data),
        }


@api.route("/price/by/specialty")
class PriceBySpecialty(Resource):
    def get(self):
        """Получить статистику стоимости по специальностям"""
        result = {}
        for specialty, values in grouped_values("specialty", "price").items():
            array = np.asarray(values)
            result[specialty] = {
                "min_price": float(np.min(array)),
                "max_price": float(np.max(array)),
                "avg_price": round(float(np.mean(array)), 2),
                "service_count": len(values),
            }
        return result


@api.route("/duration/by/specialty")
class DurationBySpecialty(Resource):
    def get(self):
        """Получить статистику продолжительности по специальностям"""
        result = {}
        for specialty, values in grouped_values("specialty", "duration_minutes").items():
            array = np.asarray(values)
            result[specialty] = {
                "min_minutes": int(np.min(array)),
                "max_minutes": int(np.max(array)),
                "avg_minutes": round(float(np.mean(array)), 1),
                "service_count": len(values),
            }
        return result


@api.route("/availability/by/doctor")
class AvailabilityByDoctor(Resource):
    def get(self):
        """Получить статистику доступности услуг по врачам"""
        result = {}
        for service in medical_services_data:
            doctor = service["doctor"]
            result.setdefault(doctor, {"available": 0, "unavailable": 0})
            key = "available" if service["available"] else "unavailable"
            result[doctor][key] += 1
        return result


@api.route("/home_visit/summary")
class HomeVisitSummary(Resource):
    def get(self):
        """Получить сводку по услугам с выездом на дом"""
        home = [item for item in medical_services_data if item["is_home_visit"]]
        clinic = [item for item in medical_services_data if not item["is_home_visit"]]

        def summary(items):
            return {
                "count": len(items),
                "avg_price": round(float(np.mean([item["price"] for item in items])), 2) if items else 0,
                "avg_duration": round(float(np.mean([item["duration_minutes"] for item in items])), 1) if items else 0,
            }

        return {"home_visit": summary(home), "at_clinic": summary(clinic)}


@api.route("/price_per_minute/by/specialty")
class PricePerMinuteBySpecialty(Resource):
    def get(self):
        """Получить стоимость минуты услуги по специальностям"""
        groups = {}
        for service in medical_services_data:
            if service["duration_minutes"] > 0:
                value = service["price"] / service["duration_minutes"]
                groups.setdefault(service["specialty"], []).append(value)

        result = {}
        for specialty, values in groups.items():
            array = np.asarray(values)
            result[specialty] = {
                "min_price_per_minute": round(float(np.min(array)), 2),
                "max_price_per_minute": round(float(np.max(array)), 2),
                "avg_price_per_minute": round(float(np.mean(array)), 2),
                "service_count": len(values),
            }
        return result
