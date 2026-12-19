import json
from pathlib import Path
from urllib.request import urlopen
from urllib.error import HTTPError


env_file = Path(__file__).parent / ".env"

settings = {}

for line in env_file.read_text(encoding="utf-8-sig").splitlines():
    line = line.strip()

    if line and not line.startswith("#") and "=" in line:
        key, value = line.split("=", 1)
        settings[key.strip()] = value.strip()

token = settings.get("LAB8_TOKEN")

if not token:
    raise ValueError("LAB8_TOKEN не найден")


def telegram_api(method):
    url = f"https://api.telegram.org/bot{token}/{method}"

    with urlopen(url, timeout=20) as response:
        return json.load(response)


try:
    bot = telegram_api("getMe")

    print("=== ИНФОРМАЦИЯ О БОТЕ ===")
    print("Название:", bot["result"]["first_name"])
    print("Username:", bot["result"]["username"])

    webhook = telegram_api("getWebhookInfo")

    print("\n=== WEBHOOK ===")
    print("Активен:", bool(webhook["result"]["url"]))
    print("Ожидающих обновлений:",
          webhook["result"]["pending_update_count"])

    print("\n=== СООБЩЕНИЯ ===")

    updates = telegram_api("getUpdates?timeout=10")

    print("Количество обновлений:", len(updates["result"]))

    for update in updates["result"]:
        message = update.get("message", {})
        chat = message.get("chat", {})

        if chat:
            print("CHAT ID:", chat.get("id"))
            print("Тип чата:", chat.get("type"))

except HTTPError as error:
    print("Ошибка Telegram API:", error.code)
    print(json.loads(error.read()).get("description"))

except Exception as error:
    print("Ошибка:", type(error).__name__)