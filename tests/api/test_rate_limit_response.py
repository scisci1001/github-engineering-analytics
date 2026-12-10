import pytest
from fastapi.testclient import TestClient

from github_analytics.api.dependencies import get_repository_service
from github_analytics.api.security import require_api_key
from github_analytics.app import create_app
from github_analytics.domain.errors import GitHubRateLimitError
from github_analytics.domain.repository import GitHubRepository


@pytest.mark.parametrize("retry_after", [120, None])
def test_rate_limit_response(retry_after: int | None) -> None:
    class RateLimitedService:
        async def register(self, full_name: str) -> GitHubRepository:
            raise GitHubRateLimitError(429, "Rate limit reached", retry_after_seconds=retry_after)

    app = create_app()
    app.dependency_overrides[require_api_key] = lambda: None
    app.dependency_overrides[get_repository_service] = RateLimitedService
    with TestClient(app) as client:
        response = client.post("/repositories", json={"full_name": "fastapi/fastapi"})
    assert response.status_code == 503
    assert response.json() == {"detail": "GitHub API rate limit reached"}
    assert response.headers.get("Retry-After") == (str(retry_after) if retry_after is not None else None)
