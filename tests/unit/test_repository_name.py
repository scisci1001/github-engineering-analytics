import pytest

from github_analytics.domain.repository_name import split_repository_name


@pytest.mark.parametrize("name", ["fastapi/fastapi", "my-org/my_repo.py", "owner/.github"])
def test_valid_repository_name(name: str) -> None:
    assert split_repository_name(name) == tuple(name.split("/"))


@pytest.mark.parametrize("name", ["owner/..", "owner/.", "owner/a/b", "owner/a?b", "owner/a#b", "owner/a%2fb", "owner/a b", "owner/", "/repo"])
def test_invalid_repository_name(name: str) -> None:
    with pytest.raises(ValueError):
        split_repository_name(name)
