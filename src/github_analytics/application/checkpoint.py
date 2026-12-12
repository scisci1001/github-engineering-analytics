from collections.abc import Sequence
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
        self._pending: list[datetime] = []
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
        if self._finished or self._failed or self._pending:
            raise RuntimeError("Scan is not ready for another record")
        return self.consider_batch((updated_at,)) == 1

    def consider_batch(self, timestamps: Sequence[datetime]) -> int:
        """Stage the eligible prefix of a descending batch without acknowledging writes.

        Return its length; an older boundary may be reached while writes are pending.
        A budget or ordering failure invalidates the entire scan.
        """
        if self._finished or self._failed or self._pending:
            raise RuntimeError("Scan is not ready for another batch")
        try:
            for timestamp in timestamps:
                value = normalize_utc(timestamp)
                if self._last_seen is not None and value > self._last_seen:
                    raise ValueError("Expected descending updated_at order")
                self._last_seen = value
                if self.previous is not None and value < self.previous:
                    self._finished = True
                    break
                if self.processed_count + len(self._pending) >= self.max_records:
                    raise SyncBudgetExceededError("Record budget exhausted before checkpoint boundary")
                self._pending.append(value)
        except Exception:
            self._failed = True
            raise
        return len(self._pending)

    def acknowledge(self) -> None:
        """Acknowledge one successfully persisted aggregate."""
        self.acknowledge_batch(1)

    def acknowledge_batch(self, processed_count: int) -> None:
        """Acknowledge a whole successful bulk write, never a partial result."""
        if not self._pending or self._failed:
            raise RuntimeError("No pending batch to acknowledge")
        if processed_count != len(self._pending):
            self._failed = True
            raise ValueError("Bulk write count does not match pending batch")
        latest = max(self._pending)
        if self._latest is None or latest > self._latest:
            self._latest = latest
        self.processed_count += processed_count
        self._pending.clear()

    def abort(self) -> None:
        """Invalidate the scan after a retrieval or persistence failure."""
        self._failed = True

    def finish_exhausted(self) -> None:
        """Call only after normal exhaustion of all source pages."""
        if self._pending or self._failed:
            raise RuntimeError("Cannot finish an incomplete scan")
        self._finished = True

    def completed_checkpoint(self) -> datetime | None:
        if not self._finished or self._failed or self._pending:
            raise RuntimeError("Checkpoint is unavailable for an incomplete scan")
        return self._latest
