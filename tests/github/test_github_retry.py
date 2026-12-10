import httpx
import pytest

from github_analytics.domain.errors import GitHubApiError, GitHubRateLimitError
from github_analytics.infrastructure.github.client import HttpGitHubRepositoryClient

BASE = "https://api.github.test"
PATH = "/repos/example/project/issues"


@pytest.mark.parametrize("failure", [500, 502, 503, 504, httpx.ReadTimeout, httpx.ConnectError, httpx.RemoteProtocolError])
async def test_transient_failure_recovers(failure: int | type[httpx.RequestError]) -> None:
    calls = 0
    delays: list[float] = []

    async def sleep(delay: float) -> None:
        delays.append(delay)

    def handler(request: httpx.Request) -> httpx.Response:
        nonlocal calls
        calls += 1
        assert request.headers["authorization"] == "Bearer token"
        if calls == 1:
            if isinstance(failure, int):
                return httpx.Response(failure)
            raise failure("temporary failure", request=request)
        return httpx.Response(200, json=[{"id": 1}])

    async with httpx.AsyncClient(base_url=BASE, transport=httpx.MockTransport(handler)) as http:
        client = HttpGitHubRepositoryClient(token="token", api_version="2026-03-10", base_url=BASE,
                                            client=http, retry_count=2, sleep=sleep)
        assert [page async for page in client.iter_pages(PATH, max_pages=1)] == [[{"id": 1}]]
    assert calls == 2
    assert len(delays) == 1
    assert 0.5 <= delays[0] <= 1.0


@pytest.mark.parametrize("network", [False, True])
async def test_retry_exhaustion_and_bounded_backoff(network: bool) -> None:
    calls = 0
    delays: list[float] = []

    async def sleep(delay: float) -> None:
        delays.append(delay)

    def handler(request: httpx.Request) -> httpx.Response:
        nonlocal calls
        calls += 1
        if network:
            raise httpx.ReadTimeout("timeout", request=request)
        return httpx.Response(500)

    async with httpx.AsyncClient(base_url=BASE, transport=httpx.MockTransport(handler)) as http:
        client = HttpGitHubRepositoryClient(token=None, api_version="2026-03-10", base_url=BASE,
                                            client=http, retry_count=5, sleep=sleep)
        with pytest.raises(GitHubApiError) as error:
            _ = [page async for page in client.iter_pages(PATH, max_pages=1)]
    assert error.value.status_code == (502 if network else 500)
    assert calls == 6
    assert len(delays) == 5
    for delay, ceiling in zip(delays, [1, 2, 4, 8, 8], strict=True):
        assert ceiling / 2 <= delay <= ceiling


@pytest.mark.parametrize("status,headers", [(400, {}), (401, {}), (403, {}), (404, {}), (501, {}),
                                             (429, {}), (403, {"x-ratelimit-remaining": "0"}),
                                             (503, {"retry-after": "60"})])
async def test_non_retryable_response(status: int, headers: dict[str, str]) -> None:
    calls = 0

    async def sleep(delay: float) -> None:
        pytest.fail("Unexpected retry")

    def handler(request: httpx.Request) -> httpx.Response:
        nonlocal calls
        calls += 1
        return httpx.Response(status, headers=headers)

    async with httpx.AsyncClient(base_url=BASE, transport=httpx.MockTransport(handler)) as http:
        client = HttpGitHubRepositoryClient(token=None, api_version="2026-03-10", base_url=BASE,
                                            client=http, sleep=sleep)
        error_type = GitHubRateLimitError if status == 429 or headers.get("x-ratelimit-remaining") == "0" else GitHubApiError
        with pytest.raises(error_type):
            _ = [page async for page in client.iter_pages(PATH, max_pages=1)]
    assert calls == 1


async def test_second_page_retry_does_not_repeat_first_page() -> None:
    requests: list[str] = []

    async def sleep(delay: float) -> None:
        pass

    def handler(request: httpx.Request) -> httpx.Response:
        page = request.url.params.get("page", "1")
        requests.append(page)
        if page == "1":
            return httpx.Response(200, json=[{"id": 1}], headers={"Link": f'<{BASE}{PATH}?page=2>; rel="next"'})
        if len(requests) == 2:
            return httpx.Response(502)
        return httpx.Response(200, json=[{"id": 2}])

    async with httpx.AsyncClient(base_url=BASE, transport=httpx.MockTransport(handler)) as http:
        client = HttpGitHubRepositoryClient(token=None, api_version="2026-03-10", base_url=BASE,
                                            client=http, sleep=sleep)
        assert [page async for page in client.iter_pages(PATH, max_pages=2)] == [[{"id": 1}], [{"id": 2}]]
    assert requests == ["1", "2", "2"]


async def test_repository_metadata_retries_through_same_request_method() -> None:
    calls = 0

    async def sleep(delay: float) -> None:
        pass

    def handler(request: httpx.Request) -> httpx.Response:
        nonlocal calls
        calls += 1
        if calls == 1:
            return httpx.Response(503)
        return httpx.Response(200, json={
            "id": 1, "owner": {"login": "example"}, "name": "project",
            "full_name": "example/project", "default_branch": "main",
            "html_url": "https://github.com/example/project",
        })

    async with httpx.AsyncClient(base_url=BASE, transport=httpx.MockTransport(handler)) as http:
        client = HttpGitHubRepositoryClient(token=None, api_version="2026-03-10", base_url=BASE,
                                            client=http, sleep=sleep)
        assert (await client.get_repository("example/project")).github_id == 1
    assert calls == 2
