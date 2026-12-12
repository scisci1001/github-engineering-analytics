from dataclasses import replace
from datetime import UTC, datetime, timedelta
from unittest.mock import AsyncMock, Mock

import pytest

from github_analytics.application.checkpoint import SyncBudgetExceededError
from github_analytics.application.github_pull_request_client import PullRequestSummary
from github_analytics.application.pull_request_repository import BulkUpsertResult
from github_analytics.application.pull_request_sync_service import (
    PullRequestSnapshotChangedError,
    PullRequestSyncService,
    SyncAlreadyRunningError,
)
from github_analytics.domain.errors import RepositoryNotFoundError
from github_analytics.domain.pull_request import GitHubUser, PullRequest, PullRequestState
from github_analytics.domain.repository import GitHubRepository
from github_analytics.domain.sync_state import SyncResource, SyncState, SyncStatus

NOW = datetime(2026, 12, 12, tzinfo=UTC)
RID = '507f1f77bcf86cd799439011'


def setup_service(pages, *, checkpoint=None, max_records=500):
    repos = Mock()
    repos.find_by_id = AsyncMock(return_value=GitHubRepository(RID, 1, 'a', 'b', 'a/b', 'main', 'https://github.com/a/b'))
    state = SyncState(RID, SyncResource.PULL_REQUESTS, SyncStatus.RUNNING, 'run', NOW, None, checkpoint, 0, None)
    states = Mock()
    states.try_start = AsyncMock(return_value=state)
    states.complete = AsyncMock(return_value=replace(state, status=SyncStatus.COMPLETED, run_id=None))
    states.fail = AsyncMock()
    github = Mock()

    async def iterate(*args, **kwargs):
        for page in pages:
            yield page

    async def detail(full_name, repository_id, number, **kwargs):
        summary = next(s for page in pages for s in page if s.number == number)
        return PullRequest(None, repository_id, number, number, 'PR', GitHubUser(1, 'a'), PullRequestState.OPEN,
                           False, NOW - timedelta(days=1), summary.updated_at)

    github.iter_pull_request_pages = Mock(side_effect=iterate)
    github.get_pull_request = AsyncMock(side_effect=detail)
    prs = Mock()
    prs.bulk_upsert = AsyncMock(side_effect=lambda batch: BulkUpsertResult(0, 0, len(batch)))
    service = PullRequestSyncService(repos, github, prs, states, max_records=max_records)
    return service, repos, github, prs, states, state


@pytest.mark.asyncio
async def test_success_and_checkpoint_boundary():
    older = NOW - timedelta(seconds=1)
    service, _, github, prs, states, state = setup_service(
        [[PullRequestSummary(2, NOW), PullRequestSummary(1, older)]], checkpoint=NOW)
    await service.synchronize(RID)
    assert github.get_pull_request.await_count == 1
    assert prs.bulk_upsert.await_count == 1
    states.complete.assert_awaited_once_with(state, checkpoint=NOW, processed_count=1)
    states.fail.assert_not_awaited()


@pytest.mark.asyncio
async def test_empty_scan():
    service, _, _, prs, states, state = setup_service([], checkpoint=NOW)
    await service.synchronize(RID)
    prs.bulk_upsert.assert_not_awaited()
    states.complete.assert_awaited_once_with(state, checkpoint=NOW, processed_count=0)


@pytest.mark.asyncio
async def test_missing_repository():
    service, repos, _, _, states, _ = setup_service([])
    repos.find_by_id.return_value = None
    with pytest.raises(RepositoryNotFoundError):
        await service.synchronize(RID)
    states.try_start.assert_not_awaited()


@pytest.mark.asyncio
async def test_busy_repository():
    service, _, github, _, states, _ = setup_service([])
    states.try_start.return_value = None
    with pytest.raises(SyncAlreadyRunningError):
        await service.synchronize(RID)
    github.iter_pull_request_pages.assert_not_called()
    states.fail.assert_not_awaited()


@pytest.mark.asyncio
async def test_bulk_failure_preserves_acknowledged_count():
    service, _, _, prs, states, state = setup_service([[PullRequestSummary(2, NOW)], [PullRequestSummary(1, NOW)]])
    prs.bulk_upsert.side_effect = [BulkUpsertResult(0, 0, 1), RuntimeError('write failure')]
    with pytest.raises(RuntimeError, match='write failure'):
        await service.synchronize(RID)
    states.complete.assert_not_awaited()
    states.fail.assert_awaited_once_with(state, error='Pull request synchronization failed: RuntimeError', processed_count=1)


@pytest.mark.asyncio
async def test_count_mismatch():
    service, _, _, prs, states, _ = setup_service([[PullRequestSummary(1, NOW)]])
    prs.bulk_upsert.side_effect = None
    prs.bulk_upsert.return_value = BulkUpsertResult(0, 0, 0)
    with pytest.raises(ValueError):
        await service.synchronize(RID)
    states.complete.assert_not_awaited()
    states.fail.assert_awaited_once()


@pytest.mark.asyncio
async def test_changed_snapshot():
    service, _, github, prs, states, _ = setup_service([[PullRequestSummary(1, NOW)]])
    detail = await github.get_pull_request.side_effect('a/b', RID, 1)
    github.get_pull_request.side_effect = None
    github.get_pull_request.return_value = replace(detail, updated_at=NOW + timedelta(seconds=1))
    with pytest.raises(PullRequestSnapshotChangedError):
        await service.synchronize(RID)
    prs.bulk_upsert.assert_not_awaited()
    states.complete.assert_not_awaited()


@pytest.mark.asyncio
async def test_budget_exhaustion():
    service, _, _, prs, states, _ = setup_service([[PullRequestSummary(2, NOW), PullRequestSummary(1, NOW)]], max_records=1)
    with pytest.raises(SyncBudgetExceededError):
        await service.synchronize(RID)
    prs.bulk_upsert.assert_not_awaited()
    states.complete.assert_not_awaited()


@pytest.mark.asyncio
async def test_duplicate_across_pages():
    service, _, _, prs, states, _ = setup_service([[PullRequestSummary(1, NOW)], [PullRequestSummary(1, NOW)]])
    with pytest.raises(PullRequestSnapshotChangedError):
        await service.synchronize(RID)
    assert prs.bulk_upsert.await_count == 1
    states.complete.assert_not_awaited()


@pytest.mark.asyncio
async def test_ambiguous_completion_does_not_mark_failed():
    service, _, _, _, states, _ = setup_service([])
    states.complete.side_effect = RuntimeError('connection lost')
    with pytest.raises(RuntimeError, match='connection lost'):
        await service.synchronize(RID)
    states.fail.assert_not_awaited()


@pytest.mark.asyncio
async def test_cancellation_marks_run_failed():
    import asyncio

    service, _, github, prs, states, _ = setup_service([[PullRequestSummary(1, NOW)]])
    github.get_pull_request.side_effect = asyncio.CancelledError()
    with pytest.raises(asyncio.CancelledError):
        await service.synchronize(RID)
    prs.bulk_upsert.assert_not_awaited()
    states.fail.assert_awaited_once()
    states.complete.assert_not_awaited()


@pytest.mark.asyncio
async def test_failure_state_write_does_not_mask_original_error():
    service, _, github, _, states, _ = setup_service([[PullRequestSummary(1, NOW)]])
    github.get_pull_request.side_effect = ValueError('bad payload')
    states.fail.side_effect = RuntimeError('database unavailable')
    with pytest.raises(ValueError, match='bad payload'):
        await service.synchronize(RID)
    states.complete.assert_not_awaited()
