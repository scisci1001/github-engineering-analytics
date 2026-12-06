from datetime import UTC, datetime

from github_analytics.api.schemas import RepositoryResponse
from github_analytics.domain.repository import GitHubRepository


def test_repository_response_serializes_utc_with_explicit_offset() -> None:
    timestamp = datetime(2026, 12, 6, 12, 30, 0, 123000, tzinfo=UTC)
    repository = GitHubRepository(
        id="507f1f77bcf86cd799439011", github_id=1, owner="example", name="repo",
        full_name="example/repo", default_branch="main",
        html_url="https://github.com/example/repo",
        github_created_at=timestamp, github_updated_at=timestamp,
        created_at=timestamp, updated_at=timestamp,
    )
    payload = RepositoryResponse.from_domain(repository).model_dump(mode="json")
    for field in ("github_created_at", "github_updated_at", "created_at", "updated_at"):
        assert payload[field] == "2026-12-06T12:30:00.123000Z"
