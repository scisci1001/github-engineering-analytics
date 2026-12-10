from datetime import UTC, datetime, timedelta, timezone

import pytest

from github_analytics.application.checkpoint import IncrementalCheckpoint, SyncBudgetExceededError

BASE = datetime(2026, 12, 10, 14, tzinfo=UTC)


def test_equal_timestamps_are_replayed_and_older_boundary_stops() -> None:
    scan = IncrementalCheckpoint(BASE, max_records=3)
    for value in (BASE + timedelta(seconds=5), BASE, BASE):
        assert scan.consider(value)
        scan.acknowledge()
    assert not scan.consider(BASE - timedelta(seconds=1))
    assert scan.completed_checkpoint() == BASE + timedelta(seconds=5)
    assert scan.processed_count == 3


def test_initial_scan_advances_only_after_exhaustion() -> None:
    scan = IncrementalCheckpoint(None, max_records=1)
    assert scan.consider(BASE)
    scan.acknowledge()
    with pytest.raises(RuntimeError):
        scan.completed_checkpoint()
    scan.finish_exhausted()
    assert scan.completed_checkpoint() == BASE


def test_budget_exhaustion_cannot_publish_checkpoint() -> None:
    scan = IncrementalCheckpoint(None, max_records=1)
    assert scan.consider(BASE)
    scan.acknowledge()
    with pytest.raises(SyncBudgetExceededError):
        scan.consider(BASE - timedelta(seconds=1))
    with pytest.raises(RuntimeError):
        scan.finish_exhausted()
    with pytest.raises(RuntimeError):
        scan.completed_checkpoint()


@pytest.mark.parametrize("previous", [None, BASE])
def test_empty_scan_preserves_checkpoint(previous: datetime | None) -> None:
    scan = IncrementalCheckpoint(previous, max_records=1)
    scan.finish_exhausted()
    assert scan.completed_checkpoint() == previous


def test_pending_write_prevents_completion() -> None:
    scan = IncrementalCheckpoint(BASE, max_records=2)
    assert scan.consider(BASE)
    with pytest.raises(RuntimeError):
        scan.finish_exhausted()
    with pytest.raises(RuntimeError):
        scan.completed_checkpoint()


def test_descending_order_violation_fails_scan() -> None:
    scan = IncrementalCheckpoint(BASE, max_records=2)
    assert scan.consider(BASE)
    scan.acknowledge()
    with pytest.raises(ValueError):
        scan.consider(BASE + timedelta(seconds=1))
    with pytest.raises(RuntimeError):
        scan.completed_checkpoint()


def test_issue_since_replays_equal_second() -> None:
    assert IncrementalCheckpoint(BASE, max_records=1).issue_since() == "2026-12-10T13:59:59Z"
    assert IncrementalCheckpoint(None, max_records=1).issue_since() is None


def test_utc_normalization() -> None:
    scan = IncrementalCheckpoint(BASE, max_records=1)
    assert scan.consider(BASE.astimezone(timezone(timedelta(hours=2))))
    scan.acknowledge()
    scan.finish_exhausted()
    assert scan.completed_checkpoint() == BASE


def test_naive_timestamp_rejected() -> None:
    scan = IncrementalCheckpoint(BASE, max_records=1)
    with pytest.raises(ValueError):
        scan.consider(BASE.replace(tzinfo=None))


def test_invalid_budget_rejected() -> None:
    with pytest.raises(ValueError):
        IncrementalCheckpoint(None, max_records=0)


def test_acknowledgement_without_record_rejected() -> None:
    scan = IncrementalCheckpoint(None, max_records=1)
    with pytest.raises(RuntimeError):
        scan.acknowledge()
