import re

_OWNER = re.compile(r"[A-Za-z0-9][A-Za-z0-9-]*")
_REPOSITORY = re.compile(r"[A-Za-z0-9_.-]+")


def split_repository_name(full_name: str) -> tuple[str, str]:
    parts = full_name.split("/")
    if len(parts) != 2:
        raise ValueError("Repository name must have the form owner/repository")
    owner, name = parts
    if not _OWNER.fullmatch(owner) or not _REPOSITORY.fullmatch(name) or name in {".", ".."}:
        raise ValueError("Invalid characters in repository name")
    return owner, name
