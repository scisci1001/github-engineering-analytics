from dataclasses import dataclass
from datetime import datetime
from enum import StrEnum


class SyncResource(StrEnum):
    PULL_REQUESTS = "pull_requests"
    ISSUES = "issues"


class SyncStatus(StrEnum):
    RUNNING = "running"
    COMPLETED = "completed"
    FAILED = "failed"


@dataclass(frozen=True, slots=True)
class SyncState:
    repository_id: str
    resource: SyncResource
    status: SyncStatus
    run_id: str | None
    last_started_at: datetime
    last_completed_at: datetime | None
    checkpoint: datetime | None
    processed_count: int
    last_error: str | None


class SyncOwnershipError(RuntimeError):
    """The run no longer owns the synchronization state."""
