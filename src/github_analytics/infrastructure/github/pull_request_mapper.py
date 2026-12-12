from datetime import datetime
from typing import Any

from github_analytics.application.github_pull_request_client import PullRequestSummary
from github_analytics.domain.errors import GitHubApiError
from github_analytics.domain.pull_request import (
    CommitAuthor, GitHubUser, PullRequest, PullRequestCommit, PullRequestReview, PullRequestState,
)
from github_analytics.domain.timestamps import normalize_utc


def timestamp(value: str) -> datetime:
    return normalize_utc(datetime.fromisoformat(value.replace("Z", "+00:00")))


def optional_timestamp(value: str | None) -> datetime | None:
    return timestamp(value) if value is not None else None


def user(data: dict[str, Any] | None) -> GitHubUser:
    return GitHubUser(data["id"], data["login"]) if data is not None else GitHubUser(None, None)


def summary(data: dict[str, Any]) -> PullRequestSummary:
    try:
        number = data["number"]
        if type(number) is not int or number < 1:
            raise ValueError("Invalid number")
        return PullRequestSummary(number, timestamp(data["updated_at"]))
    except (KeyError, TypeError, ValueError, AttributeError) as exc:
        raise GitHubApiError(502, "Invalid GitHub PR summary") from exc


def commit(data: dict[str, Any]) -> PullRequestCommit:
    account = user(data["author"])
    metadata = data["commit"]
    author = metadata["author"]
    return PullRequestCommit(
        sha=data["sha"],
        author=CommitAuthor(account.github_id, account.login, author["name"] if author else None),
        committed_at=timestamp(metadata["committer"]["date"]),
    )


def review(data: dict[str, Any]) -> PullRequestReview:
    return PullRequestReview(
        github_id=data["id"], reviewer=user(data["user"]), state=data["state"],
        submitted_at=optional_timestamp(data.get("submitted_at")),
    )


def aggregate(
    data: dict[str, Any], repository_id: str, commits: list[dict[str, Any]], reviews: list[dict[str, Any]]
) -> PullRequest:
    try:
        mapped_commits = tuple(commit(item) for item in commits)
        mapped_reviews = tuple(review(item) for item in reviews)
        if len({item.sha for item in mapped_commits}) != len(mapped_commits):
            raise ValueError("Duplicate commits")
        if len({item.github_id for item in mapped_reviews}) != len(mapped_reviews):
            raise ValueError("Duplicate reviews")
        return PullRequest(
            id=None, repository_id=repository_id, github_id=data["id"], number=data["number"],
            title=data["title"], author=user(data["user"]), state=PullRequestState(data["state"]),
            draft=data["draft"], created_at=timestamp(data["created_at"]), updated_at=timestamp(data["updated_at"]),
            closed_at=optional_timestamp(data["closed_at"]), merged_at=optional_timestamp(data["merged_at"]),
            additions=data["additions"], deletions=data["deletions"], changed_files=data["changed_files"],
            base_branch=data["base"]["ref"], commits=mapped_commits, reviews=mapped_reviews,
        )
    except (KeyError, TypeError, ValueError, AttributeError) as exc:
        raise GitHubApiError(502, "Invalid GitHub PR snapshot") from exc
