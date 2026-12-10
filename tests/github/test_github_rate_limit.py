import httpx
import pytest

from github_analytics.domain.errors import GitHubApiError, GitHubRateLimitError
from github_analytics.infrastructure.github.client import HttpGitHubRepositoryClient


@pytest.mark.parametrize('status,headers,message,expected_delay,success', [
    (429, {'retry-after': '3'}, '', 3, True),
    (403, {'x-ratelimit-remaining': '0', 'x-ratelimit-reset': '1005'}, '', 6, True),
    (429, {'retry-after': '2', 'x-ratelimit-remaining': '0', 'x-ratelimit-reset': '1005'}, '', 6, True),
    (429, {'retry-after': '30'}, '', 30, False),
    (403, {}, 'secondary rate limit exceeded', 60, False),
    (429, {'retry-after': 'invalid'}, '', 60, False),
    (403, {'x-ratelimit-remaining': '0'}, '', None, False),
    (429, {'retry-after': 'Thu, 01 Jan 1970 00:16:45 GMT'}, '', 5, True),
])
async def test_rate_limit(status, headers, message, expected_delay, success):
    delays = []
    calls = 0

    async def sleep(delay):
        delays.append(delay)

    def handler(request):
        nonlocal calls
        calls += 1
        if calls == 1:
            return httpx.Response(status, headers=headers, json={'message': message})
        return httpx.Response(200, json=[{'id': 1}])

    async with httpx.AsyncClient(base_url='https://api.github.test', transport=httpx.MockTransport(handler)) as http:
        client = HttpGitHubRepositoryClient(token=None, api_version='2026-03-10', base_url='https://api.github.test',
                                            client=http, clock=lambda: 1000, sleep=sleep)
        if success:
            assert [page async for page in client.iter_pages('/issues', max_pages=1)] == [[{'id': 1}]]
            assert delays == [expected_delay]
            assert calls == 2
        else:
            with pytest.raises(GitHubRateLimitError) as error:
                _ = [page async for page in client.iter_pages('/issues', max_pages=1)]
            assert error.value.retry_after_seconds == expected_delay
            assert not delays
            assert calls == 1


@pytest.mark.parametrize('retries,budget,expected_calls', [(4, 10, 3), (0, 10, 1), (4, 0, 1)])
async def test_rate_limit_retry_budget(retries, budget, expected_calls):
    calls = 0
    delays = []

    async def sleep(delay):
        delays.append(delay)

    def handler(request):
        nonlocal calls
        calls += 1
        return httpx.Response(429, headers={'retry-after': '4'})

    async with httpx.AsyncClient(base_url='https://api.github.test', transport=httpx.MockTransport(handler)) as http:
        client = HttpGitHubRepositoryClient(token=None, api_version='2026-03-10', base_url='https://api.github.test',
                                            client=http, retry_count=retries, rate_limit_max_wait_seconds=budget, sleep=sleep)
        with pytest.raises(GitHubRateLimitError):
            _ = [page async for page in client.iter_pages('/issues', max_pages=1)]
    assert calls == expected_calls
    assert sum(delays) <= budget
