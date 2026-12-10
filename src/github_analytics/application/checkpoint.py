from datetime import datetime, timedelta

from github_analytics.domain.timestamps import normalize_utc


class SyncBudgetExceededError(RuntimeError):
    """The scan exceeded its record budget before reaching its boundary."""


class IncrementalCheckpoint:
    """Track one descending scan; acknowledge only after a successful durable write.

    The caller must exhaust the source or explicitly reach the older boundary,
    and must not signal exhaustion after a pagination or persistence failure.
    """

    def __init__(self, checkpoint: datetime | None, *, max_records: int) -> None:
        if max_records < 1:
            raise ValueError("max_records must be positive")
        self.previous = normalize_utc(checkpoint) if checkpoint is not None else None
        self.max_records = max_records
        self._latest = self.previous
        self._last_seen: datetime | None = None
        self._pending: datetime | None = None
        self._finished = False
        self._failed = False
        self.processed_count = 0

    def issue_since(self) -> str | None:
        # GitHub's since filter is strictly after; replay the equal second.
        if self.previous is None:
            return None
        return (self.previous - timedelta(seconds=1)).isoformat(timespec="seconds").replace("+00:00", "Z")

    def consider(self, updated_at: datetime) -> bool:
        """Return False at the older boundary, otherwise require acknowledge()."""
        if self._finished or self._failed or self._pending is not None:
            raise RuntimeError("Scan is not ready for another record")
        value = normalize_utc(updated_at)
        if self._last_seen is not None and value > self._last_seen:
            self._failed = True
            raise ValueError("Expected descending updated_at order")
        self._last_seen = value
        if self.previous is not None and value < self.previous:
            self._finished = True
            return False
        if self.processed_count >= self.max_records:
            self._failed = True
            raise SyncBudgetExceededError("Record budget exhausted before checkpoint boundary")
        self._pending = value
        return True

    def acknowledge(self) -> None:
        """Record a successfully persisted aggregate, including its child data."""
        if self._pending is None or self._failed:
            raise RuntimeError("No pending record to acknowledge")
        if self._latest is None or self._pending > self._latest:
            self._latest = self._pending
        self.processed_count += 1
        self._pending = None

    def finish_exhausted(self) -> None:
        """Call only after normal exhaustion of all source pages."""
        if self._pending is not None or self._failed:
            raise RuntimeError("Cannot finish an incomplete scan")
        self._finished = True

    def completed_checkpoint(self) -> datetime | None:
        if not self._finished or self._failed or self._pending is not None:
            raise RuntimeError("Checkpoint is unavailable for an incomplete scan")
        return self._latest
