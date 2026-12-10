from collections.abc import Sequence

from bson import ObjectId
from pymongo import UpdateOne
from pymongo.asynchronous.collection import AsyncCollection
from pymongo.write_concern import WriteConcern

from github_analytics.application.pull_request_repository import BulkUpsertResult
from github_analytics.domain.pull_request import PullRequest
from github_analytics.infrastructure.mongodb.pull_request_mapper import (
    pull_request_from_document,
    pull_request_to_document,
)


class MongoPullRequestRepository:
    MAX_BATCH_SIZE = 100

    def __init__(self, collection: AsyncCollection[dict[str, object]]) -> None:
        self._collection = collection.with_options(write_concern=WriteConcern(w="majority", j=True))

    async def bulk_upsert(self, pull_requests: Sequence[PullRequest]) -> BulkUpsertResult:
        """Persist one bounded batch of complete PR snapshots, or propagate failure."""
        if len(pull_requests) > self.MAX_BATCH_SIZE:
            raise ValueError("Pull request batch exceeds maximum size")
        if not pull_requests:
            return BulkUpsertResult(0, 0, 0)

        documents = [pull_request_to_document(pr) for pr in pull_requests]
        keys = {(doc["repository_id"], doc["number"]) for doc in documents}
        if len(keys) != len(documents):
            raise ValueError("Duplicate pull request identity in batch")

        operations = [
            UpdateOne(
                {"repository_id": doc["repository_id"], "number": doc["number"]},
                {"$set": doc},
                upsert=True,
            )
            for doc in documents
        ]
        # A failed bulk may have partially succeeded; never return a success summary in that case.
        result = await self._collection.bulk_write(operations, ordered=False)
        if not result.acknowledged:
            raise RuntimeError("Pull request batch was not acknowledged")
        summary = BulkUpsertResult(result.matched_count, result.modified_count, result.upserted_count)
        if summary.processed_count != len(documents):
            raise RuntimeError("Pull request batch acknowledgement count mismatch")
        return summary

    async def find_by_number(self, repository_id: str, number: int) -> PullRequest | None:
        if not ObjectId.is_valid(repository_id):
            return None
        document = await self._collection.find_one({"repository_id": ObjectId(repository_id), "number": number})
        return pull_request_from_document(document) if document is not None else None
