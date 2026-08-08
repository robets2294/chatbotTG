from datetime import datetime
import os
import re

from flask import Flask, request, jsonify
import pandas as pd

app = Flask(__name__)

EXCEL_FILE = "gastos.xlsx"

AMOUNT_REGEX = re.compile(r"([0-9]+(?:[.,][0-9]+)?)\s*$")


def parse_message(text: str) -> tuple[str, float]:
    text = text.strip()
    if not text:
        raise ValueError("El mensaje está vacío")

    match = AMOUNT_REGEX.search(text)
    if not match:
        raise ValueError("No se encontró un monto válido al final del texto")

    raw_amount = match.group(1)
    description = text[: match.start()].strip()
    if not description:
        description = "Gasto sin descripción"

    normalized_amount = raw_amount.replace(".", "").replace(",", ".")
    amount = float(normalized_amount)

    return description, amount


def save_to_excel(description: str, amount: float) -> None:
    row = {
        "Fecha": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        "Descripción": description,
        "Monto": amount,
    }

    if os.path.exists(EXCEL_FILE):
        df = pd.read_excel(EXCEL_FILE)
        df = pd.concat([df, pd.DataFrame([row])], ignore_index=True)
    else:
        df = pd.DataFrame([row])

    df = _add_total_column(df)
    df.to_excel(EXCEL_FILE, index=False)


def _add_total_column(df: pd.DataFrame) -> pd.DataFrame:
    df = df.copy()
    if "Monto" not in df.columns:
        raise ValueError("El archivo Excel no contiene la columna 'Monto'.")

    df["Total"] = df["Monto"].cumsum()
    return df


def get_total_spent() -> float:
    if not os.path.exists(EXCEL_FILE):
        return 0.0

    df = pd.read_excel(EXCEL_FILE)
    if "Total" not in df.columns:
        df = _add_total_column(df)
        df.to_excel(EXCEL_FILE, index=False)

    return float(df["Total"].iat[-1])


@app.route("/", methods=["GET"])
def index():
    return "Backend de gastos activo. Usa POST a /webhook con el texto del gasto."


@app.route("/webhook", methods=["POST"])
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
        save_to_excel(description, amount)
        total_spent = get_total_spent()
        return jsonify(
            {
                "status": "ok",
                "description": description,
                "amount": amount,
                "total_spent": total_spent,
            }
        )
    except ValueError as exc:
        return jsonify({"status": "error", "message": str(exc)}), 400


@app.route("/total", methods=["GET"])
def total():
    total_spent = get_total_spent()
    return jsonify({"status": "ok", "total_spent": total_spent})


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=5000, debug=True)
