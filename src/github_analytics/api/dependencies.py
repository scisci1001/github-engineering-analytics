from typing import cast

from fastapi import Depends, Request


from github_analytics.application.github_pull_request_client import GitHubPullRequestClient
from github_analytics.application.github_repository_client import GitHubRepositoryClient
from github_analytics.application.pull_request_sync_service import PullRequestSyncService
from github_analytics.application.repository_repository import RepositoryRepository
from github_analytics.application.repository_service import RepositoryService
from github_analytics.config.settings import Settings, get_settings
from github_analytics.infrastructure.github.client import HttpGitHubRepositoryClient
from github_analytics.infrastructure.mongodb.client import MongoDatabase, MongoHealthCheck
from github_analytics.infrastructure.mongodb.pull_request_repository import MongoPullRequestRepository
from github_analytics.infrastructure.mongodb.repository_repository import MongoRepositoryRepository
from github_analytics.infrastructure.mongodb.sync_state_repository import MongoSyncStateRepository


def get_mongo_database(request: Request) -> MongoHealthCheck:
    return cast(MongoDatabase, request.app.state.mongo)


def get_github_client(request: Request) -> GitHubRepositoryClient:
    return cast(HttpGitHubRepositoryClient, request.app.state.github_client)


def get_repository_repository(request: Request) -> RepositoryRepository:
    mongo = cast(MongoDatabase, request.app.state.mongo)
    return MongoRepositoryRepository(mongo.database["repositories"])


def get_repository_service(
    github_client: GitHubRepositoryClient = Depends(get_github_client),
    repository_repository: RepositoryRepository = Depends(get_repository_repository),
) -> RepositoryService:
    return RepositoryService(
        github_client=github_client,
        repository_repository=repository_repository,
    )



def get_pull_request_sync_service(
    request: Request,
    repository_repository: RepositoryRepository = Depends(get_repository_repository),
    settings: Settings = Depends(get_settings),
) -> PullRequestSyncService:
    mongo = cast(MongoDatabase, request.app.state.mongo)
    github = cast(GitHubPullRequestClient, request.app.state.github_client)
    return PullRequestSyncService(
        repositories=repository_repository,
        github=github,
        pull_requests=MongoPullRequestRepository(mongo.database["pull_requests"]),
        sync_states=MongoSyncStateRepository(mongo.database["sync_states"]),
        max_records=settings.pr_sync_max_records,
        max_pages=settings.pr_sync_max_pages,
        detail_max_pages=settings.pr_sync_detail_max_pages,
    )
