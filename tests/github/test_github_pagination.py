import httpx
import pytest

from github_analytics.domain.errors import GitHubApiError, GitHubRateLimitError
from github_analytics.infrastructure.github.client import HttpGitHubRepositoryClient

BASE = "https://api.github.test"
PATH = "/repos/example/project/issues"


@pytest.mark.parametrize("items", [[{"id": 1}], []])
async def test_single_page(items: list[dict[str, object]]) -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        assert request.url.params["per_page"] == "100"
        return httpx.Response(200, json=items)

    async with httpx.AsyncClient(base_url=BASE, transport=httpx.MockTransport(handler)) as http:
        client = HttpGitHubRepositoryClient(token="token", api_version="2026-03-10", base_url=BASE, client=http, retry_count=0)
        assert [page async for page in client.iter_pages(PATH, max_pages=1)] == [items]


async def test_multiple_pages_are_lazy_and_follow_exact_next_url() -> None:
    requests: list[httpx.URL] = []

    def handler(request: httpx.Request) -> httpx.Response:
        requests.append(request.url)
        assert request.headers["authorization"] == "Bearer token"
        assert request.headers["x-github-api-version"] == "2026-03-10"
        if len(requests) == 1:
            assert request.url.params["state"] == "all"
            return httpx.Response(200, json=[], headers={"Link": f'<{BASE}/repositories/123/issues?cursor=abc>; rel="next"'})
        assert str(request.url) == f"{BASE}/repositories/123/issues?cursor=abc"
        return httpx.Response(200, json=[{"id": 2}])

    async with httpx.AsyncClient(base_url=BASE, transport=httpx.MockTransport(handler)) as http:
        client = HttpGitHubRepositoryClient(token="token", api_version="2026-03-10", base_url=BASE, client=http, retry_count=0)
        pages = client.iter_pages(PATH, max_pages=2, params={"state": "all"})
        assert requests == []
        assert await anext(pages) == []
        assert len(requests) == 1
        assert await anext(pages) == [{"id": 2}]
        with pytest.raises(StopAsyncIteration):
            await anext(pages)


@pytest.mark.parametrize("target", ["https://evil.example/issues", "http://api.github.test/issues", "https://api.github.test:8443/issues", f"{BASE}{PATH}?per_page=100", "", "garbage"])
async def test_rejects_untrusted_or_cyclic_links(target: str) -> None:
    calls = 0

    def handler(request: httpx.Request) -> httpx.Response:
        nonlocal calls
        calls += 1
        return httpx.Response(200, json=[{"id": 1}], headers={"Link": f'<{target}>; rel="next"'})

    async with httpx.AsyncClient(base_url=BASE, transport=httpx.MockTransport(handler)) as http:
        client = HttpGitHubRepositoryClient(token="token", api_version="2026-03-10", base_url=BASE, client=http, retry_count=0)
        with pytest.raises(GitHubApiError):
            _ = [page async for page in client.iter_pages(PATH, max_pages=3)]
        assert calls == 1


async def test_page_budget_does_not_silently_truncate() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(200, json=[{"id": 1}], headers={"Link": f'<{BASE}{PATH}?page=2>; rel="next"'})

    async with httpx.AsyncClient(base_url=BASE, transport=httpx.MockTransport(handler)) as http:
        client = HttpGitHubRepositoryClient(token=None, api_version="2026-03-10", base_url=BASE, client=http, retry_count=0)
        pages = client.iter_pages(PATH, max_pages=1)
        assert await anext(pages) == [{"id": 1}]
        with pytest.raises(GitHubApiError, match="budget exhausted"):
            await anext(pages)


@pytest.mark.parametrize("status,error", [(500, GitHubApiError), (429, GitHubRateLimitError)])
async def test_second_page_failure(status: int, error: type[GitHubApiError]) -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        if request.url.params.get("page") == "2":
            return httpx.Response(status)
        return httpx.Response(200, json=[{"id": 1}], headers={"Link": f'<{BASE}{PATH}?page=2>; rel="next"'})

    async with httpx.AsyncClient(base_url=BASE, transport=httpx.MockTransport(handler)) as http:
        client = HttpGitHubRepositoryClient(token=None, api_version="2026-03-10", base_url=BASE, client=http, retry_count=0)
        pages = client.iter_pages(PATH, max_pages=2)
        assert await anext(pages) == [{"id": 1}]
        with pytest.raises(error):
            await anext(pages)


@pytest.mark.parametrize("payload", [{"items": []}, [1]])
async def test_invalid_page_payload(payload: object) -> None:
    async with httpx.AsyncClient(base_url=BASE, transport=httpx.MockTransport(lambda _: httpx.Response(200, json=payload))) as http:
        client = HttpGitHubRepositoryClient(token=None, api_version="2026-03-10", base_url=BASE, client=http, retry_count=0)
        with pytest.raises(GitHubApiError, match="JSON array"):
            _ = [page async for page in client.iter_pages(PATH, max_pages=1)]
