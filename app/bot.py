import asyncio
import sys
from typing import Any

from aiogram import Bot, Dispatcher, F
from aiogram.client.default import DefaultBotProperties
from aiogram.filters import CommandStart
from aiogram.types import Message

from .config import get_settings
from .db import close_connection
from .nlp.yandex_client import generate_sql_from_question, YandexLLMError
from .nlp.sql_utils import validate_sql, SQLValidationError, execute_scalar


async def handle_start(message: Message) -> None:
    await message.answer(
        "Привет! Я бот для аналитики по видео.\n"
        "Задавай вопросы на русском, например:\n"
        "- Сколько всего видео есть в системе?\n"
        "- Сколько видео у креатора с id 123 вышло с 1 ноября 2025 по 5 ноября 2025 включительно?\n"
        "- Сколько видео набрало больше 100000 просмотров за всё время?\n"
        "- На сколько просмотров в сумме выросли все видео 28 ноября 2025?\n"
        "- Сколько разных видео получали новые просмотры 27 ноября 2025?"
    )


async def handle_query(message: Message) -> None:
    question = (message.text or "").strip()
    if not question:
        await message.answer("Пожалуйста, отправь текстовый вопрос.")
        return

    await message.answer("Думаю над запросом, подожди пару секунд...")

    try:
        llm_result = await generate_sql_from_question(question)
        sql_raw = llm_result["sql"]
        comment = llm_result.get("comment") or ""

        sql = validate_sql(sql_raw)

        value = await execute_scalar(sql)

        # Ожидаем одно числовое значение и отправляем ТОЛЬКО число
        if value is None:
            result_text = "0"
        elif isinstance(value, (int, float)):
            if isinstance(value, float) and value.is_integer():
                result_text = str(int(value))
            else:
                result_text = str(value)
        else:
            # На всякий случай, если БД вернула что-то неожиданное
            result_text = str(value)

        await message.answer(result_text)

    except (YandexLLMError, SQLValidationError) as exc:
        await message.answer(
            "Не удалось построить безопасный SQL-запрос по твоему вопросу. "
            "Попробуй переформулировать запрос более явно."\
            f"\n\nТехническая деталь: {exc}"
        )
    except Exception as exc:  # noqa: BLE001
        await message.answer("Произошла внутренняя ошибка при обработке запроса.")
        # В реальном проекте здесь логирование
        print("Unexpected error while handling query:", exc)


async def main_async() -> None:
    settings = get_settings()
    bot = Bot(
        token=settings.telegram_bot_token,
        default=DefaultBotProperties(parse_mode="HTML"),
    )
    dp = Dispatcher()

    dp.message.register(handle_start, CommandStart())
    dp.message.register(handle_query, F.text)

    try:
        # Стартуем поллинг; подключение к БД произойдёт по первому запросу
        await dp.start_polling(bot)
    finally:
        await close_connection()


def main() -> None:
    # На Windows psycopg не поддерживает ProactorEventLoop, переключаемся на Selector
    if sys.platform.startswith("win"):
        asyncio.set_event_loop_policy(asyncio.WindowsSelectorEventLoopPolicy())

    asyncio.run(main_async())


if __name__ == "__main__":
    main()
