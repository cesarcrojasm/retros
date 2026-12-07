import base64
import json
import logging
from decimal import Decimal, InvalidOperation

import httpx

from app.core.config import get_settings

logger = logging.getLogger(__name__)
GEMINI_ENDPOINT = "https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent"
SUPPORTED_MEDIA_TYPES = {"image/jpeg", "image/png", "image/webp", "image/heic", "image/heif"}
PROMPT = (
    "Read only the digital hour-meter near the top of this machine dashboard photo: "
    "the number followed by h. Ignore every other gauge, icon, and number. "
    'Return only JSON in exactly this shape: {"hours": 18089.0} or {"hours": null} '
    "if the hour-meter cannot be read reliably. Do not guess. No prose, no markdown fences."
)


def extract_hours(image_bytes: bytes, media_type: str) -> tuple[Decimal | None, str]:
    settings = get_settings()
    if not settings.gemini_api_key:
        return None, "GEMINI_API_KEY is not configured. Enter the reading manually."
    if media_type not in SUPPORTED_MEDIA_TYPES:
        return None, "The uploaded image format is not supported for automatic reading. Enter the reading manually."

    url = GEMINI_ENDPOINT.format(model=settings.gemini_model)
    body = {
        "contents": [{
            "parts": [
                {"inline_data": {"mime_type": media_type, "data": base64.b64encode(image_bytes).decode("ascii")}},
                {"text": PROMPT},
            ],
        }],
        "generationConfig": {"temperature": 0, "maxOutputTokens": 200},
    }
    try:
        response = httpx.post(url, params={"key": settings.gemini_api_key}, json=body, timeout=30)
        response.raise_for_status()
        data = response.json()
        parts = data["candidates"][0]["content"]["parts"]
        text = "".join(part.get("text", "") for part in parts).strip()
    except (httpx.HTTPError, KeyError, IndexError, ValueError):
        logger.exception("Gemini vision request failed")
        return None, "The vision service could not read this photo. Enter the reading manually."

    try:
        payload = json.loads(text)
        raw_hours = payload.get("hours") if isinstance(payload, dict) else None
        if raw_hours is None or isinstance(raw_hours, bool):
            return None, "The number could not be read automatically. Enter it manually."
        hours = Decimal(str(raw_hours))
        if not hours.is_finite() or hours < 0 or hours > Decimal("999999999.9"):
            raise InvalidOperation
        return hours.quantize(Decimal("0.1")), ""
    except (json.JSONDecodeError, InvalidOperation, TypeError, ValueError):
        logger.warning("Vision model returned an unreadable hour-meter response")
        return None, "The number could not be read automatically. Enter it manually."
