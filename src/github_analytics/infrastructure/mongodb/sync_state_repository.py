from datetime import UTC, datetime
from typing import Any, cast
from uuid import uuid4

from bson import ObjectId
from pymongo import ReturnDocument
from pymongo.asynchronous.collection import AsyncCollection
from pymongo.errors import DuplicateKeyError

from github_analytics.domain.sync_state import SyncOwnershipError, SyncResource, SyncState, SyncStatus
from github_analytics.domain.timestamps import normalize_utc


def _timestamp(value: object) -> datetime | None:
    if value is None:
        return None
    if not isinstance(value, datetime):
        raise ValueError("Invalid sync state timestamp")
    return normalize_utc(value)


def _from_document(document: dict[str, object]) -> SyncState:
    started = _timestamp(document["last_started_at"])
    if started is None:
        raise ValueError("Missing sync start timestamp")
    return SyncState(
        repository_id=str(document["repository_id"]),
        resource=SyncResource(cast(str, document["resource"])),
        status=SyncStatus(cast(str, document["status"])),
        run_id=cast(str | None, document.get("run_id")),
        last_started_at=started,
        last_completed_at=_timestamp(document.get("last_completed_at")),
        checkpoint=_timestamp(document.get("checkpoint")),
        processed_count=cast(int, document["processed_count"]),
        last_error=cast(str | None, document.get("last_error")),
    )


class MongoSyncStateRepository:
    def __init__(self, collection: AsyncCollection[dict[str, object]]) -> None:
        self._collection = collection

    @staticmethod
    def _key(repository_id: str, resource: SyncResource) -> dict[str, Any]:
        return {"repository_id": ObjectId(repository_id), "resource": resource.value}

    async def get(self, repository_id: str, resource: SyncResource) -> SyncState | None:
        document = await self._collection.find_one(self._key(repository_id, resource))
        return _from_document(document) if document is not None else None

    async def try_start(self, repository_id: str, resource: SyncResource) -> SyncState | None:
        key = self._key(repository_id, resource)
        try:
            document = await self._collection.find_one_and_update(
                {**key, "status": {"$ne": SyncStatus.RUNNING.value}},
                {
                    "$set": {
                        "status": SyncStatus.RUNNING.value,
                        "run_id": uuid4().hex,
                        "last_started_at": datetime.now(UTC),
                        "processed_count": 0,
                        "last_error": None,
                    },
                    "$setOnInsert": {"checkpoint": None, "last_completed_at": None},
                },
                upsert=True,
                return_document=ReturnDocument.AFTER,
            )
        except DuplicateKeyError as exc:
            # Both unique indexes enforce acquisition contention atomically.
            # Do not mask unrelated duplicate-key errors.
            details = exc.details or {}
            pattern = details.get("keyPattern")
            if pattern in ({"repository_id": 1}, {"repository_id": 1, "resource": 1}):
                return None
            message = str(details.get("errmsg", ""))
            if any(
                f"index: {name} dup key:" in message
                for name in ("ux_sync_states_repository_resource", "ux_sync_states_running_repository")
            ):
                return None
            raise
        if document is None:
            raise RuntimeError("Sync state acquisition returned no document")
        return _from_document(document)

    async def complete(self, state: SyncState, *, checkpoint: datetime | None, processed_count: int) -> SyncState:
        checkpoint = normalize_utc(checkpoint) if checkpoint is not None else state.checkpoint
        if state.checkpoint is not None and checkpoint is not None and checkpoint < state.checkpoint:
            raise ValueError("Checkpoint must not move backwards")
        return await self._finish(state, processed_count, {
            "status": SyncStatus.COMPLETED.value,
            "checkpoint": checkpoint,
            "last_completed_at": datetime.now(UTC),
            "last_error": None,
        })

    async def fail(self, state: SyncState, *, error: str, processed_count: int) -> SyncState:
        return await self._finish(state, processed_count, {
            "status": SyncStatus.FAILED.value,
            "last_error": error,
        })

    async def recover_interrupted(
        self, repository_id: str, resource: SyncResource, *, expected_run_id: str
    ) -> SyncState:
        """Mark an abandoned run failed. Caller must ensure all sync workers are stopped."""
        if not expected_run_id:
            raise ValueError("An expected run ID is required")
        document = await self._collection.find_one_and_update(
            {
                **self._key(repository_id, resource),
                "status": SyncStatus.RUNNING.value,
                "run_id": expected_run_id,
            },
            {
                "$set": {
                    "status": SyncStatus.FAILED.value,
                    "run_id": None,
                    "last_error": "Interrupted synchronization recovered by operator",
                },
            },
            return_document=ReturnDocument.AFTER,
        )
        if document is None:
            raise SyncOwnershipError("No running synchronization matches the expected run ID")
        return _from_document(document)

    async def _finish(self, state: SyncState, processed_count: int, changes: dict[str, object]) -> SyncState:
        if processed_count < 0:
            raise ValueError("Processed count must not be negative")
        if state.status != SyncStatus.RUNNING or state.run_id is None:
            raise SyncOwnershipError("An active run is required")
        document = await self._collection.find_one_and_update(
            {**self._key(state.repository_id, state.resource), "status": SyncStatus.RUNNING.value,
             "run_id": state.run_id},
            {"$set": {**changes, "processed_count": processed_count, "run_id": None}},
            return_document=ReturnDocument.AFTER,
        )
        if document is None:
            raise SyncOwnershipError("Synchronization run no longer owns this state")
        return _from_document(document)
