"""The factory profile's PreToolUse hook: exit 0 allows, exit 2 blocks."""

import json
import subprocess
import sys
from pathlib import Path

import pytest

GUARD = Path(__file__).resolve().parents[2] / ".claude" / "hooks" / "factory_guard.py"


def run_guard(stdin: str) -> int:
    return subprocess.run(  # noqa: S603
        [sys.executable, str(GUARD)], input=stdin, text=True, capture_output=True
    ).returncode


def init_repo(path: Path, branch: str) -> Path:
    subprocess.run(["git", "init", "-q", "-b", branch, str(path)], check=True)  # noqa: S603, S607
    return path


@pytest.fixture
def factory_repo(tmp_path: Path) -> Path:
    return init_repo(tmp_path / "factory", "factory/work")


@pytest.fixture
def other_repo(tmp_path: Path) -> Path:
    return init_repo(tmp_path / "other", "chore/work")


def guard(command: str, cwd: Path) -> int:
    return run_guard(json.dumps({"tool_input": {"command": command}, "cwd": str(cwd)}))


@pytest.mark.parametrize(
    "command",
    [
        "git commit -m x",
        "git push -u origin factory/work",
        "git push origin HEAD:refs/heads/factory/130-remaining-fixes",
        "git push origin HEAD",
        "/usr/bin/git push origin factory/work",
        "git add . && git commit -m x",
        "gh pr create --draft --title t",
        "ls -la",
    ],
)
def test_allowed_on_factory_branch(command: str, factory_repo: Path) -> None:
    assert guard(command, factory_repo) == 0


@pytest.mark.parametrize(
    "command",
    [
        "git push origin main",
        "git push origin HEAD:main",
        "git push origin HEAD:refs/heads/release",
        "git push --mirror origin",
        "git push --all origin",
        "git push origin --delete factory/work",
        "git push origin :factory/work",
        "git push origin +factory/work",
        "git push --force origin factory/work",
        "git push -fu origin factory/work",
        "git push",
        "git checkout main && git commit -m x",
        "cd /tmp && git commit -m x",
        "bash -c 'git push origin main'",
        "git commit -m $(echo x)",
        "gh pr create --title 'x --draft'",
        "gh pr create --title t",
    ],
)
def test_refused_on_factory_branch(command: str, factory_repo: Path) -> None:
    assert guard(command, factory_repo) == 2


@pytest.mark.parametrize(
    "command",
    ["git commit -m x", "git push origin factory/work", "/usr/bin/git push origin factory/work"],
)
def test_refused_on_other_branch(command: str, other_repo: Path) -> None:
    assert guard(command, other_repo) == 2


def test_git_dash_c_checks_that_repo(factory_repo: Path, other_repo: Path) -> None:
    assert guard(f"git -C {other_repo} commit -m x", factory_repo) == 2
    assert guard(f"git -C {factory_repo} commit -m x", other_repo) == 0


@pytest.mark.parametrize(
    "stdin", ["", "not json", "{}", '{"tool_input": {}}', '{"tool_input": {"command": 5}}']
)
def test_malformed_input_fails_closed(stdin: str) -> None:
    assert run_guard(stdin) == 2
