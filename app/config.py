import os
from dataclasses import dataclass

from dotenv import load_dotenv


load_dotenv()


@dataclass
class Settings:
    telegram_bot_token: str
    yandex_api_key: str
    yandex_folder_id: str
    postgres_dsn: str


def get_settings() -> Settings:
    return Settings(
        telegram_bot_token=os.environ["TELEGRAM_BOT_TOKEN"],
        yandex_api_key=os.environ["YANDEX_API_KEY"],
        yandex_folder_id=os.environ["YANDEX_FOLDER_ID"],
        postgres_dsn=os.environ["POSTGRES_DSN"],
    )
