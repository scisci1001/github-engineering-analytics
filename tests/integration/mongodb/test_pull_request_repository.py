from dataclasses import replace
from datetime import UTC, datetime

import pytest
from bson import ObjectId
from pymongo.asynchronous.database import AsyncDatabase
from pymongo.errors import BulkWriteError

from github_analytics.application.pull_request_repository import BulkUpsertResult
from github_analytics.domain.pull_request import (
    CommitAuthor,
    GitHubUser,
    PullRequest,
    PullRequestCommit,
    PullRequestReview,
    PullRequestState,
)
from github_analytics.infrastructure.mongodb.pull_request_repository import MongoPullRequestRepository
from github_analytics.infrastructure.mongodb.schema import initialize_database


def make_pr(repository_id: str, number: int = 1) -> PullRequest:
    now = datetime(2026, 12, 10, tzinfo=UTC)
    return PullRequest(
        id=None, repository_id=repository_id, github_id=number + 100, number=number,
        title="Example PR", author=GitHubUser(1, "author"), state=PullRequestState.OPEN,
        draft=False, created_at=now, updated_at=now, additions=0,
        commits=(PullRequestCommit("abc", CommitAuthor(None, None, "Author"), now),),
        reviews=(PullRequestReview(42, GitHubUser(2, "reviewer"), "APPROVED", now),),
    )


@pytest.fixture
async def pr_store(mongo_database: AsyncDatabase[dict[str, object]]) -> MongoPullRequestRepository:
    await initialize_database(mongo_database)
    return MongoPullRequestRepository(mongo_database["pull_requests"])


async def test_bulk_round_trip(pr_store: MongoPullRequestRepository) -> None:
    pr = make_pr(str(ObjectId()))
    assert await pr_store.bulk_upsert([pr]) == BulkUpsertResult(0, 0, 1)
    saved = await pr_store.find_by_number(pr.repository_id, pr.number)
    assert saved is not None and saved.id is not None
    assert saved == replace(pr, id=saved.id)


async def test_replay_preserves_id_and_counts_unchanged_matches(pr_store: MongoPullRequestRepository) -> None:
    pr = make_pr(str(ObjectId()))
    await pr_store.bulk_upsert([pr])
    before = await pr_store.find_by_number(pr.repository_id, pr.number)
    assert await pr_store.bulk_upsert([pr]) == BulkUpsertResult(1, 0, 0)
    assert await pr_store.find_by_number(pr.repository_id, pr.number) == before


async def test_update_replaces_embedded_snapshots(pr_store: MongoPullRequestRepository) -> None:
    pr = make_pr(str(ObjectId()))
    await pr_store.bulk_upsert([pr])
    before = await pr_store.find_by_number(pr.repository_id, pr.number)
    assert before is not None
    changed = replace(pr, title="Updated", commits=(), reviews=())
    assert await pr_store.bulk_upsert([changed]) == BulkUpsertResult(1, 1, 0)
    assert await pr_store.find_by_number(pr.repository_id, pr.number) == replace(changed, id=before.id)


async def test_repository_identity_is_scoped(pr_store: MongoPullRequestRepository) -> None:
    first, second = make_pr(str(ObjectId())), make_pr(str(ObjectId()))
    assert await pr_store.bulk_upsert([first, second]) == BulkUpsertResult(0, 0, 2)
    assert await pr_store.find_by_number(first.repository_id, 1) is not None
    assert await pr_store.find_by_number(second.repository_id, 1) is not None


async def test_empty_batch(pr_store: MongoPullRequestRepository) -> None:
    assert await pr_store.bulk_upsert([]) == BulkUpsertResult(0, 0, 0)


async def test_duplicate_batch_rejected_before_write(pr_store: MongoPullRequestRepository) -> None:
    pr = make_pr(str(ObjectId()))
    with pytest.raises(ValueError, match="Duplicate"):
        await pr_store.bulk_upsert([pr, pr])
    assert await pr_store.find_by_number(pr.repository_id, pr.number) is None


async def test_oversized_batch_rejected(pr_store: MongoPullRequestRepository) -> None:
    pr = make_pr(str(ObjectId()))
    with pytest.raises(ValueError, match="maximum"):
        await pr_store.bulk_upsert([pr] * 101)
    assert await pr_store.find_by_number(pr.repository_id, pr.number) is None


async def test_partial_failure_is_not_acknowledged_and_can_be_replayed(
    pr_store: MongoPullRequestRepository, mongo_database: AsyncDatabase[dict[str, object]],
) -> None:
    repository_id = str(ObjectId())
    first, second = make_pr(repository_id, 1), make_pr(repository_id, 2)
    # Inject a server-side validation failure for the second snapshot only.
    await mongo_database.command({
        "collMod": "pull_requests", "validator": {"number": {"$ne": 2}},
        "validationLevel": "strict", "validationAction": "error",
    })
    with pytest.raises(BulkWriteError):
        await pr_store.bulk_upsert([first, second])
    assert await pr_store.find_by_number(repository_id, 1) is not None
    assert await pr_store.find_by_number(repository_id, 2) is None
    await initialize_database(mongo_database)
    result = await pr_store.bulk_upsert([first, second])
    assert result.processed_count == 2
    assert result.upserted_count == 1
    assert await mongo_database["pull_requests"].count_documents({}) == 2
