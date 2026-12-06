from datetime import UTC, datetime, timedelta, timezone

from pymongo.asynchronous.database import AsyncDatabase

from github_analytics.domain.repository import GitHubRepository
from github_analytics.infrastructure.mongodb.repository_repository import MongoRepositoryRepository
from github_analytics.infrastructure.mongodb.schema import initialize_database


async def test_upsert_inserts_repository(
    mongo_database: AsyncDatabase[dict[str, object]],
) -> None:
    await initialize_database(mongo_database)
    repository_store = MongoRepositoryRepository(mongo_database["repositories"])

    saved = await repository_store.upsert(
        GitHubRepository(
            id=None,
            github_id=1,
            owner="octocat",
            name="hello-world",
            full_name="octocat/hello-world",
            default_branch="main",
            html_url="https://github.com/octocat/hello-world",
        )
    )

    assert saved.id is not None
    assert saved.github_id == 1
    assert saved.created_at is not None
    assert saved.updated_at is not None
    assert await repository_store.find_by_id(saved.id) == saved
    assert await repository_store.find_by_id("507f1f77bcf86cd799439012") is None
    assert await repository_store.find_by_full_name("missing/repo") is None


async def test_upsert_updates_existing_repository_without_duplicate(
    mongo_database: AsyncDatabase[dict[str, object]],
) -> None:
    await initialize_database(mongo_database)
    repository_store = MongoRepositoryRepository(mongo_database["repositories"])

    first = await repository_store.upsert(
        GitHubRepository(
            id=None,
            github_id=2,
            owner="octocat",
            name="hello-world",
            full_name="octocat/hello-world",
            default_branch="master",
            html_url="https://github.com/octocat/hello-world",
        )
    )

    second = await repository_store.upsert(
        GitHubRepository(
            id=None,
            github_id=2,
            owner="octocat",
            name="hello-world",
            full_name="octocat/hello-world",
            default_branch="main",
            html_url="https://github.com/octocat/hello-world",
        )
    )

    assert second.id == first.id
    assert second.default_branch == "main"
    assert await mongo_database["repositories"].count_documents({"github_id": 2}) == 1


async def test_find_by_full_name_returns_repository(
    mongo_database: AsyncDatabase[dict[str, object]],
) -> None:
    await initialize_database(mongo_database)
    repository_store = MongoRepositoryRepository(mongo_database["repositories"])

    saved = await repository_store.upsert(
        GitHubRepository(
            id=None,
            github_id=3,
            owner="fastapi",
            name="fastapi",
            full_name="fastapi/fastapi",
            default_branch="master",
            html_url="https://github.com/fastapi/fastapi",
        )
    )

    found = await repository_store.find_by_full_name("fastapi/fastapi")

    assert found == saved


async def test_find_by_id_returns_none_for_invalid_object_id(
    mongo_database: AsyncDatabase[dict[str, object]],
) -> None:
    await initialize_database(mongo_database)
    repository_store = MongoRepositoryRepository(mongo_database["repositories"])

    assert await repository_store.find_by_id("invalid") is None


async def test_list_page_is_sorted_and_bounded(
    mongo_database: AsyncDatabase[dict[str, object]],
) -> None:
    await initialize_database(mongo_database)
    store = MongoRepositoryRepository(mongo_database["repositories"])
    empty = await store.list_page(offset=0, limit=2)
    assert empty.items == []
    assert empty.total == 0

    for github_id, name in enumerate(["zeta", "alpha", "beta"], start=1):
        await store.upsert(GitHubRepository(
            id=None, github_id=github_id, owner="example", name=name,
            full_name=f"example/{name}", default_branch="main",
            html_url=f"https://github.com/example/{name}",
        ))

    first = await store.list_page(offset=0, limit=2)
    second = await store.list_page(offset=2, limit=2)
    beyond = await store.list_page(offset=3, limit=2)
    assert [item.name for item in first.items] == ["alpha", "beta"]
    assert [item.name for item in second.items] == ["zeta"]
    assert beyond.items == []
    assert first.total == second.total == beyond.total == 3
    assert (second.offset, second.limit) == (2, 2)
    assert await store.list_page(offset=0, limit=2) == first


async def test_repository_timestamps_round_trip_as_utc(
    mongo_database: AsyncDatabase[dict[str, object]],
) -> None:
    await initialize_database(mongo_database)
    store = MongoRepositoryRepository(mongo_database["repositories"])
    source_time = datetime(2026, 12, 6, 13, 30, 0, 123456, tzinfo=timezone(timedelta(hours=1)))
    expected = datetime(2026, 12, 6, 12, 30, 0, 123000, tzinfo=UTC)
    saved = await store.upsert(GitHubRepository(
        id=None, github_id=987, owner="example", name="utc-test",
        full_name="example/utc-test", default_branch="main",
        html_url="https://github.com/example/utc-test",
        github_created_at=source_time, github_updated_at=source_time,
    ))
    assert saved.github_created_at == expected
    assert saved.github_updated_at == expected
    assert saved.created_at is not None
    assert saved.updated_at is not None
    assert saved.created_at.utcoffset() == timedelta(0)
    assert saved.updated_at.utcoffset() == timedelta(0)
    assert saved.id is not None
    assert await store.find_by_id(saved.id) == saved
    assert (await store.list_page(offset=0, limit=20)).items == [saved]
    raw = await mongo_database["repositories"].find_one({"github_id": 987})
    assert raw is not None
    for field in ("github_created_at", "github_updated_at", "created_at", "updated_at"):
        value = raw[field]
        assert isinstance(value, datetime)
        assert value.utcoffset() == timedelta(0)
