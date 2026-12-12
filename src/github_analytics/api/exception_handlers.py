from fastapi import FastAPI, Request, status
from fastapi.responses import JSONResponse

from github_analytics.application.checkpoint import SyncBudgetExceededError
from github_analytics.application.pull_request_sync_service import (
    PullRequestSnapshotChangedError,
    SyncAlreadyRunningError,
)
from github_analytics.domain.errors import GitHubApiError, GitHubRateLimitError, RepositoryNotFoundError
from github_analytics.domain.sync_state import SyncOwnershipError


def register_exception_handlers(app: FastAPI) -> None:
    @app.exception_handler(RepositoryNotFoundError)
    async def repository_not_found_handler(
        request: Request,
        exc: RepositoryNotFoundError,
    ) -> JSONResponse:
        return JSONResponse(
            status_code=status.HTTP_404_NOT_FOUND,
            content={"detail": str(exc)},
        )

    @app.exception_handler(GitHubRateLimitError)
    async def github_rate_limit_handler(
        request: Request,
        exc: GitHubRateLimitError,
    ) -> JSONResponse:
        return JSONResponse(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            content={"detail": "GitHub API rate limit reached"},
            headers={"Retry-After": str(exc.retry_after_seconds)} if exc.retry_after_seconds is not None else None,
        )

    @app.exception_handler(GitHubApiError)
    async def github_api_error_handler(
        request: Request,
        exc: GitHubApiError,
    ) -> JSONResponse:
        return JSONResponse(
            status_code=status.HTTP_502_BAD_GATEWAY,
            content={"detail": "GitHub API request failed"},
        )


    @app.exception_handler(SyncAlreadyRunningError)
    async def sync_already_running_handler(request: Request, exc: SyncAlreadyRunningError) -> JSONResponse:
        return JSONResponse(status_code=409, content={"detail": "Repository synchronization already running"})

    @app.exception_handler(PullRequestSnapshotChangedError)
    async def snapshot_changed_handler(request: Request, exc: PullRequestSnapshotChangedError) -> JSONResponse:
        return JSONResponse(status_code=409, content={"detail": "Pull request snapshot changed during synchronization"})

    @app.exception_handler(SyncBudgetExceededError)
    async def sync_budget_handler(request: Request, exc: SyncBudgetExceededError) -> JSONResponse:
        return JSONResponse(status_code=409, content={"detail": "Synchronization record budget exceeded"})

    @app.exception_handler(SyncOwnershipError)
    async def sync_ownership_handler(request: Request, exc: SyncOwnershipError) -> JSONResponse:
        return JSONResponse(status_code=409, content={"detail": "Synchronization ownership lost; inspect sync state"})
