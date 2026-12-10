from typing import Any

from bson import ObjectId

from github_analytics.domain.pull_request import (
    CommitAuthor,
    GitHubUser,
    PullRequest,
    PullRequestCommit,
    PullRequestReview,
    PullRequestState,
)


def pull_request_to_document(pr: PullRequest) -> dict[str, Any]:
    return {
        "repository_id": ObjectId(pr.repository_id),
        "github_id": pr.github_id,
        "number": pr.number,
        "title": pr.title,
        "author": {"github_id": pr.author.github_id, "login": pr.author.login},
        "state": pr.state.value,
        "draft": pr.draft,
        "created_at": pr.created_at,
        "updated_at": pr.updated_at,
        "closed_at": pr.closed_at,
        "merged_at": pr.merged_at,
        "additions": pr.additions,
        "deletions": pr.deletions,
        "changed_files": pr.changed_files,
        "base_branch": pr.base_branch,
        "commits": [
            {
                "sha": commit.sha,
                "author": {
                    "github_id": commit.author.github_id,
                    "login": commit.author.login,
                    "name": commit.author.name,
                },
                "committed_at": commit.committed_at,
            }
            for commit in pr.commits
        ],
        "reviews": [
            {
                "github_id": review.github_id,
                "reviewer": {"github_id": review.reviewer.github_id, "login": review.reviewer.login},
                "state": review.state,
                "submitted_at": review.submitted_at,
            }
            for review in pr.reviews
        ],
    }


def pull_request_from_document(document: dict[str, Any]) -> PullRequest:
    return PullRequest(
        id=str(document["_id"]),
        repository_id=str(document["repository_id"]),
        github_id=document["github_id"],
        number=document["number"],
        title=document["title"],
        author=GitHubUser(**document["author"]),
        state=PullRequestState(document["state"]),
        draft=document["draft"],
        created_at=document["created_at"],
        updated_at=document["updated_at"],
        closed_at=document.get("closed_at"),
        merged_at=document.get("merged_at"),
        additions=document.get("additions"),
        deletions=document.get("deletions"),
        changed_files=document.get("changed_files"),
        base_branch=document.get("base_branch"),
        commits=tuple(
            PullRequestCommit(
                sha=commit["sha"],
                author=CommitAuthor(**commit["author"]),
                committed_at=commit["committed_at"],
            )
            for commit in document.get("commits", [])
        ),
        reviews=tuple(
            PullRequestReview(
                github_id=review["github_id"],
                reviewer=GitHubUser(**review["reviewer"]),
                state=review["state"],
                submitted_at=review["submitted_at"],
            )
            for review in document.get("reviews", [])
        ),
    )
