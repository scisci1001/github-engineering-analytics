class RepositoryNotFoundError(Exception):
    def __init__(self, full_name: str) -> None:
        super().__init__(f"Repository not found: {full_name}")
        self.full_name = full_name


class GitHubApiError(Exception):
    def __init__(self, status_code: int, message: str) -> None:
        super().__init__(message)
        self.status_code = status_code


class GitHubRateLimitError(GitHubApiError):
    def __init__(self, status_code: int, message: str, *, retry_after_seconds: int | None = None) -> None:
        super().__init__(status_code, message)
        self.retry_after_seconds = retry_after_seconds
