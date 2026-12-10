import asyncio
from datetime import UTC, datetime

import pytest
from bson import ObjectId
from pymongo.asynchronous.database import AsyncDatabase

from github_analytics.domain.sync_state import SyncOwnershipError, SyncResource, SyncStatus
from github_analytics.infrastructure.mongodb.schema import initialize_database
from github_analytics.infrastructure.mongodb.sync_state_repository import MongoSyncStateRepository

PR = SyncResource.PULL_REQUESTS
ISSUES = SyncResource.ISSUES
CHECKPOINT = datetime(2026, 1, 1, tzinfo=UTC)


@pytest.fixture
async def store(mongo_database: AsyncDatabase[dict[str, object]]) -> MongoSyncStateRepository:
    await initialize_database(mongo_database)
    return MongoSyncStateRepository(mongo_database["sync_states"])


async def test_acquire_and_complete(store: MongoSyncStateRepository) -> None:
    repository_id = str(ObjectId())
    assert await store.get(repository_id, PR) is None
    run = await store.try_start(repository_id, PR)
    assert run is not None and run.status == SyncStatus.RUNNING
    assert run.checkpoint is None
    completed = await store.complete(run, checkpoint=CHECKPOINT, processed_count=5)
    assert completed.status == SyncStatus.COMPLETED
    assert completed.checkpoint == CHECKPOINT
    assert completed.processed_count == 5
    assert completed.last_completed_at is not None
    assert await store.get(repository_id, PR) == completed


async def test_failure_preserves_successful_checkpoint(store: MongoSyncStateRepository) -> None:
    repository_id = str(ObjectId())
    first = await store.try_start(repository_id, PR)
    assert first is not None
    completed = await store.complete(first, checkpoint=CHECKPOINT, processed_count=5)
    second = await store.try_start(repository_id, PR)
    assert second is not None and second.checkpoint == CHECKPOINT
    failed = await store.fail(second, error="Import failed", processed_count=2)
    assert failed.status == SyncStatus.FAILED
    assert failed.checkpoint == CHECKPOINT
    assert failed.last_completed_at == completed.last_completed_at
    assert failed.last_error == "Import failed"
    assert failed.processed_count == 2
    third = await store.try_start(repository_id, PR)
    assert third is not None and third.checkpoint == CHECKPOINT
    assert third.last_error is None


async def test_concurrent_acquisition(store: MongoSyncStateRepository) -> None:
    repository_id = str(ObjectId())
    results = await asyncio.gather(*(store.try_start(repository_id, PR) for _ in range(8)))
    assert sum(result is not None for result in results) == 1
    assert await store.try_start(repository_id, PR) is None


async def test_repository_exclusion_and_independent_checkpoints(store: MongoSyncStateRepository) -> None:
    repository_id = str(ObjectId())
    first = await store.try_start(repository_id, PR)
    assert first is not None
    assert await store.try_start(repository_id, ISSUES) is None
    third = await store.try_start(str(ObjectId()), PR)
    assert third is not None
    await store.complete(first, checkpoint=CHECKPOINT, processed_count=5)
    second = await store.try_start(repository_id, ISSUES)
    assert second is not None and second.checkpoint is None
    assert await store.try_start(repository_id, PR) is None
    await store.fail(second, error="failed", processed_count=0)
    resumed = await store.try_start(repository_id, PR)
    assert resumed is not None and resumed.checkpoint == CHECKPOINT


async def test_concurrent_cross_resource_acquisition(store: MongoSyncStateRepository) -> None:
    repository_id = str(ObjectId())
    results = await asyncio.gather(*(store.try_start(repository_id, resource) for resource in [PR, ISSUES] * 4))
    assert sum(result is not None for result in results) == 1


async def test_recovery_releases_repository_exclusion(store: MongoSyncStateRepository) -> None:
    repository_id = str(ObjectId())
    run = await store.try_start(repository_id, PR)
    assert run is not None and run.run_id is not None
    assert await store.try_start(repository_id, ISSUES) is None
    await store.recover_interrupted(repository_id, PR, expected_run_id=run.run_id)
    assert await store.try_start(repository_id, ISSUES) is not None


async def test_old_run_cannot_finish_new_run(store: MongoSyncStateRepository) -> None:
    repository_id = str(ObjectId())
    first = await store.try_start(repository_id, PR)
    assert first is not None
    await store.fail(first, error="failed", processed_count=0)
    second = await store.try_start(repository_id, PR)
    assert second is not None
    with pytest.raises(SyncOwnershipError):
        await store.complete(first, checkpoint=CHECKPOINT, processed_count=5)
    assert await store.get(repository_id, PR) == second


async def test_checkpoint_cannot_regress(store: MongoSyncStateRepository) -> None:
    repository_id = str(ObjectId())
    first = await store.try_start(repository_id, PR)
    assert first is not None
    await store.complete(first, checkpoint=CHECKPOINT, processed_count=5)
    second = await store.try_start(repository_id, PR)
    assert second is not None
    with pytest.raises(ValueError):
        await store.complete(second, checkpoint=datetime(2025, 1, 1, tzinfo=UTC), processed_count=1)
    assert await store.get(repository_id, PR) == second
    completed = await store.complete(second, checkpoint=None, processed_count=0)
    assert completed.checkpoint == CHECKPOINT
