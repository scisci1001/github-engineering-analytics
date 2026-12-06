import pytest
from fastapi.testclient import TestClient

from github_analytics.api.dependencies import get_repository_service
from github_analytics.app import create_app
from github_analytics.config.settings import Settings, get_settings
from github_analytics.domain.repository import GitHubRepository


class FakeService:
    async def register(self, full_name: str) -> GitHubRepository:
        return GitHubRepository(
            id="507f1f77bcf86cd799439011", github_id=1, owner="fastapi",
            name="fastapi", full_name=full_name, default_branch="master",
            html_url="https://github.com/fastapi/fastapi",
        )


@pytest.mark.parametrize("configured, supplied, expected", [
    ("local-key", "local-key", 201),
    ("local-key", None, 401),
    ("local-key", "wrong", 401),
    (None, "local-key", 503),
    ("", "local-key", 503),
    ("ékezet", "local-key", 503),
    ("with space", "local-key", 503),
])
def test_api_key(configured: str | None, supplied: str | None, expected: int) -> None:
    app = create_app()
    app.dependency_overrides[get_settings] = lambda: Settings(api_key=configured)
    app.dependency_overrides[get_repository_service] = lambda: FakeService()
    with TestClient(app) as client:
        response = client.post("/repositories", json={"full_name": "fastapi/fastapi"},
                               headers={"X-API-Key": supplied} if supplied else {})
    assert response.status_code == expected


def test_non_ascii_header_is_rejected() -> None:
    app = create_app()
    app.dependency_overrides[get_settings] = lambda: Settings(api_key="local-key")
    app.dependency_overrides[get_repository_service] = lambda: FakeService()
    with TestClient(app) as client:
        response = client.post("/repositories", json={"full_name": "fastapi/fastapi"},
                               headers=[(b"X-API-Key", b"\xe9")])
    assert response.status_code == 401


def test_openapi_declares_api_key_only_for_write() -> None:
    schema = create_app().openapi()
    assert schema["components"]["securitySchemes"]["APIKeyHeader"]["name"] == "X-API-Key"
    assert schema["paths"]["/repositories"]["post"]["security"] == [{"APIKeyHeader": []}]
    assert not schema["paths"]["/repositories"]["get"].get("security")


@pytest.mark.parametrize("name", ["", "fastapi", "fastapi/a/b", "fastapi/..", "fastapi/a?b", "fastapi/a#b", "fastapi/%2e", " fastapi/fastapi"])
def test_invalid_name_returns_422(name: str) -> None:
    app = create_app()
    app.dependency_overrides[get_settings] = lambda: Settings(api_key="local-key")
    class MustNotRun:
        async def register(self, full_name: str) -> GitHubRepository:
            raise AssertionError("Invalid name reached service")
    app.dependency_overrides[get_repository_service] = lambda: MustNotRun()
    with TestClient(app) as client:
        response = client.post("/repositories", json={"full_name": name}, headers={"X-API-Key": "local-key"})
    assert response.status_code == 422
