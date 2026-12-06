import os
import random
import time
from uuid import uuid4

import matplotlib

matplotlib.use("Agg")

import matplotlib.pyplot as plt
import numpy as np
from flask import Flask, render_template, session
from flask_wtf import FlaskForm
from flask_wtf.file import FileAllowed, FileField, FileRequired
from PIL import Image, UnidentifiedImageError
from wtforms import IntegerField, SelectField, SubmitField
from wtforms.validators import DataRequired


BASE_DIR = os.path.abspath(os.path.dirname(__file__))
IMAGE_FOLDER = os.path.join(BASE_DIR, "static", "images")

app = Flask(__name__)
app.config["SECRET_KEY"] = os.environ.get("SECRET_KEY", "development-secret-key")
app.config["UPLOAD_FOLDER"] = IMAGE_FOLDER
app.config["MAX_CONTENT_LENGTH"] = 16 * 1024 * 1024

os.makedirs(IMAGE_FOLDER, exist_ok=True)

SWAP_DIRECTIONS = [
    ("horizontal", "Поменять местами левую и правую части"),
    ("vertical", "Поменять местами верхнюю и нижнюю части"),
]


def generate_captcha():
    # Формирование простой математической CAPTCHA
    operations = [
        ("+", lambda a, b: a + b),
        ("-", lambda a, b: a - b),
        ("*", lambda a, b: a * b),
    ]
    symbol, operation = random.choice(operations)

    if symbol == "*":
        first = random.randint(2, 10)
        second = random.randint(2, 10)
    elif symbol == "-":
        first = random.randint(10, 50)
        second = random.randint(1, first)
    else:
        first = random.randint(10, 50)
        second = random.randint(10, 50)

    return f"{first} {symbol} {second} = ?", operation(first, second)


def refresh_captcha():
    question, answer = generate_captcha()
    session["captcha_question"] = question
    session["captcha_answer"] = answer
    return question


class ImageSwapForm(FlaskForm):
    image = FileField(
        "Исходное изображение",
        validators=[
            FileRequired(message="Выберите изображение"),
            FileAllowed(["jpg", "jpeg", "png"], "Допустимы только JPG и PNG"),
        ],
    )
    direction = SelectField(
        "Способ преобразования",
        choices=SWAP_DIRECTIONS,
        default="horizontal",
    )
    captcha_answer = IntegerField(
        "Ответ на задачу",
        validators=[DataRequired(message="Введите ответ на задачу")],
    )
    submit = SubmitField("Обработать изображение")


def swap_image_parts(image, direction):
    # Обмен половин без потери центральной строки или столбца
    if direction == "horizontal":
        split = image.width // 2
        left = image.crop((0, 0, split, image.height))
        right = image.crop((split, 0, image.width, image.height))
        result = Image.new("RGB", image.size)
        result.paste(right, (0, 0))
        result.paste(left, (right.width, 0))
        return result

    split = image.height // 2
    top = image.crop((0, 0, image.width, split))
    bottom = image.crop((0, split, image.width, image.height))
    result = Image.new("RGB", image.size)
    result.paste(bottom, (0, 0))
    result.paste(top, (0, bottom.height))
    return result


def plot_color_distribution(image, output_path):
    # Построение графика интенсивности каналов исходного изображения
    pixels = np.asarray(image.convert("RGB"))
    colors = (("Красный", "red"), ("Зелёный", "green"), ("Синий", "blue"))

    figure, axis = plt.subplots(figsize=(9, 4.5))
    for channel, (label, color) in enumerate(colors):
        values = pixels[:, :, channel].ravel()
        histogram, borders = np.histogram(values, bins=256, range=(0, 256))
        axis.plot(borders[:-1], histogram, color=color, label=label, linewidth=1.2)

    axis.set_title("Распределение цветов исходного изображения")
    axis.set_xlabel("Интенсивность цвета")
    axis.set_ylabel("Количество пикселей")
    axis.set_xlim(0, 255)
    axis.grid(alpha=0.25)
    axis.legend()
    figure.tight_layout()
    figure.savefig(output_path, dpi=120)
    plt.close(figure)


def image_url(filename):
    return f"/static/images/{filename}"


def cleanup_generated_files(max_age_seconds=3600):
    # Удаление устаревших результатов, чтобы временное хранилище не переполнялось
    current_time = time.time()
    prefixes = ("source_", "result_", "chart_")
    for filename in os.listdir(IMAGE_FOLDER):
        path = os.path.join(IMAGE_FOLDER, filename)
        if filename.startswith(prefixes) and os.path.isfile(path):
            try:
                if current_time - os.path.getmtime(path) > max_age_seconds:
                    os.remove(path)
            except OSError:
                pass


@app.errorhandler(413)
def file_too_large(_error):
    form = ImageSwapForm()
    return (
        render_template(
            "index.html",
            form=form,
            captcha_question=refresh_captcha(),
            processing_error="Размер файла не должен превышать 16 МБ.",
        ),
        413,
    )


@app.route("/", methods=["GET", "POST"])
def index():
    form = ImageSwapForm()

    if "captcha_answer" not in session:
        refresh_captcha()

    captcha_question = session["captcha_question"]
    captcha_error = None
    processing_error = None

    if form.validate_on_submit():
        if form.captcha_answer.data != session.get("captcha_answer"):
            captcha_error = "Неверный ответ. Решите новую задачу."
            captcha_question = refresh_captcha()
        else:
            try:
                cleanup_generated_files()
                source_image = Image.open(form.image.data.stream).convert("RGB")
                source_image.load()

                operation_id = uuid4().hex
                source_filename = f"source_{operation_id}.png"
                result_filename = f"result_{operation_id}.png"
                chart_filename = f"chart_{operation_id}.png"

                source_path = os.path.join(IMAGE_FOLDER, source_filename)
                result_path = os.path.join(IMAGE_FOLDER, result_filename)
                chart_path = os.path.join(IMAGE_FOLDER, chart_filename)

                source_image.save(source_path)
                result_image = swap_image_parts(source_image, form.direction.data)
                result_image.save(result_path)
                plot_color_distribution(source_image, chart_path)

                direction_label = dict(SWAP_DIRECTIONS)[form.direction.data]
                captcha_question = refresh_captcha()

                return render_template(
                    "index.html",
                    form=form,
                    captcha_question=captcha_question,
                    source_image=image_url(source_filename),
                    result_image=image_url(result_filename),
                    color_chart=image_url(chart_filename),
                    direction_label=direction_label,
                )
            except (UnidentifiedImageError, OSError, ValueError):
                processing_error = "Не удалось прочитать изображение. Выберите корректный файл JPG или PNG."
                captcha_question = refresh_captcha()

    return render_template(
        "index.html",
        form=form,
        captcha_question=captcha_question,
        captcha_error=captcha_error,
        processing_error=processing_error,
    )


@app.get("/health")
def health():
    return {"status": "ok"}


if __name__ == "__main__":
    port = int(os.environ.get("PORT", "5000"))
    app.run(host="0.0.0.0", port=port, debug=False)
