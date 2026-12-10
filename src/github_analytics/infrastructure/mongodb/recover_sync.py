"""Offline operator command: recover a confirmed abandoned synchronization."""

import argparse
import asyncio
import sys
from collections.abc import Sequence

from bson import ObjectId

from github_analytics.config.settings import get_settings
from github_analytics.domain.sync_state import SyncOwnershipError, SyncResource
from github_analytics.infrastructure.mongodb.client import MongoDatabase
from github_analytics.infrastructure.mongodb.sync_state_repository import MongoSyncStateRepository


def _repository_id(value: str) -> str:
    if not ObjectId.is_valid(value):
        raise argparse.ArgumentTypeError("Expected a MongoDB ObjectId")
    return value


def _run_id(value: str) -> str:
    if not value.strip():
        raise argparse.ArgumentTypeError("Expected a non-empty run ID")
    return value


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Recover an abandoned sync while all sync workers are stopped.")
    parser.add_argument("--repository-id", required=True, type=_repository_id)
    parser.add_argument("--resource", required=True, choices=[resource.value for resource in SyncResource])
    parser.add_argument("--run-id", required=True, type=_run_id)
    parser.add_argument(
        "--confirm-stopped",
        required=True,
        action="store_true",
        help="Confirm that all application instances and sync workers are stopped and cannot restart during recovery.",
    )
    return parser


async def recover(repository_id: str, resource: SyncResource, run_id: str) -> int:
    settings = get_settings()
    mongo = MongoDatabase(
        uri=settings.mongodb_uri,
        database_name=settings.mongodb_database,
        server_selection_timeout_ms=settings.mongodb_server_selection_timeout_ms,
    )
    try:
        await mongo.ping()
        store = MongoSyncStateRepository(mongo.database["sync_states"])
        state = await store.recover_interrupted(repository_id, resource, expected_run_id=run_id)
    except SyncOwnershipError as exc:
        print(str(exc), file=sys.stderr)
        return 1
    finally:
        await mongo.close()

    print(f"Recovered {state.repository_id}/{state.resource.value}: {state.status.value}")
    return 0


def main(argv: Sequence[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    return asyncio.run(recover(args.repository_id, SyncResource(args.resource), args.run_id))


if __name__ == "__main__":
    raise SystemExit(main())
