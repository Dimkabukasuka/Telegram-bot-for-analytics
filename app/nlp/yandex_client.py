import json
from typing import Any, Dict

import httpx

from ..config import get_settings
from .prompt import SCHEMA_DESCRIPTION


class YandexLLMError(Exception):
    pass


async def generate_sql_from_question(question: str) -> Dict[str, Any]:
    """Call YandexGPT to generate SQL from natural-language question.

    Returns dict with keys: sql (str), comment (str).
    """

    settings = get_settings()

    url = "https://llm.api.cloud.yandex.net/foundationModels/v1/completion"

    headers = {
        "Content-Type": "application/json",
        # API-ключ аутентификации
        "Authorization": f"Api-Key {settings.yandex_api_key}",
        # Идентификатор каталога
        "x-folder-id": settings.yandex_folder_id,
    }

    payload = {
        "modelUri": f"gpt://{settings.yandex_folder_id}/yandexgpt/latest",
        "completionOptions": {
            "stream": False,
            "temperature": 0.0,
            "maxTokens": 400,
        },
        "messages": [
            {
                "role": "system",
                "text": SCHEMA_DESCRIPTION,
            },
            {
                "role": "user",
                "text": f"Пользовательский запрос: {question}\n\nСгенерируй JSON с полями sql и comment.",
            },
        ],
    }

    async with httpx.AsyncClient(timeout=30.0) as client:
        resp = await client.post(url, headers=headers, json=payload)

    if resp.status_code != 200:
        raise YandexLLMError(f"YandexGPT HTTP {resp.status_code}: {resp.text}")

    data = resp.json()

    # Ожидаемый формат ответа YandexGPT: в первой альтернативе текстом придет JSON
    try:
        text = data["result"]["alternatives"][0]["message"]["text"]
    except Exception as exc:  # noqa: BLE001
        raise YandexLLMError(f"Unexpected YandexGPT response format: {data}") from exc

    text = text.strip()

    # Модель иногда оборачивает JSON в ``` или ```json блоки – аккуратно их снимаем
    if text.startswith("```") and text.endswith("```"):
        # убираем первые и последние ```
        inner = text[3:-3].strip()
        # убираем возможный префикс 'json' в начале блока
        if inner.lower().startswith("json"):
            inner = inner[4:].lstrip()
        text = inner

    # Пытаемся распарсить как JSON с полями sql и comment
    try:
        obj = json.loads(text)
    except json.JSONDecodeError as exc:
        raise YandexLLMError(f"Failed to parse JSON from LLM response: {text}") from exc

    if not isinstance(obj, dict) or "sql" not in obj:
        raise YandexLLMError(f"LLM JSON does not contain 'sql': {obj}")

    sql = str(obj["sql"]).strip()
    comment = str(obj.get("comment", "")).strip()

    return {"sql": sql, "comment": comment}
