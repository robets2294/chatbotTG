import re

from flask import Blueprint, jsonify, request
import requests

from .storage import ExcelStorage
from .telegram_bot import TelegramBot

bp = Blueprint("gastos", __name__)

AMOUNT_REGEX = re.compile(
    r"(?:\$|S/|s/|soles|pesos|usd|dólares|dolores)?\s*([+-]?[0-9]+(?:[.,][0-9]{3})*(?:[.,][0-9]+)?)",
    re.IGNORECASE,
)


def parse_message(text: str) -> tuple[str, float]:
    text = text.strip()
    if not text:
        raise ValueError("El mensaje está vacío")

    matches = list(AMOUNT_REGEX.finditer(text))
    if not matches:
        raise ValueError("No se encontró un monto válido en el texto")

    last_match = matches[-1]
    raw_amount = last_match.group(1)
    description = text[: last_match.start()].strip()
    if not description:
        description = "Sin descripción"

    amount = ExcelStorage("").parse_amount(raw_amount)
    return description, amount


def create_blueprint(storage: ExcelStorage, telegram_bot: TelegramBot | None = None) -> Blueprint:
    @bp.route("/", methods=["GET"])
    def index():
        return "Backend de gastos activo. Usa POST a /webhook con el texto del gasto."

    @bp.route("/webhook", methods=["POST"])
    def webhook():
        if request.is_json:
            payload = request.get_json(silent=True) or {}
            text = payload.get("body") or payload.get("text") or payload.get("message") or ""
        else:
            text = (
                request.form.get("Body")
                or request.form.get("body")
                or request.form.get("text")
                or request.form.get("message")
                or ""
            )

        try:
            description, amount = parse_message(text)
            response_data = {
                "status": "ok",
                "description": description,
                "amount": amount,
            }

            adjusted = False
            if amount < 0 and description != "Sin descripción":
                adjusted = storage.adjust_last_matching(description, amount)
                if adjusted:
                    total_spent = storage.get_total()
                    response_data["message"] = "Ajuste aplicado a la última entrada con la misma descripción."

            if not adjusted:
                storage.save_gasto(description, amount)
                total_spent = storage.get_total()
                if amount < 0:
                    response_data["message"] = "El gasto negativo se guardó como fila nueva y resta del total."
                else:
                    response_data["message"] = "Gasto registrado."

            response_data["total_spent"] = total_spent
            return jsonify(response_data)
        except ValueError as exc:
            return jsonify({"status": "error", "message": str(exc)}), 400

    @bp.route("/total", methods=["GET"])
    def total():
        total_spent = storage.get_total()
        return jsonify({"status": "ok", "total_spent": total_spent})

    @bp.route("/export", methods=["GET"])
    def export():
        rows = storage.read_all()
        return jsonify({"status": "ok", "rows": rows})

    @bp.route("/clear", methods=["POST"])
    def clear():
        storage.clear()
        return jsonify({"status": "ok", "message": "Datos borrados."})

    @bp.route("/telegram", methods=["POST"])
    def telegram_webhook():
        payload = request.get_json(silent=True)
        if payload is None:
            payload = {}

        message = (
            payload.get("message")
            or payload.get("edited_message")
            or payload.get("channel_post")
            or payload.get("edited_channel_post")
            or {}
        )

        callback_query = payload.get("callback_query") or {}
        if callback_query and not message:
            message = callback_query.get("message") or {}

        text = ""
        chat_id = None

        if isinstance(message, dict):
            text = message.get("text", "") or message.get("caption", "")
            chat = message.get("chat") or {}
            chat_id = chat.get("id")

        if not text and callback_query:
            text = callback_query.get("data", "")
            chat_id = chat_id or callback_query.get("from", {}).get("id")

        if not text or chat_id is None:
            return jsonify(
                {
                    "status": "error",
                    "message": "Payload inválido de Telegram.",
                    "payload": payload,
                }
            ), 200

        try:
            description, amount = parse_message(text)
            response_data = {
                "status": "ok",
                "description": description,
                "amount": amount,
            }

            adjusted = False
            if amount < 0 and description != "Sin descripción":
                adjusted = storage.adjust_last_matching(description, amount)
                if adjusted:
                    total_spent = storage.get_total()
                    response_data["message"] = "Ajuste aplicado a la última entrada con la misma descripción."

            if not adjusted:
                storage.save_gasto(description, amount)
                total_spent = storage.get_total()
                if amount < 0:
                    response_data["message"] = "El gasto negativo se guardó como fila nueva y resta del total."
                else:
                    response_data["message"] = "Gasto registrado."

            response_data["total_spent"] = total_spent

            if telegram_bot is not None:
                try:
                    telegram_bot.send_message(
                        chat_id,
                        f"{response_data.get('message', 'Gasto registrado:')} {description} - {amount}\nTotal acumulado: {response_data['total_spent']}",
                    )
                except requests.exceptions.RequestException as send_error:
                    response_data["telegram_error"] = str(send_error)

            return jsonify(response_data), 200
        except ValueError as exc:
            if telegram_bot is not None and chat_id is not None:
                try:
                    telegram_bot.send_message(chat_id, f"Error: {exc}")
                except requests.exceptions.RequestException:
                    pass
            return jsonify({"status": "error", "message": str(exc), "payload": payload}), 200

    return bp
