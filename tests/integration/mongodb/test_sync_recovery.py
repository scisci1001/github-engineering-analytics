import asyncio
from datetime import UTC, datetime

import pytest
from bson import ObjectId
from pymongo.asynchronous.database import AsyncDatabase

from github_analytics.domain.sync_state import SyncOwnershipError, SyncResource, SyncState, SyncStatus
from github_analytics.infrastructure.mongodb.schema import initialize_database
from github_analytics.infrastructure.mongodb.sync_state_repository import MongoSyncStateRepository

PR = SyncResource.PULL_REQUESTS
CHECKPOINT = datetime(2026, 1, 1, tzinfo=UTC)


@pytest.fixture
async def store(mongo_database: AsyncDatabase[dict[str, object]]) -> MongoSyncStateRepository:
    await initialize_database(mongo_database)
    return MongoSyncStateRepository(mongo_database["sync_states"])


async def test_recovery_preserves_checkpoint_and_last_success(store: MongoSyncStateRepository) -> None:
    repository_id = str(ObjectId())
    first = await store.try_start(repository_id, PR)
    assert first is not None
    completed = await store.complete(first, checkpoint=CHECKPOINT, processed_count=5)
    run = await store.try_start(repository_id, PR)
    assert run is not None and run.run_id is not None

    recovered = await store.recover_interrupted(repository_id, PR, expected_run_id=run.run_id)

    assert recovered.status == SyncStatus.FAILED
    assert recovered.run_id is None
    assert recovered.checkpoint == completed.checkpoint
    assert recovered.last_completed_at == completed.last_completed_at
    assert recovered.last_started_at == run.last_started_at
    assert recovered.processed_count == run.processed_count
    assert recovered.last_error == "Interrupted synchronization recovered by operator"
    assert await store.get(repository_id, PR) == recovered

    restarted = await store.try_start(repository_id, PR)
    assert restarted is not None and restarted.run_id != run.run_id
    assert restarted.checkpoint == CHECKPOINT
    assert restarted.last_error is None


async def test_recovery_rejects_wrong_run_id(store: MongoSyncStateRepository) -> None:
    repository_id = str(ObjectId())
    run = await store.try_start(repository_id, PR)
    assert run is not None
    with pytest.raises(SyncOwnershipError):
        await store.recover_interrupted(repository_id, PR, expected_run_id="stale-run")
    assert await store.get(repository_id, PR) == run


async def test_recovery_never_creates_a_missing_state(store: MongoSyncStateRepository) -> None:
    repository_id = str(ObjectId())
    with pytest.raises(SyncOwnershipError):
        await store.recover_interrupted(repository_id, PR, expected_run_id="missing-run")
    assert await store.get(repository_id, PR) is None


async def test_recovery_rejects_completed_state(store: MongoSyncStateRepository) -> None:
    repository_id = str(ObjectId())
    run = await store.try_start(repository_id, PR)
    assert run is not None and run.run_id is not None
    completed = await store.complete(run, checkpoint=CHECKPOINT, processed_count=5)
    with pytest.raises(SyncOwnershipError):
        await store.recover_interrupted(repository_id, PR, expected_run_id=run.run_id)
    assert await store.get(repository_id, PR) == completed


async def test_recovered_run_cannot_finish_or_recover_new_run(store: MongoSyncStateRepository) -> None:
    repository_id = str(ObjectId())
    old = await store.try_start(repository_id, PR)
    assert old is not None and old.run_id is not None
    await store.recover_interrupted(repository_id, PR, expected_run_id=old.run_id)
    new = await store.try_start(repository_id, PR)
    assert new is not None and new.run_id != old.run_id
    with pytest.raises(SyncOwnershipError):
        await store.complete(old, checkpoint=CHECKPOINT, processed_count=2)
    with pytest.raises(SyncOwnershipError):
        await store.fail(old, error="Stale failure", processed_count=1)
    with pytest.raises(SyncOwnershipError):
        await store.recover_interrupted(repository_id, PR, expected_run_id=old.run_id)
    assert await store.get(repository_id, PR) == new


async def test_concurrent_recovery_has_one_winner(store: MongoSyncStateRepository) -> None:
    repository_id = str(ObjectId())
    run = await store.try_start(repository_id, PR)
    assert run is not None and run.run_id is not None
    run_id = run.run_id

    async def attempt() -> SyncState | None:
        try:
            return await store.recover_interrupted(repository_id, PR, expected_run_id=run_id)
        except SyncOwnershipError:
            return None

    results = await asyncio.gather(*(attempt() for _ in range(8)))
    assert sum(result is not None for result in results) == 1
    state = await store.get(repository_id, PR)
    assert state is not None and state.status == SyncStatus.FAILED
    assert state.run_id is None
