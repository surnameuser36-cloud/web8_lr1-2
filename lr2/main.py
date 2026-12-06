import os

from flask import Flask
from flask_restx import Api

from models.services import api as services_api
from models.statistics import api as statistics_api


app = Flask(__name__)
app.config["RESTX_MASK_SWAGGER"] = False

api = Api(
    app=app,
    version="1.0",
    title="Medical Services API",
    description="REST API врачебных услуг с CRUD-операциями, фильтрацией и статистикой",
    doc="/",
)

api.add_namespace(services_api)
api.add_namespace(statistics_api)


@app.get("/health")
def health():
    return {"status": "ok"}


if __name__ == "__main__":
    port = int(os.environ.get("PORT", "5000"))
    app.run(host="0.0.0.0", port=port, debug=False, use_reloader=False)
