from dataclasses import FrozenInstanceError, replace
from datetime import UTC, datetime, timedelta, timezone

import pytest

from github_analytics.domain.pull_request import (
    CommitAuthor,
    GitHubUser,
    PullRequest,
    PullRequestCommit,
    PullRequestReview,
    PullRequestState,
)

NOW = datetime(2026, 12, 10, 12, tzinfo=UTC)
OFFSET_TIME = NOW.astimezone(timezone(timedelta(hours=2)))


def make_pull_request() -> PullRequest:
    return PullRequest(
        id=None,
        repository_id="507f1f77bcf86cd799439011",
        github_id=123,
        number=42,
        title="Improve query performance",
        author=GitHubUser(1, "developer"),
        state=PullRequestState.OPEN,
        draft=False,
        created_at=NOW,
        updated_at=NOW,
    )


def test_open_pull_request_defaults() -> None:
    pr = make_pull_request()
    assert pr.id is None
    assert pr.commits == ()
    assert pr.reviews == ()
    assert pr.additions is None
    assert not pr.is_merged


def test_closed_pull_request_is_not_necessarily_merged() -> None:
    pr = replace(make_pull_request(), state=PullRequestState.CLOSED, closed_at=NOW)
    assert not pr.is_merged
    assert replace(pr, merged_at=NOW).is_merged


def test_all_pull_request_timestamps_normalized() -> None:
    pr = replace(
        make_pull_request(), created_at=OFFSET_TIME, updated_at=OFFSET_TIME,
        closed_at=OFFSET_TIME, merged_at=OFFSET_TIME,
    )
    for value in (pr.created_at, pr.updated_at, pr.closed_at, pr.merged_at):
        assert value == NOW
        assert value is not None and value.tzinfo is UTC


@pytest.mark.parametrize("field", ["created_at", "updated_at", "closed_at", "merged_at"])
def test_naive_pull_request_timestamp_rejected(field: str) -> None:
    with pytest.raises(ValueError, match="Timezone-aware"):
        replace(make_pull_request(), **{field: NOW.replace(tzinfo=None)})


def test_commit_without_linked_github_account() -> None:
    commit = PullRequestCommit("abc123", CommitAuthor(None, None, "Developer"), OFFSET_TIME)
    assert commit.author.github_id is None
    assert commit.author.login is None
    assert commit.committed_at.tzinfo is UTC
    assert commit.committed_at == NOW


def test_review_timestamp_normalized() -> None:
    review = PullRequestReview(10, GitHubUser(2, "reviewer"), "APPROVED", OFFSET_TIME)
    assert review.submitted_at is not None
    assert review.submitted_at.tzinfo is UTC
    assert review.submitted_at == NOW


def test_review_without_submission_time() -> None:
    review = PullRequestReview(10, GitHubUser(None, None), "PENDING", None)
    assert review.submitted_at is None


def test_naive_embedded_timestamps_rejected() -> None:
    naive = NOW.replace(tzinfo=None)
    with pytest.raises(ValueError, match="Timezone-aware"):
        PullRequestCommit("abc123", CommitAuthor(None, None, None), naive)
    with pytest.raises(ValueError, match="Timezone-aware"):
        PullRequestReview(10, GitHubUser(2, "reviewer"), "APPROVED", naive)


def test_embedded_objects_and_tuple_are_immutable() -> None:
    commit = PullRequestCommit("abc123", CommitAuthor(None, None, None), NOW)
    review = PullRequestReview(10, GitHubUser(2, "reviewer"), "APPROVED", NOW)
    pr = replace(make_pull_request(), commits=(commit,), reviews=(review,))
    assert pr.commits == (commit,)
    assert pr.reviews == (review,)
    with pytest.raises(FrozenInstanceError):
        setattr(pr, "title", "Changed")
    with pytest.raises(FrozenInstanceError):
        setattr(commit, "sha", "changed")


@pytest.mark.parametrize("field", ["additions", "deletions", "changed_files"])
def test_negative_size_metrics_rejected(field: str) -> None:
    with pytest.raises(ValueError, match="non-negative"):
        replace(make_pull_request(), **{field: -1})


def test_zero_size_is_distinct_from_unknown_size() -> None:
    pr = replace(make_pull_request(), additions=0, deletions=0, changed_files=0)
    assert pr.additions == 0
    assert make_pull_request().additions is None
