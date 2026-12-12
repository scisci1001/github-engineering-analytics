from datetime import UTC, datetime

import pytest
from fastapi.testclient import TestClient
from pydantic import ValidationError

from github_analytics.api.dependencies import get_pull_request_sync_service
from github_analytics.app import create_app
from github_analytics.application.checkpoint import SyncBudgetExceededError
from github_analytics.application.pull_request_sync_service import (
    PullRequestSnapshotChangedError,
    SyncAlreadyRunningError,
)
from github_analytics.config.settings import Settings, get_settings
from github_analytics.domain.errors import GitHubApiError, GitHubRateLimitError, RepositoryNotFoundError
from github_analytics.domain.sync_state import SyncOwnershipError, SyncResource, SyncState, SyncStatus

REPOSITORY_ID = "507f1f77bcf86cd799439011"
PATH = f"/repositories/{REPOSITORY_ID}/sync/pull-requests"
HEADERS = {"X-API-Key": "local-test-key"}
NOW = datetime(2026, 12, 12, 20, 0, tzinfo=UTC)


class FakeSyncService:
    def __init__(self, error: Exception | None = None) -> None:
        self.error = error
        self.calls: list[str] = []

    async def synchronize(self, repository_id: str) -> SyncState:
        self.calls.append(repository_id)
        if self.error is not None:
            raise self.error
        return SyncState(
            repository_id=repository_id,
            resource=SyncResource.PULL_REQUESTS,
            status=SyncStatus.COMPLETED,
            run_id=None,
            last_started_at=NOW,
            last_completed_at=NOW,
            checkpoint=NOW,
            processed_count=12,
            last_error=None,
        )


def make_client(service: FakeSyncService, key: str | None = "local-test-key") -> TestClient:
    app = create_app()
    app.dependency_overrides[get_settings] = lambda: Settings(api_key=key)
    app.dependency_overrides[get_pull_request_sync_service] = lambda: service
    return TestClient(app)


def test_sync_returns_completed_state() -> None:
    service = FakeSyncService()
    with make_client(service) as client:
        response = client.post(PATH, headers=HEADERS)
    assert response.status_code == 200
    assert service.calls == [REPOSITORY_ID]
    assert response.json() == {
        "repository_id": REPOSITORY_ID, "resource": "pull_requests", "status": "completed",
        "run_id": None, "last_started_at": "2026-12-12T20:00:00Z",
        "last_completed_at": "2026-12-12T20:00:00Z", "checkpoint": "2026-12-12T20:00:00Z",
        "processed_count": 12, "last_error": None,
    }


@pytest.mark.parametrize("supplied", [None, "wrong"])
def test_sync_requires_key(supplied: str | None) -> None:
    service = FakeSyncService()
    with make_client(service) as client:
        response = client.post(PATH, headers={"X-API-Key": supplied} if supplied else {})
    assert response.status_code == 401
    assert service.calls == []


def test_sync_rejects_unconfigured_key() -> None:
    service = FakeSyncService()
    with make_client(service, key=None) as client:
        response = client.post(PATH, headers=HEADERS)
    assert response.status_code == 503
    assert service.calls == []


@pytest.mark.parametrize("error, expected, detail", [
    (RepositoryNotFoundError(REPOSITORY_ID), 404, f"Repository not found: {REPOSITORY_ID}"),
    (SyncAlreadyRunningError("secret"), 409, "Repository synchronization already running"),
    (PullRequestSnapshotChangedError("secret"), 409, "Pull request snapshot changed during synchronization"),
    (SyncBudgetExceededError("secret"), 409, "Synchronization record budget exceeded"),
    (SyncOwnershipError("secret"), 409, "Synchronization ownership lost; inspect sync state"),
    (GitHubApiError(500, "secret"), 502, "GitHub API request failed"),
])
def test_sync_maps_errors(error: Exception, expected: int, detail: str) -> None:
    service = FakeSyncService(error)
    with make_client(service) as client:
        response = client.post(PATH, headers=HEADERS)
    assert response.status_code == expected
    assert response.json() == {"detail": detail}
    assert service.calls == [REPOSITORY_ID]


def test_sync_preserves_retry_after() -> None:
    service = FakeSyncService(GitHubRateLimitError(429, "secret", retry_after_seconds=120))
    with make_client(service) as client:
        response = client.post(PATH, headers=HEADERS)
    assert response.status_code == 503
    assert response.headers["Retry-After"] == "120"
    assert response.json() == {"detail": "GitHub API rate limit reached"}


def test_sync_openapi_security() -> None:
    operation = create_app().openapi()["paths"]["/repositories/{repository_id}/sync/pull-requests"]["post"]
    assert operation["security"] == [{"APIKeyHeader": []}]
    assert "requestBody" not in operation


@pytest.mark.parametrize("field, value", [
    ("pr_sync_max_records", 0), ("pr_sync_max_records", 5001),
    ("pr_sync_max_pages", 0), ("pr_sync_max_pages", 52),
    ("pr_sync_detail_max_pages", 0), ("pr_sync_detail_max_pages", 21),
])
def test_sync_settings_are_bounded(field: str, value: int) -> None:
    with pytest.raises(ValidationError):
        Settings.model_validate({field: value})
