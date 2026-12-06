import asyncio
from collections.abc import AsyncIterator, Iterator
from uuid import uuid4

import pytest
from pymongo.asynchronous.database import AsyncDatabase
from pymongo.errors import PyMongoError
from testcontainers.community.mongodb import MongoDbContainer

from github_analytics.infrastructure.mongodb.client import MongoDatabase


@pytest.fixture(scope="module")
def mongo_container() -> Iterator[MongoDbContainer]:
    # MongoDB 5.0+ requires AVX. The current development machine does not support it,
    # so integration tests intentionally use MongoDB 4.4 as the local compatibility target.
    with MongoDbContainer("mongo:4.4") as container:
        yield container


async def wait_until_mongodb_is_ready(
    mongo: MongoDatabase,
    attempts: int = 40,
    delay_seconds: float = 0.25,
) -> None:
    last_error: PyMongoError | None = None

    for _ in range(attempts):
        try:
            await mongo.ping()
            return
        except PyMongoError as exc:
            last_error = exc
            await asyncio.sleep(delay_seconds)

    raise RuntimeError("MongoDB test container did not become ready") from last_error


@pytest.fixture
async def mongo_database(
    mongo_container: MongoDbContainer,
) -> AsyncIterator[AsyncDatabase[dict[str, object]]]:
    database_name = f"github_analytics_test_{uuid4().hex}"
    mongo = MongoDatabase(
        uri=mongo_container.get_connection_url(),
        database_name=database_name,
        server_selection_timeout_ms=1000,
    )

    try:
        await wait_until_mongodb_is_ready(mongo)
        try:
            yield mongo.database
        finally:
            await mongo.database.client.drop_database(database_name)
    finally:
        await mongo.close()
