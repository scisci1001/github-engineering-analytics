from github_analytics.application.github_repository_client import GitHubRepositoryClient
from github_analytics.application.pagination import Page
from github_analytics.application.repository_repository import RepositoryRepository
from github_analytics.domain.errors import RepositoryNotFoundError
from github_analytics.domain.repository import GitHubRepository


class RepositoryService:
    def __init__(
        self,
        github_client: GitHubRepositoryClient,
        repository_repository: RepositoryRepository,
    ) -> None:
        self._github_client = github_client
        self._repository_repository = repository_repository

    async def register(self, full_name: str) -> GitHubRepository:
        repository = await self._github_client.get_repository(full_name)
        return await self._repository_repository.upsert(repository)

    async def get_by_id(self, repository_id: str) -> GitHubRepository:
        repository = await self._repository_repository.find_by_id(repository_id)
        if repository is None:
            raise RepositoryNotFoundError(repository_id)
        return repository

    async def get_by_full_name(self, full_name: str) -> GitHubRepository:
        repository = await self._repository_repository.find_by_full_name(full_name)
        if repository is None:
            raise RepositoryNotFoundError(full_name)
        return repository

    async def list_repositories(self, *, offset: int, limit: int) -> Page[GitHubRepository]:
        return await self._repository_repository.list_page(offset=offset, limit=limit)
