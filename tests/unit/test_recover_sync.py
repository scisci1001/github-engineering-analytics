import pytest

from github_analytics.infrastructure.mongodb.recover_sync import build_parser

VALID = ["--repository-id", "507f1f77bcf86cd799439011", "--resource", "pull_requests", "--run-id", "run-1"]


def test_recovery_requires_explicit_offline_confirmation() -> None:
    with pytest.raises(SystemExit) as exc:
        build_parser().parse_args(VALID)
    assert exc.value.code == 2


def test_recovery_accepts_valid_arguments() -> None:
    args = build_parser().parse_args([*VALID, "--confirm-stopped"])
    assert args.repository_id == "507f1f77bcf86cd799439011"
    assert args.resource == "pull_requests"
    assert args.run_id == "run-1"
    assert args.confirm_stopped is True


@pytest.mark.parametrize(
    ("flag", "value"),
    [("--repository-id", "invalid"), ("--resource", "unknown"), ("--run-id", "")],
)
def test_recovery_rejects_invalid_arguments(flag: str, value: str) -> None:
    args = [*VALID, "--confirm-stopped"]
    args[args.index(flag) + 1] = value
    with pytest.raises(SystemExit) as exc:
        build_parser().parse_args(args)
    assert exc.value.code == 2
