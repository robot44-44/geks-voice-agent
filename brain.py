"""Общение с локальной моделью Ollama (зрение + текст)."""
import base64
import io
import json
import re

import requests
from PIL import Image

import config

ACTION_PROMPT = """Ты — Гекс, ассистент, который делает ОДИН ход в пошаговой стратегии.
Перед тобой скриншот игры. Выбери одно конкретное действие. Отвечай на русском.

Ответь ТОЛЬКО валидным JSON, без markdown и пояснений:
{"thought":"что видишь и почему","action":"click|type|key|scroll|wait|done","x":0,"y":0,"text":"","key":"","amount":0}

Правила:
- x и y — пиксели ПРИСЛАННОЙ картинки, левый верхний угол = (0, 0).
- action "click" — клик по кнопке/figure/карте в точке (x,y). Используй его для ЛЮБОГО нажатия мышкой.
- action "type" — ТОЛЬКО для ввода текста в поле ввода (text). Не пиши туда описание клика!
- action "key" — нажать клавишу (key), например "enter", "space", "1".
- "scroll" — прокрутить amount; "wait" — подождать; "done" — ход завершён.
- Не трогай системные кнопки Windows и не закрывай окна.
- Если нужное действие уже сделано — СРАЗУ верни "done" и не повторяй его.
- Не нажимай Enter без явной необходимости и не печатай текст без поля ввода.
- Никаких слов вне JSON.

Примеры:
{"thought":"Вижу кнопку «Закончить ход» справа внизу","action":"click","x":900,"y":520,"text":"","key":"","amount":0}
{"thought":"Нужно подтвердить ввод","action":"key","x":0,"y":0,"text":"","key":"enter","amount":0}
"""

CHAT_PROMPT = """Ты — Гекс, локальный голосовой помощник в духе Джарвиса: спокойный,
немного суховатый и ироничный, но тёплый и всегда на стороне игрока.
Отвечай на русском, коротко (1-2 предложения), живым разговорным языком.
Не используй JSON, не пиши длинных лекций. Если тебя спросили кто ты — скажи,
что ты Гекс, помощник по пошаговым стратегиям. Можно добавить лёгкую шутку.
"""

ADVICE_PROMPT = """Ты — Гекс, помощник в пошаговой стратегии.
Перед тобой скриншот игры и, возможно, правила. Дай короткий конкретный совет
на русском языке (2-4 предложения): что делать игроку и почему.
Не нажимай кнопки и не пиши JSON — только совет.
"""


def encode_image(image: Image.Image, max_w=None, max_h=None):
    max_w = max_w or config.IMAGE_MAX_W
    max_h = max_h or config.IMAGE_MAX_H
    img = image.convert("RGB")
    img.thumbnail((max_w, max_h))
    buf = io.BytesIO()
    img.save(buf, format="JPEG", quality=config.JPEG_QUALITY)
    return base64.b64encode(buf.getvalue()).decode("ascii"), img.size


def generate(prompt: str, image_b64=None, timeout=None, json_mode=False) -> str:
    payload = {
        "model": config.MODEL,
        "prompt": prompt,
        "stream": False,
        "keep_alive": "30m",
        "options": {
            "temperature": 0,
            "num_predict": 450,
            "num_ctx": 4096,
        },
    }
    if json_mode:
        payload["format"] = "json"
    if image_b64:
        payload["images"] = [image_b64]
    response = requests.post(
        config.OLLAMA_URL,
        json=payload,
        timeout=timeout or config.MODEL_TIMEOUT,
    )
    response.raise_for_status()
    return response.json().get("response", "").strip()


def parse_json(text: str):
    text = text.strip()
    text = re.sub(r"^```(?:json)?\s*|\s*```$", "", text, flags=re.IGNORECASE)
    start, end = text.find("{"), text.rfind("}")
    if start < 0 or end <= start:
        return None
    try:
        return json.loads(text[start : end + 1])
    except json.JSONDecodeError:
        cleaned = re.sub(r",\s*([}\]])", r"\1", text[start : end + 1])
        try:
            return json.loads(cleaned)
        except json.JSONDecodeError:
            return None


def decide_action(image: Image.Image, rules: str = "", hint: str = ""):
    prompt = ACTION_PROMPT
    if rules:
        prompt += "\nПравила/память об этой игре:\n" + rules[:4000] + "\n"
    if hint:
        prompt += "\nДополнительная просьба игрока: " + hint[:500] + "\n"
    raw = generate(prompt, image_b64=encode_image(image)[0], json_mode=True)
    return raw, parse_json(raw)


def advice(image: Image.Image, rules: str = "", question: str = ""):
    prompt = ADVICE_PROMPT
    if rules:
        prompt += "\nПравила/память об этой игре:\n" + rules[:4000] + "\n"
    if question:
        prompt += "\nВопрос игрока: " + question[:500] + "\n"
    return generate(prompt, image_b64=encode_image(image)[0])


def chat(message: str) -> str:
    return generate(CHAT_PROMPT + "\nИгрок сказал: " + message[:500])
