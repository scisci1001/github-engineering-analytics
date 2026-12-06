from dataclasses import dataclass
from datetime import datetime

from github_analytics.domain.timestamps import normalize_utc


@dataclass(frozen=True, slots=True)
class GitHubRepository:
    id: str | None
    github_id: int
    owner: str
    name: str
    full_name: str
    default_branch: str
    html_url: str
    github_created_at: datetime | None = None
    github_updated_at: datetime | None = None
    created_at: datetime | None = None
    updated_at: datetime | None = None

    def __post_init__(self) -> None:
        for field in ("github_created_at", "github_updated_at", "created_at", "updated_at"):
            value = getattr(self, field)
            if value is not None:
                object.__setattr__(self, field, normalize_utc(value))
