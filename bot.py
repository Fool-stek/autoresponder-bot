import asyncio
import json
import logging
import os
import random
from datetime import datetime, timedelta
from pathlib import Path

from aiogram import Bot, Dispatcher
from aiogram.exceptions import TelegramBadRequest, TelegramForbiddenError
from aiogram.types import Message, BusinessConnection
from dotenv import load_dotenv

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")

load_dotenv()

BOT_TOKEN = os.getenv("BOT_TOKEN")
if not BOT_TOKEN:
    raise ValueError("BOT_TOKEN not set in .env")

COOLDOWN_HOURS = int(os.getenv("COOLDOWN_HOURS", "8"))
STATE_FILE = Path("state.json")
_state_lock = asyncio.Lock()

TEMPLATES = [
    "Привет!\n\nСейчас готовим большое обновление — впереди много классных изменений и новых возможностей.\n\nСпасибо, что остаётесь с нами, это очень ценим.\nЕсли понадобится помощь или возникнут вопросы — обращайтесь в поддержку, наши коллеги с удовольствием помогут 😊",

    "Привет!\n\nСейчас готовим масштабное обновление — впереди много интересного и классного.\n\nСпасибо, что вы с нами!\nПо любым вопросам — наши коллеги в поддержке всегда рады вам помочь 😊",

    "Добрый день!\n\nРаботаем над большим обновлением — скоро много нового и крутого.\n\nОчень ценим, что вы с нами!\nЕсли возникнут вопросы или понадобится помощь — обращайтесь в поддержку, коллеги помогут с радостью 🔥",

    "Здравствуйте!\n\nГотовим обновление — впереди много нового и интересного для вас.\n\nСпасибо, что остаётесь с нами, мы это очень ценим.\nЕсли понадобится помощь или возникнут любые вопросы — обращайтесь напрямую в поддержку, наши коллеги помогут вам именно там 😍",

    "Привет!\n\nГотовим большое обновление — впереди много классного и новых возможностей для вас.\n\nСпасибо, что вы с нами, это для нас очень важно.\nПо любым вопросам наша поддержка всегда готова помочь 😊",

    "Здравствуйте!\n\nСейчас работаем над обновлением — скоро много классных изменений и нового для вас.\n\nОчень ценим, что вы с нами!\nЕсли возникнут вопросы или понадобится помощь — обращайтесь в поддержку, коллеги с радостью помогут 🙌",
]


def load_state() -> dict:
    if STATE_FILE.exists():
        data = json.loads(STATE_FILE.read_text(encoding="utf-8"))
        data.setdefault("replied", {})
        data.setdefault("connections", {})
        return data
    return {"replied": {}, "connections": {}}


def save_state(state: dict):
    STATE_FILE.write_text(json.dumps(state, ensure_ascii=False, indent=2), encoding="utf-8")


def get_chat_data(state: dict, chat_id: int) -> dict:
    key = str(chat_id)
    raw = state["replied"].get(key)
    # миграция старого формата (строка с датой)
    if isinstance(raw, str):
        return {"last_reply": raw, "queue": []}
    return raw or {}


def can_reply(state: dict, chat_id: int) -> bool:
    data = get_chat_data(state, chat_id)
    if not data.get("last_reply"):
        return True
    last = datetime.fromisoformat(data["last_reply"])
    return datetime.now() - last >= timedelta(hours=COOLDOWN_HOURS)


def pick_next_idx(state: dict, chat_id: int) -> int:
    """Выбирает следующий индекс шаблона и обновляет queue. last_reply не трогает."""
    data = get_chat_data(state, chat_id)
    queue = data.get("queue") or []
    if not queue:
        queue = list(range(len(TEMPLATES)))
        random.shuffle(queue)
    idx = queue.pop(0)
    data["queue"] = queue
    state["replied"][str(chat_id)] = data
    return idx


bot = Bot(token=BOT_TOKEN)
dp = Dispatcher()


@dp.business_connection()
async def on_connection(connection: BusinessConnection):
    logging.info("BusinessConnection: id=%s user=%s enabled=%s can_reply=%s",
                 connection.id, connection.user.id, connection.is_enabled, connection.can_reply)
    async with _state_lock:
        state = load_state()
        if connection.is_enabled:
            state["connections"][connection.id] = {
                "user_id": connection.user.id,
                "can_reply": connection.can_reply,
            }
        else:
            state["connections"].pop(connection.id, None)
        save_state(state)


@dp.business_message()
async def on_business_message(message: Message):
    if not message.business_connection_id:
        return

    logging.info("BusinessMessage: conn=%s from=%s chat=%s text=%r",
                 message.business_connection_id,
                 message.from_user.id if message.from_user else None,
                 message.chat.id,
                 message.text)

    async with _state_lock:
        state = load_state()
        conn_data = state["connections"].get(message.business_connection_id)

        if not conn_data:
            logging.warning("Skip: unknown connection %s", message.business_connection_id)
            return

        owner_id = conn_data.get("user_id") if isinstance(conn_data, dict) else conn_data
        if message.from_user and message.from_user.id == owner_id:
            logging.info("Skip: message from owner")
            return
        if isinstance(conn_data, dict) and not conn_data.get("can_reply"):
            logging.warning("Skip: connection has no reply permission")
            return

        chat_id = message.chat.id
        if not can_reply(state, chat_id):
            logging.info("Skip: cooldown active for chat %s", chat_id)
            return

        idx = pick_next_idx(state, chat_id)
        text = TEMPLATES[idx]

        logging.info("Sending reply to chat=%s", chat_id)
        try:
            await bot.send_message(
                chat_id=chat_id,
                text=text,
                business_connection_id=message.business_connection_id,
            )
        except (TelegramBadRequest, TelegramForbiddenError) as e:
            logging.error("Failed to send reply to chat=%s: %s", chat_id, e)
            data = get_chat_data(state, chat_id)
            data["queue"].insert(0, idx)
            state["replied"][str(chat_id)] = data
            save_state(state)
            return

        data = get_chat_data(state, chat_id)
        data["last_reply"] = datetime.now().isoformat()
        state["replied"][str(chat_id)] = data
        save_state(state)
        logging.info("Reply sent to chat=%s", chat_id)


async def main():
    await dp.start_polling(
        bot,
        allowed_updates=[
            "message",
            "business_connection",
            "business_message",
            "edited_business_message",
            "deleted_business_messages",
        ],
    )


if __name__ == "__main__":
    asyncio.run(main())
