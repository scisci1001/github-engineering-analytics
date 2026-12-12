import asyncio
import logging
import random
import time
import math
from collections.abc import AsyncIterator, Awaitable, Callable, Mapping
from datetime import datetime

import httpx

from github_analytics.application.github_pull_request_client import PullRequestSummary
from github_analytics.domain.pull_request import PullRequest
from github_analytics.infrastructure.github.pull_request_mapper import aggregate, summary
from github_analytics.application.github_repository_client import GitHubRepositoryClient
from github_analytics.domain.errors import GitHubApiError, GitHubRateLimitError, RepositoryNotFoundError
from github_analytics.domain.repository import GitHubRepository
from github_analytics.domain.repository_name import split_repository_name


from github_analytics.infrastructure.github.rate_limit import is_rate_limited, retry_delay

logger = logging.getLogger(__name__)

_RETRYABLE_STATUS = frozenset({500, 502, 503, 504})
_RETRYABLE_ERRORS = (httpx.TimeoutException, httpx.NetworkError, httpx.RemoteProtocolError)


class HttpGitHubRepositoryClient(GitHubRepositoryClient):
    def __init__(
        self,
        *,
        token: str | None,
        api_version: str,
        base_url: str = "https://api.github.com",
        client: httpx.AsyncClient | None = None,
        retry_count: int = 4,
        rate_limit_max_wait_seconds: float = 10.0,
        clock: Callable[[], float] = time.time,
        sleep: Callable[[float], Awaitable[None]] = asyncio.sleep,
    ) -> None:
        if not 0 <= retry_count <= 10:
            raise ValueError("retry_count must be between 0 and 10")
        if not math.isfinite(rate_limit_max_wait_seconds) or not 0 <= rate_limit_max_wait_seconds <= 300:
            raise ValueError("rate_limit_max_wait_seconds must be between 0 and 300")
        self._rate_limit_max_wait = rate_limit_max_wait_seconds
        self._clock = clock
        self._retry_count = retry_count
        self._sleep = sleep
        headers = {
            "Accept": "application/vnd.github+json",
            "X-GitHub-Api-Version": api_version,
        }
        if token:
            headers["Authorization"] = f"Bearer {token}"

        self._client = client or httpx.AsyncClient(
            base_url=base_url,
            headers=headers,
            timeout=30.0,
        )
        self._base_url = httpx.URL(base_url)
        self._owns_client = client is None
        self._headers = headers

    async def get_repository(self, full_name: str) -> GitHubRepository:
        owner, repository_name = split_repository_name(full_name)

        response = await self._get(f"/repos/{owner}/{repository_name}", full_name=full_name)

        payload = response.json()

        return GitHubRepository(
            id=None,
            github_id=payload["id"],
            owner=payload["owner"]["login"],
            name=payload["name"],
            full_name=payload["full_name"],
            default_branch=payload["default_branch"],
            html_url=payload["html_url"],
            github_created_at=_parse_github_datetime(payload.get("created_at")),
            github_updated_at=_parse_github_datetime(payload.get("updated_at")),
        )

    async def iter_pull_request_pages(
        self, full_name: str, *, max_pages: int
    ) -> AsyncIterator[list[PullRequestSummary]]:
        owner, name = split_repository_name(full_name)
        async for page in self.iter_pages(
            f"/repos/{owner}/{name}/pulls", max_pages=max_pages,
            params={"state": "all", "sort": "updated", "direction": "desc"},
        ):
            yield [summary(item) for item in page]

    async def get_pull_request(
        self, full_name: str, repository_id: str, number: int, *, max_pages: int = 10
    ) -> PullRequest:
        owner, name = split_repository_name(full_name)
        if number < 1 or max_pages < 1:
            raise ValueError("number and max_pages must be positive")
        path = f"/repos/{owner}/{name}/pulls/{number}"
        response = await self._get(path)
        try:
            detail = response.json()
            if not isinstance(detail, dict) or detail["number"] != number:
                raise ValueError("Unexpected PR detail")
            expected = detail["commits"]
            if type(expected) is not int or expected < 0:
                raise ValueError("Invalid commit count")
        except (ValueError, KeyError, TypeError) as exc:
            raise GitHubApiError(502, "Invalid GitHub PR detail") from exc
        if expected > 250:
            raise GitHubApiError(502, "PR exceeds GitHub commit listing limit of 250")
        commits = [item async for page in self.iter_pages(f"{path}/commits", max_pages=max_pages) for item in page]
        if len(commits) != expected:
            raise GitHubApiError(502, "Incomplete GitHub PR commit snapshot")
        reviews = [item async for page in self.iter_pages(f"{path}/reviews", max_pages=max_pages) for item in page]
        return aggregate(detail, repository_id, commits, reviews)

    async def iter_pages(
        self,
        path: str,
        *,
        max_pages: int,
        params: Mapping[str, str | int] | None = None,
        per_page: int = 100,
    ) -> AsyncIterator[list[dict[str, object]]]:
        """Yield JSON-array pages lazily; fail if the page budget is exhausted."""
        if max_pages < 1:
            raise ValueError("max_pages must be positive")
        if not 1 <= per_page <= 100:
            raise ValueError("per_page must be between 1 and 100")

        url = self._base_url.join(path).copy_merge_params({**(params or {}), "per_page": per_page})
        seen: set[httpx.URL] = set()
        for _ in range(max_pages):
            self._validate_page_url(url)
            if url in seen:
                raise GitHubApiError(502, "GitHub pagination cycle detected")
            seen.add(url)
            response = await self._get(url)
            try:
                payload = response.json()
            except ValueError as exc:
                raise GitHubApiError(502, "Invalid GitHub pagination JSON") from exc
            if not isinstance(payload, list) or not all(isinstance(item, dict) for item in payload):
                raise GitHubApiError(502, "Expected a GitHub JSON array of objects")

            next_link = response.links.get("next")
            next_url = None
            if next_link is not None:
                target = next_link.get("url")
                if not target or not target.startswith(("https://", "http://", "/", "?")):
                    raise GitHubApiError(502, "Invalid GitHub pagination link")
                try:
                    next_url = response.url.join(target)
                except httpx.InvalidURL as exc:
                    raise GitHubApiError(502, "Invalid GitHub pagination URL") from exc
                self._validate_page_url(next_url)
                if next_url in seen:
                    raise GitHubApiError(502, "GitHub pagination cycle detected")

            yield payload
            if next_url is None:
                return
            url = next_url

        raise GitHubApiError(502, "GitHub pagination page budget exhausted")

    def _validate_page_url(self, url: httpx.URL) -> None:
        base = self._base_url
        if (
            (url.scheme, url.host, url.port) != (base.scheme, base.host, base.port)
            or url.userinfo
            or url.fragment
        ):
            raise GitHubApiError(502, "Untrusted GitHub pagination URL")

    async def _get(self, url: str | httpx.URL, *, full_name: str | None = None) -> httpx.Response:
        waited = 0.0
        for attempt in range(self._retry_count + 1):
            try:
                response = await self._client.get(url, headers=self._headers, follow_redirects=False)
            except _RETRYABLE_ERRORS as exc:
                if attempt == self._retry_count:
                    raise GitHubApiError(502, "GitHub transport retry budget exhausted") from exc
                await self._backoff(attempt, type(exc).__name__)
                continue
            except httpx.RequestError as exc:
                raise GitHubApiError(502, "GitHub request failed") from exc

            if response.status_code == 404 and full_name is not None:
                raise RepositoryNotFoundError(full_name)
            if is_rate_limited(response):
                delay = retry_delay(response, self._clock(), attempt)
                if attempt < self._retry_count and delay <= self._rate_limit_max_wait - waited:
                    logger.warning("github_rate_limit_retry", extra={"retry_delay_seconds": delay})
                    await self._sleep(delay)
                    waited += delay
                    continue
                raise GitHubRateLimitError(
                    response.status_code, "GitHub API rate limit reached",
                    retry_after_seconds=math.ceil(delay) if math.isfinite(delay) else None,
                )
            if response.is_success:
                return response
            # Defer server-directed waiting to the next rate-limit slice; never retry early.
            if (
                response.status_code in _RETRYABLE_STATUS
                and attempt < self._retry_count
                and "retry-after" not in response.headers
                and response.headers.get("x-ratelimit-remaining") != "0"
            ):
                await self._backoff(attempt, str(response.status_code))
                continue
            raise GitHubApiError(response.status_code, f"GitHub API request failed with status {response.status_code}")

        raise AssertionError("Unreachable retry state")

    async def _backoff(self, attempt: int, reason: str) -> None:
        ceiling = min(8.0, 2.0 ** attempt)
        delay = random.uniform(ceiling / 2, ceiling)
        logger.warning(
            "github_request_retry",
            extra={"retry_attempt": attempt + 1, "retry_delay_seconds": delay, "retry_reason": reason},
        )
        await self._sleep(delay)

    async def close(self) -> None:
        if self._owns_client:
            await self._client.aclose()


def _parse_github_datetime(value: str | None) -> datetime | None:
    if value is None:
        return None

    return datetime.fromisoformat(value.replace("Z", "+00:00"))
