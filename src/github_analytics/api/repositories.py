from fastapi import APIRouter, Depends, status

from github_analytics.api.dependencies import get_repository_service
from github_analytics.api.schemas import RepositoryCreateRequest, RepositoryResponse
from github_analytics.api.security import require_api_key
from github_analytics.application.repository_service import RepositoryService

router = APIRouter(prefix="/repositories", tags=["repositories"])


@router.post(
    "",
    response_model=RepositoryResponse,
    status_code=status.HTTP_201_CREATED,
    dependencies=[Depends(require_api_key)],
)
async def register_repository(
    request: RepositoryCreateRequest,
    service: RepositoryService = Depends(get_repository_service),
) -> RepositoryResponse:
    repository = await service.register(request.full_name)
    return RepositoryResponse.from_domain(repository)


@router.get("/by-name/{owner}/{repo}", response_model=RepositoryResponse, responses={404: {"description": "Repository not found"}})
async def get_repository_by_name(
    owner: str,
    repo: str,
    service: RepositoryService = Depends(get_repository_service),
) -> RepositoryResponse:
    repository = await service.get_by_full_name(f"{owner}/{repo}")
    return RepositoryResponse.from_domain(repository)


@router.get("/{repository_id}", response_model=RepositoryResponse, responses={404: {"description": "Repository not found"}})
async def get_repository_by_id(
    repository_id: str,
    service: RepositoryService = Depends(get_repository_service),
) -> RepositoryResponse:
    repository = await service.get_by_id(repository_id)
    return RepositoryResponse.from_domain(repository)
