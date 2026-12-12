import asyncio
import logging

from github_analytics.application.checkpoint import IncrementalCheckpoint
from github_analytics.application.github_pull_request_client import GitHubPullRequestClient
from github_analytics.application.pull_request_repository import PullRequestRepository
from github_analytics.application.repository_repository import RepositoryRepository
from github_analytics.application.sync_state_repository import SyncStateRepository
from github_analytics.domain.errors import RepositoryNotFoundError
from github_analytics.domain.sync_state import SyncResource, SyncState

logger = logging.getLogger(__name__)


class SyncAlreadyRunningError(RuntimeError):
    """Another synchronization owns the repository."""


class PullRequestSnapshotChangedError(RuntimeError):
    """The listing and detail snapshots disagree."""


class PullRequestSyncService:
    def __init__(
        self,
        repositories: RepositoryRepository,
        github: GitHubPullRequestClient,
        pull_requests: PullRequestRepository,
        sync_states: SyncStateRepository,
        *,
        max_records: int = 500,
        max_pages: int = 6,
        detail_max_pages: int = 10,
    ) -> None:
        if min(max_records, max_pages, detail_max_pages) < 1:
            raise ValueError("Sync budgets must be positive")
        self._repositories = repositories
        self._github = github
        self._pull_requests = pull_requests
        self._sync_states = sync_states
        self._max_records = max_records
        self._max_pages = max_pages
        self._detail_max_pages = detail_max_pages

    async def synchronize(self, repository_id: str) -> SyncState:
        repository = await self._repositories.find_by_id(repository_id)
        if repository is None or repository.id is None:
            raise RepositoryNotFoundError(repository_id)
        state = await self._sync_states.try_start(repository.id, SyncResource.PULL_REQUESTS)
        if state is None:
            raise SyncAlreadyRunningError("Repository synchronization already running")

        tracker: IncrementalCheckpoint | None = None
        try:
            tracker = IncrementalCheckpoint(state.checkpoint, max_records=self._max_records)
            seen: set[int] = set()
            pages = self._github.iter_pull_request_pages(repository.full_name, max_pages=self._max_pages)
            # Protocol exposes AsyncIterator, not necessarily an async generator with aclose().
            async for page in pages:
                count = tracker.consider_batch([summary.updated_at for summary in page])
                batch = []
                for summary in page[:count]:
                    if summary.number in seen:
                        raise PullRequestSnapshotChangedError("Duplicate pull request in listing")
                    seen.add(summary.number)
                    pr = await self._github.get_pull_request(
                        repository.full_name, repository.id, summary.number, max_pages=self._detail_max_pages
                    )
                    if (pr.repository_id != repository.id or pr.number != summary.number
                            or pr.updated_at != summary.updated_at):
                        raise PullRequestSnapshotChangedError("Pull request changed during synchronization")
                    batch.append(pr)
                if batch:
                    result = await self._pull_requests.bulk_upsert(batch)
                    tracker.acknowledge_batch(result.processed_count)
                if count < len(page):
                    break
            else:
                tracker.finish_exhausted()
            checkpoint = tracker.completed_checkpoint()
        except (Exception, asyncio.CancelledError) as exc:
            if tracker is not None:
                tracker.abort()
            try:
                await self._sync_states.fail(
                    state, error=f"Pull request synchronization failed: {type(exc).__name__}",
                    processed_count=tracker.processed_count if tracker is not None else 0,
                )
            except (Exception, asyncio.CancelledError):
                logger.error("pull_request_sync_failure_state_not_saved")
            raise

        # A failed completion acknowledgement may mean the write actually succeeded.
        # Do not attempt to mark the run failed after an ambiguous completion.
        return await self._sync_states.complete(
            state, checkpoint=checkpoint, processed_count=tracker.processed_count
        )
