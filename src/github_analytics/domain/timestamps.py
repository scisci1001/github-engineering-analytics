from datetime import UTC, datetime


def normalize_utc(value: datetime) -> datetime:
    """Normalize an aware datetime to UTC without guessing its timezone."""
    if value.tzinfo is None or value.utcoffset() is None:
        raise ValueError("Timezone-aware datetime required")
    return value.astimezone(UTC)
