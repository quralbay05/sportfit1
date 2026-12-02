"""Ovqat fotosidan taxminiy kaloriyani aniqlash.

Asosiy funksiya: estimate_calories(image)
  image - rasmning baytlari (bytes) yoki base64 satr (App.data["food"] shu formatda saqlanadi).
  Qaytaradi: {"dish", "kcal", "min", "max", "confidence"}
  Xato bo'lsa: CalorieError.

Talab: ANTHROPIC_API_KEY muhit o'zgaruvchisi. Qo'shimcha kutubxona kerak emas (faqat stdlib).
"""
import base64
import json
import os
import re
import urllib.error
import urllib.request

API_URL = "https://api.anthropic.com/v1/messages"
API_VERSION = "2023-06-01"
MODEL = "claude-haiku-5-5"
MAX_BYTES = 4 * 1024 * 1024

PROMPT = (
    "Look at this photo of a meal. Estimate the total calories of the food visible. "
    "Assume a typical single serving. Reply ONLY with a JSON object, no other text, in this form: "
    '{"dish": "<short dish name in Uzbek>", "kcal": <integer>, '
    '"range": [<min integer>, <max integer>], "confidence": "low" | "medium" | "high"}. '
    "If there is no food in the photo, return "
    '{"dish": "", "kcal": 0, "range": [0, 0], "confidence": "low"}.'
)


class CalorieError(Exception):
    """Foydalanuvchiga ko'rsatish mumkin bo'lgan xato."""


def _to_bytes(image):
    if isinstance(image, str):
        try:
            return base64.b64decode(image, validate=False)
        except (ValueError, TypeError) as e:
            raise CalorieError("Rasm formati noto'g'ri") from e
    return bytes(image)


def _media_type(raw):
    if raw.startswith(b"\x89PNG"):
        return "image/png"
    if raw.startswith(b"\xff\xd8\xff"):
        return "image/jpeg"
    if raw.startswith(b"GIF8"):
        return "image/gif"
    if raw[:4] == b"RIFF" and raw[8:12] == b"WEBP":
        return "image/webp"
    raise CalorieError("Faqat PNG, JPEG, GIF yoki WebP rasm qabul qilinadi")


def parse_reply(text):
    """Model javobidan JSON ni ajratib oladi va tekshiradi."""
    match = re.search(r"\{.*\}", text, re.S)
    if not match:
        raise CalorieError("Javobni o'qib bo'lmadi")
    try:
        data = json.loads(match.group(0))
        kcal = int(round(float(data["kcal"])))
        low, high = data.get("range", [kcal, kcal])
        return {
            "dish": str(data.get("dish", "")),
            "kcal": kcal,
            "min": int(round(float(low))),
            "max": int(round(float(high))),
            "confidence": str(data.get("confidence", "low")),
        }
    except (ValueError, KeyError, TypeError) as e:
        raise CalorieError("Javobni o'qib bo'lmadi") from e


def estimate_calories(image, timeout=30):
    raw = _to_bytes(image)
    if not raw:
        raise CalorieError("Rasm bo'sh")
    if len(raw) > MAX_BYTES:
        raise CalorieError("Rasm 4 MB dan katta")
    media_type = _media_type(raw)

    api_key = os.environ.get("ANTHROPIC_API_KEY")
    if not api_key:
        raise CalorieError("ANTHROPIC_API_KEY sozlanmagan")

    body = {
        "model": MODEL,
        "max_tokens": 300,
        "messages": [{
            "role": "user",
            "content": [
                {"type": "image",
                 "source": {"type": "base64", "media_type": media_type,
                            "data": base64.b64encode(raw).decode("ascii")}},
                {"type": "text", "text": PROMPT},
            ],
        }],
    }
    req = urllib.request.Request(
        API_URL,
        data=json.dumps(body).encode("utf-8"),
        headers={"x-api-key": api_key,
                 "anthropic-version": API_VERSION,
                 "content-type": "application/json"},
        method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            payload = json.loads(resp.read().decode("utf-8"))
    except urllib.error.URLError as e:
        raise CalorieError("Internet yoki server xatosi") from e
    except ValueError as e:
        raise CalorieError("Serverdan noto'g'ri javob keldi") from e

    text = "".join(block.get("text", "") for block in payload.get("content", [])
                   if block.get("type") == "text")
    return parse_reply(text)


def format_result(result):
    """Ekranda ko'rsatish uchun matn."""
    if not result["dish"] or result["kcal"] == 0:
        return "Ovqat aniqlanmadi"
    return f"{result['dish']}: taxminan {result['kcal']} kkal ({result['min']}–{result['max']})"
