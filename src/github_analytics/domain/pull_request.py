from dataclasses import dataclass
from datetime import datetime
from enum import StrEnum

from github_analytics.domain.timestamps import normalize_utc


class PullRequestState(StrEnum):
    OPEN = "open"
    CLOSED = "closed"


@dataclass(frozen=True, slots=True)
class GitHubUser:
    github_id: int | None
    login: str | None


@dataclass(frozen=True, slots=True)
class CommitAuthor:
    github_id: int | None
    login: str | None
    name: str | None


@dataclass(frozen=True, slots=True)
class PullRequestCommit:
    sha: str
    author: CommitAuthor
    committed_at: datetime

    def __post_init__(self) -> None:
        object.__setattr__(self, "committed_at", normalize_utc(self.committed_at))


@dataclass(frozen=True, slots=True)
class PullRequestReview:
    github_id: int
    reviewer: GitHubUser
    state: str
    submitted_at: datetime | None

    def __post_init__(self) -> None:
        if self.submitted_at is not None:
            object.__setattr__(self, "submitted_at", normalize_utc(self.submitted_at))


@dataclass(frozen=True, slots=True)
class PullRequest:
    id: str | None
    repository_id: str
    github_id: int
    number: int
    title: str
    author: GitHubUser
    state: PullRequestState
    draft: bool
    created_at: datetime
    updated_at: datetime
    closed_at: datetime | None = None
    merged_at: datetime | None = None
    additions: int | None = None
    deletions: int | None = None
    changed_files: int | None = None
    base_branch: str | None = None
    commits: tuple[PullRequestCommit, ...] = ()
    reviews: tuple[PullRequestReview, ...] = ()

    def __post_init__(self) -> None:
        for field in ("created_at", "updated_at", "closed_at", "merged_at"):
            value = getattr(self, field)
            if value is not None:
                object.__setattr__(self, field, normalize_utc(value))

        for count in (self.additions, self.deletions, self.changed_files):
            if count is not None and count < 0:
                raise ValueError("Pull request size metrics must be non-negative")

        # Copy incoming sequences so the frozen model cannot retain mutable lists.
        object.__setattr__(self, "commits", tuple(self.commits))
        object.__setattr__(self, "reviews", tuple(self.reviews))

    @property
    def is_merged(self) -> bool:
        return self.merged_at is not None
