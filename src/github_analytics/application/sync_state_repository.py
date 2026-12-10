from datetime import datetime
from typing import Protocol

from github_analytics.domain.sync_state import SyncResource, SyncState


class SyncStateRepository(Protocol):
    async def get(self, repository_id: str, resource: SyncResource) -> SyncState | None: ...

    async def try_start(self, repository_id: str, resource: SyncResource) -> SyncState | None: ...

    async def complete(self, state: SyncState, *, checkpoint: datetime | None, processed_count: int) -> SyncState: ...

    async def fail(self, state: SyncState, *, error: str, processed_count: int) -> SyncState: ...

    async def recover_interrupted(
        self, repository_id: str, resource: SyncResource, *, expected_run_id: str
    ) -> SyncState: ...
