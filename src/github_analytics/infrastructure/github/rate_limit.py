import math
from email.utils import parsedate_to_datetime

import httpx


def is_rate_limited(response: httpx.Response) -> bool:
    if response.status_code == 429:
        return True
    if response.status_code != 403:
        return False
    if response.headers.get('x-ratelimit-remaining') == '0' or 'retry-after' in response.headers:
        return True
    try:
        payload = response.json()
    except ValueError:
        return False
    message = payload.get('message', '') if isinstance(payload, dict) else ''
    return isinstance(message, str) and ('secondary rate limit' in message.lower() or 'abuse detection' in message.lower())


def _seconds(value: str | None) -> float | None:
    try:
        result = float(value) if value is not None else -1.0
        return result if math.isfinite(result) and result >= 0 else None
    except ValueError:
        return None


def retry_delay(response: httpx.Response, now: float, attempt: int) -> float:
    raw = response.headers.get('retry-after')
    delay = _seconds(raw)
    if delay is None and raw:
        try:
            date = parsedate_to_datetime(raw)
            if date.tzinfo is not None:
                delay = max(0.0, date.timestamp() - now)
        except (ValueError, OverflowError, TypeError, OSError):
            pass
    if response.headers.get('x-ratelimit-remaining') == '0':
        reset = _seconds(response.headers.get('x-ratelimit-reset'))
        if reset is None:
            # A missing primary reset makes a safe automatic retry impossible.
            return math.inf
        delay = max(delay or 0.0, reset - now + 1.0)
    if delay is None:
        delay = 60.0 * 2 ** attempt
    return max(1.0, delay)
