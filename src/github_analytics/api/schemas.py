from datetime import datetime
from typing import Generic, TypeVar

from pydantic import BaseModel, Field, field_validator

from github_analytics.domain.repository import GitHubRepository
from github_analytics.domain.repository_name import split_repository_name
from github_analytics.domain.sync_state import SyncResource, SyncState, SyncStatus


class RepositoryCreateRequest(BaseModel):
    full_name: str = Field(
        examples=["fastapi/fastapi"],
        description="GitHub repository in owner/name form.",
    )


    @field_validator("full_name")
    @classmethod
    def validate_full_name(cls, value: str) -> str:
        split_repository_name(value)
        return value


class RepositoryResponse(BaseModel):
    id: str
    github_id: int
    owner: str
    name: str
    full_name: str
    default_branch: str
    html_url: str
    github_created_at: datetime | None
    github_updated_at: datetime | None
    created_at: datetime | None
    updated_at: datetime | None

    @classmethod
    def from_domain(cls, repository: GitHubRepository) -> "RepositoryResponse":
        if repository.id is None:
            raise ValueError("Persisted repository must have an internal ID")

        return cls(
            id=repository.id,
            github_id=repository.github_id,
            owner=repository.owner,
            name=repository.name,
            full_name=repository.full_name,
            default_branch=repository.default_branch,
            html_url=repository.html_url,
            github_created_at=repository.github_created_at,
            github_updated_at=repository.github_updated_at,
            created_at=repository.created_at,
            updated_at=repository.updated_at,
        )


T = TypeVar("T")


class PageResponse(BaseModel, Generic[T]):
    items: list[T]
    total: int
    offset: int
    limit: int


class SyncStateResponse(BaseModel):
    repository_id: str
    resource: SyncResource
    status: SyncStatus
    run_id: str | None
    last_started_at: datetime
    last_completed_at: datetime | None
    checkpoint: datetime | None
    processed_count: int
    last_error: str | None

    @classmethod
    def from_domain(cls, state: SyncState) -> "SyncStateResponse":
        return cls(
            repository_id=state.repository_id,
            resource=state.resource,
            status=state.status,
            run_id=state.run_id,
            last_started_at=state.last_started_at,
            last_completed_at=state.last_completed_at,
            checkpoint=state.checkpoint,
            processed_count=state.processed_count,
            last_error=state.last_error,
        )

