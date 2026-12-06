from flask_restx import Namespace, Resource, fields

from data.data import medical_services_data


api = Namespace("medical_services", description="Каталог врачебных услуг")

SERVICE_MODEL = api.model(
    "MedicalService",
    {
        "id": fields.Integer(required=True, description="Идентификатор услуги"),
        "name": fields.String(required=True, description="Название услуги"),
        "specialty": fields.String(required=True, description="Медицинская специальность"),
        "price": fields.Float(required=True, description="Стоимость услуги в рублях"),
        "description": fields.String(description="Описание услуги"),
        "duration_minutes": fields.Integer(description="Продолжительность в минутах"),
        "age_limit": fields.Integer(description="Минимальный возраст пациента"),
        "preparation_hours": fields.Integer(description="Период подготовки в часах"),
        "rating": fields.Float(description="Оценка услуги от 0 до 5"),
        "doctor": fields.String(description="Врач или исполнитель услуги"),
        "available": fields.Boolean(description="Доступна ли запись"),
        "requires_referral": fields.Boolean(description="Требуется ли направление"),
        "is_home_visit": fields.Boolean(description="Возможен ли выезд на дом"),
    },
)

PRICE_EDIT_MODEL = api.model(
    "ServicePriceEdit",
    {
        "id": fields.Integer(required=True, description="ID услуги"),
        "price": fields.Float(required=True, description="Новая стоимость"),
    },
)

AVAILABLE_EDIT_MODEL = api.model(
    "ServiceAvailableEdit",
    {
        "id": fields.Integer(required=True, description="ID услуги"),
        "available": fields.Boolean(required=True, description="Новый статус записи"),
    },
)


def find_service(service_id):
    return next((item for item in medical_services_data if item["id"] == service_id), None)


def validate_service(payload, current_id=None):
    if payload.get("price", 0) < 0:
        api.abort(400, "Стоимость услуги не может быть отрицательной")
    if payload.get("duration_minutes", 0) < 0:
        api.abort(400, "Продолжительность не может быть отрицательной")
    if not 0 <= payload.get("rating", 0) <= 5:
        api.abort(400, "Рейтинг должен находиться в диапазоне от 0 до 5")
    duplicate = next(
        (
            item
            for item in medical_services_data
            if item["id"] == payload["id"] and item["id"] != current_id
        ),
        None,
    )
    if duplicate:
        api.abort(409, "Услуга с таким ID уже существует")


@api.route("/list/all")
class ListAllServices(Resource):
    @api.marshal_list_with(SERVICE_MODEL, envelope="services")
    def get(self):
        """Получить все врачебные услуги"""
        return medical_services_data


def create_sort_route(field_name):
    @api.route(f"/list/all/sortBy/{field_name}")
    class ListAllSort(Resource):
        @api.marshal_list_with(SERVICE_MODEL, envelope="services")
        def get(self):
            """Отсортировать услуги по выбранному полю"""
            return sorted(medical_services_data, key=lambda item: item.get(field_name))

    return ListAllSort


for sort_field in ["id", "name", "specialty", "price", "duration_minutes", "rating"]:
    create_sort_route(sort_field)


@api.route("/service/getBy/id/<int:service_id>")
class ServiceGetById(Resource):
    @api.marshal_with(SERVICE_MODEL, envelope="service")
    def get(self, service_id):
        """Получить врачебную услугу по ID"""
        service = find_service(service_id)
        if service is None:
            api.abort(404, "Услуга с таким ID не найдена")
        return service


@api.route("/service/deleteBy/id/<int:service_id>")
class ServiceDeleteById(Resource):
    @api.marshal_list_with(SERVICE_MODEL, envelope="services")
    def delete(self, service_id):
        """Удалить врачебную услугу по ID"""
        service = find_service(service_id)
        if service is None:
            api.abort(404, "Услуга с таким ID не найдена")
        medical_services_data.remove(service)
        return medical_services_data


