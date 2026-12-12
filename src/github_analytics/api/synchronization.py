from typing import Annotated

from fastapi import APIRouter, Depends

from github_analytics.api.dependencies import get_pull_request_sync_service
from github_analytics.api.schemas import SyncStateResponse
from github_analytics.api.security import require_api_key
from github_analytics.application.pull_request_sync_service import PullRequestSyncService


router = APIRouter(prefix="/repositories", tags=["synchronization"])


@router.post(
    "/{repository_id}/sync/pull-requests",
    response_model=SyncStateResponse,
    dependencies=[Depends(require_api_key)],
    responses={
        401: {"description": "Invalid or missing API key"},
        404: {"description": "Repository not found"},
        409: {"description": "Synchronization conflict or record budget exceeded"},
        502: {"description": "GitHub API request failed"},
        503: {"description": "GitHub rate limit or unavailable authentication configuration"},
    },
)
async def synchronize_pull_requests(
    repository_id: str,
    service: Annotated[PullRequestSyncService, Depends(get_pull_request_sync_service)],
) -> SyncStateResponse:
    state = await service.synchronize(repository_id)
    return SyncStateResponse.from_domain(state)
