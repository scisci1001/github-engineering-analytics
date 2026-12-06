from datetime import datetime, timezone

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from github_analytics.api.dependencies import get_repository_service
from github_analytics.api.security import require_api_key
from github_analytics.application.pagination import Page
from github_analytics.app import create_app
from github_analytics.domain.errors import RepositoryNotFoundError
from github_analytics.domain.repository import GitHubRepository


class FakeRepositoryService:
    async def register(self, full_name: str) -> GitHubRepository:
        assert full_name == "fastapi/fastapi"
        now = datetime.now(timezone.utc)
        return GitHubRepository(
            id="507f1f77bcf86cd799439011",
            github_id=160919119,
            owner="fastapi",
            name="fastapi",
            full_name="fastapi/fastapi",
            default_branch="master",
            html_url="https://github.com/fastapi/fastapi",
            github_created_at=now,
            github_updated_at=now,
            created_at=now,
            updated_at=now,
        )


    async def get_by_id(self, repository_id: str) -> GitHubRepository:
        if repository_id != "507f1f77bcf86cd799439011":
            raise RepositoryNotFoundError(repository_id)
        return await self.register("fastapi/fastapi")

    async def get_by_full_name(self, full_name: str) -> GitHubRepository:
        if full_name != "fastapi/fastapi":
            raise RepositoryNotFoundError(full_name)
        return await self.register(full_name)


    async def list_repositories(self, *, offset: int, limit: int) -> Page[GitHubRepository]:
        return Page(
            items=[await self.register("fastapi/fastapi")] if offset == 0 else [],
            total=1, offset=offset, limit=limit,
        )


def test_register_repository_returns_201() -> None:
    app: FastAPI = create_app()
    app.dependency_overrides[require_api_key] = lambda: None
    app.dependency_overrides[get_repository_service] = lambda: FakeRepositoryService()

    with TestClient(app) as client:
        response = client.post(
            "/repositories",
            json={"full_name": "fastapi/fastapi"},
        )

    assert response.status_code == 201
    body = response.json()
    assert body["full_name"] == "fastapi/fastapi"
    assert body["github_id"] == 160919119


@pytest.mark.parametrize("path, expected_status", [
    ("/repositories/507f1f77bcf86cd799439011", 200),
    ("/repositories/by-name/fastapi/fastapi", 200),
    ("/repositories/507f1f77bcf86cd799439012", 404),
    ("/repositories/invalid", 404),
    ("/repositories/by-name/missing/repo", 404),
])
def test_read_repository_without_api_key(path: str, expected_status: int) -> None:
    app = create_app()
    app.dependency_overrides[get_repository_service] = lambda: FakeRepositoryService()
    with TestClient(app) as client:
        response = client.get(path)
    assert response.status_code == expected_status
    if expected_status == 200:
        assert response.json()["full_name"] == "fastapi/fastapi"
        assert response.json()["id"] == "507f1f77bcf86cd799439011"
    else:
        assert response.json()["detail"].startswith("Repository not found:")


@pytest.mark.parametrize("query, offset, limit, size", [
    ("", 0, 20, 1),
    ("?offset=0&limit=1", 0, 1, 1),
    ("?offset=1&limit=5", 1, 5, 0),
])
def test_list_repositories(query: str, offset: int, limit: int, size: int) -> None:
    app = create_app()
    app.dependency_overrides[get_repository_service] = lambda: FakeRepositoryService()
    with TestClient(app) as client:
        response = client.get(f"/repositories{query}")
    assert response.status_code == 200
    body = response.json()
    assert (body["total"], body["offset"], body["limit"]) == (1, offset, limit)
    assert len(body["items"]) == size
    if size:
        assert body["items"][0]["full_name"] == "fastapi/fastapi"


@pytest.mark.parametrize("query", ["offset=-1", "limit=0", "limit=101", "limit=abc", "offset=abc"])
def test_list_repositories_rejects_invalid_pagination(query: str) -> None:
    app = create_app()
    app.dependency_overrides[get_repository_service] = lambda: FakeRepositoryService()
    with TestClient(app) as client:
        response = client.get(f"/repositories?{query}")
    assert response.status_code == 422
