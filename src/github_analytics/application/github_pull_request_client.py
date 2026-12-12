from collections.abc import AsyncIterator
from dataclasses import dataclass
from datetime import datetime
from typing import Protocol

from github_analytics.domain.pull_request import PullRequest
from github_analytics.domain.timestamps import normalize_utc


@dataclass(frozen=True, slots=True)
class PullRequestSummary:
    number: int
    updated_at: datetime

    def __post_init__(self) -> None:
        object.__setattr__(self, "updated_at", normalize_utc(self.updated_at))


class GitHubPullRequestClient(Protocol):
    def iter_pull_request_pages(
        self, full_name: str, *, max_pages: int
    ) -> AsyncIterator[list[PullRequestSummary]]: ...

    async def get_pull_request(
        self, full_name: str, repository_id: str, number: int, *, max_pages: int = 10
    ) -> PullRequest: ...
