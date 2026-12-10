from collections.abc import Sequence
from dataclasses import dataclass
from typing import Protocol

from github_analytics.domain.pull_request import PullRequest


@dataclass(frozen=True, slots=True)
class BulkUpsertResult:
    matched_count: int
    modified_count: int
    upserted_count: int

    @property
    def processed_count(self) -> int:
        return self.matched_count + self.upserted_count


class PullRequestRepository(Protocol):
    async def bulk_upsert(self, pull_requests: Sequence[PullRequest]) -> BulkUpsertResult: ...

    async def find_by_number(self, repository_id: str, number: int) -> PullRequest | None: ...
