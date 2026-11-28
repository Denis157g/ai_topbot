import asyncio
import logging
import uuid
import httpx

from aiogram import Bot, Dispatcher, F
from aiogram.filters import CommandStart, Command
from aiogram.types import Message
from aiogram.client.default import DefaultBotProperties
from aiogram.enums import ParseMode


# =====================================
# NEUTRAL AI — SETTINGS
# =====================================

BOT_TOKEN = "9086623578:AAH4e7jHOyHCTpYIkMzyGzkhjvQiWflAAyE"
GIGACHAT_API_KEY = "01a09488-7020-70be-a981-c8655706bb5d"

GIGACHAT_SCOPE = "GIGACHAT_API_PERS"

GIGACHAT_AUTH_URL = (
    "https://ngw.devices.sberbank.ru:9443/api/v2/oauth"
)

GIGACHAT_API_URL = "https://gigachat.devices.sberbank.ru/api/v1"

MODEL = "GigaChat"

logging.basicConfig(level=logging.INFO)

bot = Bot(
    token=BOT_TOKEN,
    default=DefaultBotProperties(
        parse_mode=ParseMode.HTML
    )
)

dp = Dispatcher()

# Временная история диалогов
histories = {}


# =====================================
# GIGACHAT AUTH
# =====================================

access_token = None
token_expiration = 0


async def get_token():

    global access_token, token_expiration

    import time

    if access_token and time.time() < token_expiration - 60:
        return access_token

    headers = {
        "Authorization": f"Basic {GIGACHAT_API_KEY}",
        "RqUID": str(uuid.uuid4()),
        "Content-Type": "application/x-www-form-urlencoded",
    }

    async with httpx.AsyncClient(timeout=30) as client:

        response = await client.post(
            GIGACHAT_AUTH_URL,
            headers=headers,
            data={"scope": GIGACHAT_SCOPE}
        )

        response.raise_for_status()

        data = response.json()

        access_token = data["access_token"]

        expiration = float(data["expires_at"])

        token_expiration = (
            expiration / 1000
            if expiration > 10**12
            else expiration
        )

        return access_token


# =====================================
# AI RESPONSE
# =====================================

async def ask_ai(user_id, question):

    token = await get_token()

    history = histories.setdefault(user_id, [])

    history.append({
        "role": "user",
        "content": question
    })

    payload = {
        "model": MODEL,
        "messages": history[-20:],
        "temperature": 0.7
    }

    headers = {
        "Authorization": f"Bearer {token}",
        "Content-Type": "application/json"
    }

    async with httpx.AsyncClient(timeout=90) as client:

        response = await client.post(
            f"{GIGACHAT_API_URL}/chat/completions",
            headers=headers,
            json=payload
        )

        response.raise_for_status()

        data = response.json()

        answer = data["choices"][0]["message"]["content"]

        history.append({
            "role": "assistant",
            "content": answer
        })

        histories[user_id] = history[-20:]

        return answer


# =====================================
# TELEGRAM COMMANDS
# =====================================

@dp.message(CommandStart())
async def start(message: Message):

    await message.answer(
        "✦ <b>NEUTRAL AI</b>\n\n"
        "Добро пожаловать!\n\n"
        "Я — твой AI-помощник на базе GigaChat.\n"
        "Просто отправь сообщение, чтобы начать общение."
    )


@dp.message(Command("new"))
async def new_chat(message: Message):

    histories[message.from_user.id] = []

    await message.answer(
        "✦ Новый диалог создан!"
    )


@dp.message(Command("help"))
async def help_command(message: Message):

    await message.answer(
        "<b>NEUTRAL AI — команды</b>\n\n"
        "/start — начать работу\n"
        "/new — новый диалог\n"
        "/help — помощь"
    )


# =====================================
# AI CHAT
# =====================================

@dp.message(F.text)
async def chat(message: Message):

    user_id = message.from_user.id

    status = await message.answer("✦ Думаю...")

    try:

        answer = await ask_ai(
            user_id,
            message.text
        )

        await status.delete()

        for i in range(0, len(answer), 4000):

            await message.answer(
                answer[i:i + 4000]
            )

    except Exception as error:

        logging.exception("GigaChat error")

        await status.edit_text(
            "Не удалось получить ответ от AI. "
            "Попробуй ещё раз."
        )


# =====================================
# START BOT
# =====================================

async def main():

    print("NEUTRAL AI is starting...")

    await dp.start_polling(bot)


if __name__ == "__main__":

    asyncio.run(main())