@api.route("/service/editBy/id/all")
class ServiceEditAll(Resource):
    @api.expect(SERVICE_MODEL, validate=True)
    @api.marshal_with(SERVICE_MODEL, envelope="service")
    def put(self):
        """Изменить все данные врачебной услуги"""
        payload = dict(api.payload)
        service = find_service(payload["id"])
        if service is None:
            api.abort(404, "Услуга с таким ID не найдена")
        validate_service(payload, current_id=payload["id"])
        service.update(payload)
        return service


@api.route("/service/editBy/id/price")
class ServiceEditPrice(Resource):
    @api.expect(PRICE_EDIT_MODEL, validate=True)
    @api.marshal_with(SERVICE_MODEL, envelope="service")
    def patch(self):
        """Изменить стоимость врачебной услуги"""
        service = find_service(api.payload["id"])
        if service is None:
            api.abort(404, "Услуга с таким ID не найдена")
        if api.payload["price"] < 0:
            api.abort(400, "Стоимость услуги не может быть отрицательной")
        service["price"] = api.payload["price"]
        return service


@api.route("/service/editBy/id/available")
class ServiceEditAvailable(Resource):
    @api.expect(AVAILABLE_EDIT_MODEL, validate=True)
    @api.marshal_with(SERVICE_MODEL, envelope="service")
    def patch(self):
        """Изменить доступность записи на услугу"""
        service = find_service(api.payload["id"])
        if service is None:
            api.abort(404, "Услуга с таким ID не найдена")
        service["available"] = api.payload["available"]
        return service


@api.route("/service/add")
class ServiceAdd(Resource):
    @api.expect(SERVICE_MODEL, validate=True)
    @api.marshal_with(SERVICE_MODEL, envelope="service", code=201)
    def post(self):
        """Добавить новую врачебную услугу"""
        payload = dict(api.payload)
        validate_service(payload)
        medical_services_data.append(payload)
        return payload, 201


@api.route("/list/name/<string:name>")
class ListByName(Resource):
    @api.marshal_list_with(SERVICE_MODEL, envelope="services")
    def get(self, name):
        """Найти услуги по части названия"""
        result = [item for item in medical_services_data if name.lower() in item["name"].lower()]
        if not result:
            api.abort(404, f"Услуги с названием '{name}' не найдены")
        return result


@api.route("/list/specialty/<string:specialty>")
class ListBySpecialty(Resource):
    @api.marshal_list_with(SERVICE_MODEL, envelope="services")
    def get(self, specialty):
        """Получить услуги по медицинской специальности"""
        result = [item for item in medical_services_data if item["specialty"].lower() == specialty.lower()]
        if not result:
            api.abort(404, f"Услуги по специальности '{specialty}' не найдены")
        return result


@api.route("/list/doctor/<string:doctor>")
class ListByDoctor(Resource):
    @api.marshal_list_with(SERVICE_MODEL, envelope="services")
    def get(self, doctor):
        """Получить услуги по части ФИО врача"""
        result = [item for item in medical_services_data if doctor.lower() in item["doctor"].lower()]
        if not result:
            api.abort(404, f"Услуги врача '{doctor}' не найдены")
        return result


@api.route("/list/requires_referral/<string:value>")
class ListByReferral(Resource):
    @api.marshal_list_with(SERVICE_MODEL, envelope="services")
    def get(self, value):
        """Отфильтровать услуги по необходимости направления"""
        if value.lower() not in ("true", "false"):
            api.abort(400, "Допустимы значения true или false")
        expected = value.lower() == "true"
        return [item for item in medical_services_data if item["requires_referral"] == expected]


@api.route("/list/duration/<int:minutes>")
class ListByDuration(Resource):
    @api.marshal_list_with(SERVICE_MODEL, envelope="services")
    def get(self, minutes):
        """Получить услуги указанной продолжительности"""
        result = [item for item in medical_services_data if item["duration_minutes"] == minutes]
        if not result:
            api.abort(404, f"Услуги продолжительностью {minutes} мин. не найдены")
        return result


@api.route("/list/available")
class ListAvailable(Resource):
    @api.marshal_list_with(SERVICE_MODEL, envelope="services")
    def get(self):
        """Получить услуги, доступные для записи"""
        return [item for item in medical_services_data if item["available"]]
