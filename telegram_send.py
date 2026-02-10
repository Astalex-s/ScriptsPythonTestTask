"""
Telegram-бот: при получении .txt файла в чат парсит его и отправляет текст в канал.

Запуск:
    python telegram_send.py

Переменные окружения (.env или окружение):
    TELEGRAM_BOT_TOKEN   — токен бота (обязательно)
    TELEGRAM_CHANNEL_ID  — ID канала или @username канала (обязательно)
"""

import os
import sys
from dotenv import load_dotenv
import requests

load_dotenv()

TELEGRAM_API_BASE = "https://api.telegram.org/bot{token}/{method}"
TELEGRAM_FILE_BASE = "https://api.telegram.org/file/bot{token}/{file_path}"


def get_config() -> tuple[str, str]:
    """Читает токен и ID канала из переменных окружения."""
    token = os.environ.get("TELEGRAM_BOT_TOKEN", "").strip()
    channel_id = (
        os.environ.get("TELEGRAM_CHANNEL_ID", "").strip()
        or os.environ.get("TELEGRAM_CHAT_ID", "").strip()
    )
    if not token:
        raise ValueError("Не задан TELEGRAM_BOT_TOKEN.")
    if not channel_id:
        raise ValueError(
            "Не задан TELEGRAM_CHANNEL_ID (или TELEGRAM_CHAT_ID) — куда пересылать текст."
        )
    return token, channel_id


def api_request(token: str, method: str, **params) -> dict:
    """Вызов метода Telegram Bot API."""
    url = TELEGRAM_API_BASE.format(token=token, method=method)
    resp = requests.post(url, json=params, timeout=60)
    data = resp.json()
    if not data.get("ok"):
        raise RuntimeError(data.get("description", resp.text))
    return data


def download_file_content(token: str, file_id: str) -> str:
    """
    Скачивает файл по file_id и возвращает содержимое как текст (UTF-8).
    """
    result = api_request(token, "getFile", file_id=file_id)
    file_path = result["result"]["file_path"]

    file_url = TELEGRAM_FILE_BASE.format(token=token, file_path=file_path)
    resp = requests.get(file_url, timeout=30)
    resp.raise_for_status()
    return resp.content.decode("utf-8", errors="replace").strip()


def send_to_channel(token: str, channel_id: str, text: str) -> None:
    """Отправляет текст в канал."""
    api_request(
        token,
        "sendMessage",
        chat_id=channel_id,
        text=text,
        disable_web_page_preview=True,
    )


def is_txt_document(doc: dict) -> bool:
    """Проверяет, что документ — это .txt файл."""
    if not doc:
        return False
    name = (doc.get("file_name") or "").lower()
    mime = (doc.get("mime_type") or "").lower()
    return name.endswith(".txt") or "text/plain" in mime


def handle_update(token: str, channel_id: str, update: dict) -> None:
    """Обрабатывает одно обновление: если прислали .txt — парсим и шлём в канал."""
    message = update.get("message") or update.get("channel_post")
    if not message:
        return

    doc = message.get("document")
    if not doc or not is_txt_document(doc):
        return

    chat_id = message["chat"]["id"]
    try:
        text = download_file_content(token, doc["file_id"])
    except Exception as e:
        api_request(
            token,
            "sendMessage",
            chat_id=chat_id,
            text=f"Ошибка чтения файла: {e}",
        )
        return

    if not text:
        api_request(
            token,
            "sendMessage",
            chat_id=chat_id,
            text="Файл пуст, в канал ничего не отправлено.",
        )
        return

    try:
        send_to_channel(token, channel_id, text)
        api_request(
            token,
            "sendMessage",
            chat_id=chat_id,
            text="Текст из файла отправлен в канал.",
        )
    except Exception as e:
        api_request(
            token,
            "sendMessage",
            chat_id=chat_id,
            text=f"Ошибка отправки в канал: {e}",
        )


def run_polling(token: str, channel_id: str) -> None:
    """Запуск бота: long polling обновлений."""
    offset = 0
    print("Бот запущен. Отправьте .txt файл в чат с ботом — текст уйдёт в канал.")
    print("Остановка: Ctrl+C")

    while True:
        try:
            data = api_request(token, "getUpdates", offset=offset, timeout=30)
        except requests.RequestException as e:
            print(f"Ошибка запроса: {e}", file=sys.stderr)
            continue

        for upd in data.get("result", []):
            offset = upd["update_id"] + 1
            try:
                handle_update(token, channel_id, upd)
            except Exception as e:
                print(f"Ошибка обработки обновления: {e}", file=sys.stderr)


def main() -> None:
    try:
        token, channel_id = get_config()
    except ValueError as e:
        print(f"Конфигурация: {e}", file=sys.stderr)
        sys.exit(1)

    try:
        run_polling(token, channel_id)
    except KeyboardInterrupt:
        print("\nОстановлено.")


if __name__ == "__main__":
    main()
