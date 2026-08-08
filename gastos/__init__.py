from typing import Optional

from flask import Flask

from .routes import create_blueprint
from .storage import ExcelStorage
from .telegram_bot import TelegramBot


def create_app(config: Optional[dict] = None) -> Flask:
    app = Flask(__name__)
    if config is not None:
        app.config.update(config)

    storage = ExcelStorage(app.config.get("EXCEL_FILE", "gastos.xlsx"))
    telegram_token = app.config.get("TELEGRAM_TOKEN")
    telegram_bot = TelegramBot(telegram_token) if telegram_token else None
    app.register_blueprint(create_blueprint(storage, telegram_bot))

    return app
