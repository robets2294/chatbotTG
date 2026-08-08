import requests

class TelegramBot:
    API_URL = "https://api.telegram.org"

    def __init__(self, token: str) -> None:
        self.token = token
        self.base_url = f"{self.API_URL}/bot{self.token}"

    def send_message(self, chat_id: int | str, text: str) -> dict:
        url = f"{self.base_url}/sendMessage"
        payload = {"chat_id": chat_id, "text": text}
        response = requests.post(url, json=payload)
        response.raise_for_status()
        return response.json()
