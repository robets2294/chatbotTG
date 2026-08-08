import os

from gastos import create_app


token = os.environ.get("TELEGRAM_TOKEN", "")
app = create_app(
    {
        "EXCEL_FILE": "gastos.xlsx",
        "TELEGRAM_TOKEN": token,
    }
)


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=5000, debug=True)
