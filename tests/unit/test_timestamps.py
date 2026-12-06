from dataclasses import replace
from datetime import UTC, datetime, timedelta, timezone

import pytest

from github_analytics.domain.repository import GitHubRepository
from github_analytics.domain.timestamps import normalize_utc


def test_normalize_utc_preserves_instant() -> None:
    value = datetime(2026, 12, 6, 13, 30, tzinfo=timezone(timedelta(hours=1)))
    normalized = normalize_utc(value)
    assert normalized == datetime(2026, 12, 6, 12, 30, tzinfo=UTC)
    assert normalized.tzinfo is UTC


def test_normalize_utc_rejects_naive_datetime() -> None:
    with pytest.raises(ValueError, match="Timezone-aware"):
        normalize_utc(datetime(2026, 12, 6, 12, 30))


@pytest.mark.parametrize("field", ["github_created_at", "github_updated_at", "created_at", "updated_at"])
def test_repository_normalizes_timestamps(field: str) -> None:
    repository = GitHubRepository(
        id=None, github_id=1, owner="example", name="repo",
        full_name="example/repo", default_branch="main",
        html_url="https://github.com/example/repo",
    )
    assert getattr(repository, field) is None
    value = datetime(2026, 12, 6, 13, 30, tzinfo=timezone(timedelta(hours=1)))
    updated = replace(repository, **{field: value})
    assert getattr(updated, field).tzinfo is UTC
    assert getattr(updated, field) == datetime(2026, 12, 6, 12, 30, tzinfo=UTC)
    with pytest.raises(ValueError, match="Timezone-aware"):
        replace(repository, **{field: value.replace(tzinfo=None)})
