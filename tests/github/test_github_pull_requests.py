import httpx
import pytest

from github_analytics.domain.errors import GitHubApiError
from github_analytics.infrastructure.github.client import HttpGitHubRepositoryClient

STAMP = "2026-12-10T12:00:00Z"
DETAIL = {"id": 123, "number": 1, "title": "PR", "user": None, "state": "open", "draft": False,
          "created_at": STAMP, "updated_at": STAMP, "closed_at": None, "merged_at": None,
          "additions": 0, "deletions": 1, "changed_files": 1, "base": {"ref": "main"}, "commits": 1}
COMMIT = {"sha": "abc", "author": None, "commit": {"author": {"name": "Dev"}, "committer": {"date": STAMP}}}
REVIEW = {"id": 44, "user": None, "state": "APPROVED", "submitted_at": STAMP}


async def test_list_is_lazy_and_sorted():
    calls = []
    def handler(request):
        calls.append(request)
        assert request.url.params["sort"] == "updated"
        assert request.url.params["direction"] == "desc"
        assert request.url.params["state"] == "all"
        return httpx.Response(200, json=[{"number": 1, "updated_at": STAMP}])
    async with httpx.AsyncClient(base_url="https://api.github.com", transport=httpx.MockTransport(handler)) as http:
        client = HttpGitHubRepositoryClient(token=None, api_version="2026-03-10", client=http)
        pages = client.iter_pull_request_pages("a/b", max_pages=2)
        assert not calls
        result = [page async for page in pages]
        assert result[0][0].number == 1
        assert result[0][0].updated_at.utcoffset().total_seconds() == 0
        assert len(calls) == 1


@pytest.mark.parametrize("count,commits,reviews,expected_error", [
    (1, [COMMIT], [REVIEW], None),
    (0, [], [], None),
    (251, [], [], "listing limit"),
    (2, [COMMIT], [], "Incomplete"),
    (2, [COMMIT, COMMIT], [], "Invalid GitHub PR snapshot"),
    (1, [COMMIT], [REVIEW, REVIEW], "Invalid GitHub PR snapshot"),
    (1, [{}], [], "Invalid GitHub PR snapshot"),
])
async def test_snapshot(count, commits, reviews, expected_error):
    def handler(request):
        path = request.url.path
        if path.endswith("/commits"):
            return httpx.Response(200, json=commits)
        if path.endswith("/reviews"):
            return httpx.Response(200, json=reviews)
        return httpx.Response(200, json={**DETAIL, "commits": count})
    async with httpx.AsyncClient(base_url="https://api.github.com", transport=httpx.MockTransport(handler)) as http:
        client = HttpGitHubRepositoryClient(token=None, api_version="2026-03-10", client=http)
        if expected_error:
            with pytest.raises(GitHubApiError, match=expected_error):
                await client.get_pull_request("a/b", "internal", 1)
        else:
            pr = await client.get_pull_request("a/b", "internal", 1)
            assert pr.repository_id == "internal"
            assert len(pr.commits) == count
            assert len(pr.reviews) == len(reviews)
            assert pr.additions == 0
            if count:
                assert pr.commits[0].author.name == "Dev"
                assert pr.commits[0].author.github_id is None


async def test_reviews_and_commits_follow_next_links():
    seen = []

    def handler(request):
        path = request.url.path
        seen.append((path, request.url.params.get("page")))
        if path.endswith("/commits") or path.endswith("/reviews"):
            item = COMMIT if path.endswith("/commits") else REVIEW
            key = "sha" if path.endswith("/commits") else "id"
            if request.url.params.get("page") == "2":
                return httpx.Response(200, json=[{**item, key: "def" if key == "sha" else 45}])
            return httpx.Response(200, json=[item], headers={"Link": f'<{path}?page=2>; rel="next"'})
        return httpx.Response(200, json={**DETAIL, "commits": 2})

    async with httpx.AsyncClient(base_url="https://api.github.com", transport=httpx.MockTransport(handler)) as http:
        client = HttpGitHubRepositoryClient(token=None, api_version="2026-03-10", client=http)
        pr = await client.get_pull_request("a/b", "internal", 1)
        assert len(pr.commits) == len(pr.reviews) == 2
        assert len(seen) == 5
        with pytest.raises(GitHubApiError, match="page budget exhausted"):
            await client.get_pull_request("a/b", "internal", 1, max_pages=1)


async def test_review_failure_propagates():
    def handler(request):
        if request.url.path.endswith("/commits"):
            return httpx.Response(200, json=[COMMIT])
        if request.url.path.endswith("/reviews"):
            return httpx.Response(403)
        return httpx.Response(200, json=DETAIL)

    async with httpx.AsyncClient(base_url="https://api.github.com", transport=httpx.MockTransport(handler)) as http:
        client = HttpGitHubRepositoryClient(token=None, api_version="2026-03-10", client=http)
        with pytest.raises(GitHubApiError) as error:
            await client.get_pull_request("a/b", "internal", 1)
        assert error.value.status_code == 403
