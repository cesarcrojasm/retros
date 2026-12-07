import json
import logging
from decimal import Decimal, InvalidOperation

from anthropic import Anthropic, APIError

from app.core.config import get_settings

logger = logging.getLogger(__name__)
PROMPT = (
    "Read only the digital hour-meter near the top of this machine dashboard photo: "
    "the number followed by h. Ignore every other gauge, icon, and number. "
    'Return only JSON in exactly this shape: {"hours": 18089.0} or {"hours": null} '
    "if the hour-meter cannot be read reliably. Do not guess."
)


def extract_hours(image_bytes: bytes, media_type: str) -> tuple[Decimal | None, str]:
    settings = get_settings()
    if not settings.anthropic_api_key:
        return None, "ANTHROPIC_API_KEY is not configured. Enter the reading manually."
    if media_type not in {"image/jpeg", "image/png", "image/webp", "image/gif"}:
        return None, "The uploaded image format is not supported for automatic reading. Enter the reading manually."

    import base64

    try:
        response = Anthropic(api_key=settings.anthropic_api_key, timeout=30, max_retries=0).messages.create(
            model=settings.anthropic_model,
            max_tokens=80,
            temperature=0,
            messages=[{
                "role": "user",
                "content": [
                    {"type": "image", "source": {"type": "base64", "media_type": media_type, "data": base64.b64encode(image_bytes).decode("ascii")}},
                    {"type": "text", "text": PROMPT},
                ],
            }],
        )
    except APIError:
        logger.exception("Anthropic vision request failed")
        return None, "The vision service could not read this photo. Enter the reading manually."

    text = "".join(block.text for block in response.content if block.type == "text").strip()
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
