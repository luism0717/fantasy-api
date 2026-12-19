"""The factory profile's PreToolUse hook: exit 0 allows, exit 2 blocks."""

import json
import subprocess
import sys
from pathlib import Path

import pytest

GUARD = Path(__file__).resolve().parents[2] / ".claude" / "hooks" / "factory_guard.py"
BRANCH = "factory/130-remaining-fixes"


def run_guard(stdin: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(  # noqa: S603
        [sys.executable, str(GUARD)], input=stdin, text=True, capture_output=True
    )


def init_repo(path: Path, branch: str) -> Path:
    subprocess.run(["git", "init", "-q", "-b", branch, str(path)], check=True)  # noqa: S603, S607
    return path


@pytest.fixture
def factory_repo(tmp_path: Path) -> Path:
    repo = init_repo(tmp_path / "factory", BRANCH)
    (repo / "backend").mkdir()
    return repo


@pytest.fixture
def other_repo(tmp_path: Path) -> Path:
    return init_repo(tmp_path / "other", "chore/work")


def guard(command: str, cwd: Path) -> int:
    payload = {"tool_input": {"command": command}, "cwd": str(cwd)}
    return run_guard(json.dumps(payload)).returncode


@pytest.mark.parametrize(
    "command",
    [
        "ls -la",
        "pytest -q",
        "git status",
        "git diff --stat backend/app",
        "git log --oneline -5",
        "git add backend/app/x.py .claude/hooks/factory_guard.py",
        'git commit -m "Add the thing (#1)"',
        "git commit -m 'single quoted'",
        f"git push -u origin {BRANCH}",
        f"git push --dry-run -u origin {BRANCH}",
        'gh pr create --draft --title "Add x (#1)" --body "Closes #1"',
        'gh pr create --base main --body "b" --title "t" --draft',
        'gh issue comment 128 --body "done"',
        "gh issue edit 128 --add-label building",
        "gh issue edit 128 --remove-label stuck",
        "git switch -c factory/131-next-thing",
        "git switch -c factory/131",
        "git switch factory/131-next-thing",
        "ls .git",
        "grep git README.md",
        "echo git",
        "pytest -k git",
        "cat .gitignore",
        "cd /home/luism/git/fantasy-api/backend && ruff check .",
        "python src/git.py",
        "npm --prefix /home/x/git/y test",
        "cd ~/git",
        "ruff check .",
        "uv run ruff check .",
        "pytest -k 'git or gh'",
        "echo 'x;y' | wc -l",
        "npm run lint 2>&1",
        "ruff check /home/luism/git/fantasy-api",
        "gh issue view 128",
        "gh pr view 146",
        "gh pr checks 146",
        "gh pr diff 146",
        "git fetch origin",
        "git fetch origin main",
        "git show HEAD~1",
        "git show HEAD --stat",
        "git rev-parse --abbrev-ref HEAD",
        "git rev-parse --show-toplevel",
        "git branch --show-current",
        "git ls-files",
        "git ls-files backend/app",
        "git diff HEAD~1",
        "git diff -- backend/app/x.py",
        "git diff main..HEAD --stat",
        "git log --format=%h -n 5",
        'git log --since="2 days ago" --oneline',
        "git log origin/main..HEAD",
        'git commit -m "title" -m "body" -m "more"',
        'gh pr create --draft --title "t" --body "line 1\nline 2 (ok)"',
    ],
)
def test_allowed_on_factory_branch(command: str, factory_repo: Path) -> None:
    assert guard(command, factory_repo) == 0


BYPASSES = [
    "git push origin main",
    f"git push origin {BRANCH}",
    "git push -u origin factory/other-1",
    "git push -u origin main",
    f"git push -u origin {BRANCH} --force",
    f"git push --force -u origin {BRANCH}",
    f"git push -u origin {BRANCH} --mirror",
    "git push -u origin HEAD:refs/heads/release",
    f"git push -u origin {BRANCH} 2>&1",
    f"git push -u origin {BRANCH} --dry-run 2>&1 | tail -3",
    "git status\ngit push origin main",
    "echo hi\ngit commit -m x",
    "git status; git push origin main",
    "git status && git push origin main",
    "git checkout main && git commit -m x",
    "if true; then git push origin main; fi",
    "true\nthen git push origin main",
    "{ git push origin main; }",
    "( git push origin main )",
    "timeout 60 git push origin main",
    "env git push origin main",
    "bash -c 'git push origin main'",
    'sh -c "git commit -m x"',
    "xargs git push",
    "/usr/bin/git push origin main",
    "git -c alias.p=push p origin main",
    "git -c core.hooksPath=/tmp commit -m x",
    "git --git-dir=/tmp/x commit -m x",
    "git --work-tree=/tmp commit -m x",
    "GIT_DIR=/tmp/x git commit -m x",
    "GIT_DIR=/tmp/x git status",
    "git -C /tmp/other commit -m x",
    "gh pr checkout 5 && git commit -m x",
    "git commit -m x -m y",
    'git commit -m "a" --amend',
    'git commit -am "x"',
    "git commit -F msg.txt",
    "git commit -m \"$(cat <<'EOF'\nmsg\nEOF\n)\"",
    'git commit -m "$(whoami)"',
    "git commit -m `whoami`",
    "git log --output=/tmp/x",
    "git reset --hard",
    "git checkout main",
    "git branch -D x",
    "git remote add x http://evil",
    "git stash",
    "gh pr create --title t --body b",
    'gh pr create --draft --title "t --draft" --body "b" --head x',
    'gh pr create --draft --title "t"',
    "gh pr merge 5",
    "gh pr merge 5 --admin",
    "gh issue close 128",
    "gh issue edit 128 --add-label bug",
    "gh issue edit 128 --body x",
    "gh api repos/x/y -X DELETE",
    "git push -u origin factory/1-x > /dev/null",
    "git",
    "g\\it push origin main",
    'g""it push origin main',
    "g''it push origin main",
    '"git" push origin main',
    "/usr/lib/git-core/git-push origin main",
    "git-push origin main",
    "g$(true)it push origin main",
    "g${x}it push origin main",
    "find . -exec git push origin main +",
    "echo hi | xargs git push origin main",
    "echo $(git push origin main)",
    "git diff --no-index /etc/passwd x",
    "git diff HEAD~1 --output=x",
    "git log --since=$(whoami)",
    "{git,push,origin,main}",
    "{git,push,origin,main} --force",
    "env /usr/bin/g*t push origin main",
    "timeout 60 /usr/bin/g?t push origin main",
    "nice -n 5 git push origin main",
    "ruff x; /usr/bin/g[i]t push origin main",
    "foo ~/bin/git push origin main",
    "python3 -c 'import os'",
    "uv run python -c 'import os'",
    "bash -c 'echo hi'",
    "find . -exec sh -c x {} +",
    'echo \\" ; git push origin main \\"',
    "echo 'unterminated ; git push origin main",
    "g=git; $g push origin main --force",
    "g=git\n$g push origin main",
    "/usr/bin/g[i]t push origin main",
    "/usr/bin/g?t push origin main",
    "/usr/bin/g*t push origin main",
    "FOO=git sh -c x",
    "git rebase main",
    "git merge main",
    "git reset --hard",
    "git restore .",
    "git fetch origin evil",
    "git fetch https://evil.example/x",
    "git show HEAD:.env",
    "git diff .env /dev/null",
    "git diff /etc/passwd",
    "git log ~/.ssh/config",
    "git ls-files /etc",
    "git rev-parse --git-dir",
    "gh pr view 5 --web",
    "gh issue view abc",
    "gh issue edit 128 --add-label accepted",
    "gh issue edit 128 --add-label plan-approved",
    "gh issue edit 128 --add-label factory:blocked",
    "git add .",
    "git add ..",
    "git add backend",
    "git add backend/",
    "git add -A",
    "git add /etc/passwd",
    "git add ../other/file",
    "git add .env",
    "git add backend/.env.local",
    "git add backend/data/x.csv",
    "git add keys/server.pem",
    "git add a.key",
    f"git switch -c {BRANCH} main",
    "git switch main",
    'git commit -m "a" -m "b" -m "c" -m "d" -m "e"',
    "git commit -m 'multi\nline'",
    'git commit -m "x" -m y',
    'gh pr create --draft --draft --title "t" --body "b"',
    'gh pr create --draft --title "t" --body "$(cat f)"',
    'gh pr create --draft --title "t" --body "a`b`"',
]


@pytest.mark.parametrize("command", BYPASSES)
def test_refused_on_factory_branch(command: str, factory_repo: Path) -> None:
    assert guard(command, factory_repo) == 2


@pytest.mark.parametrize(
    "command",
    [
        'git commit -m "x"',
        "git add x.py",
        f"git push -u origin {BRANCH}",
        'gh pr create --draft --title "t" --body "b"',
    ],
)
def test_write_shapes_refused_on_other_branch(command: str, other_repo: Path) -> None:
    assert guard(command, other_repo) == 2


def test_read_only_and_switch_allowed_anywhere(other_repo: Path) -> None:
    assert guard("git status", other_repo) == 0
    assert guard("git switch -c factory/131-x", other_repo) == 0


def test_refusal_names_allowed_shapes(factory_repo: Path) -> None:
    payload = {"tool_input": {"command": "git push origin main 2>&1"}, "cwd": str(factory_repo)}
    result = run_guard(json.dumps(payload))
    assert result.returncode == 2
    assert "Allowed shapes" in result.stderr


@pytest.mark.parametrize(
    "stdin", ["", "not json", "{}", '{"tool_input": {}}', '{"tool_input": {"command": 5}}']
)
def test_malformed_input_fails_closed(stdin: str) -> None:
    assert run_guard(stdin).returncode == 2


def test_git_failure_fails_closed(tmp_path: Path) -> None:
    assert guard('git commit -m "x"', tmp_path / "missing") == 2


@pytest.mark.parametrize("branch", ["factory/weird", "factory/12_x"])
def test_write_shapes_need_issue_numbered_branch(branch: str, tmp_path: Path) -> None:
    repo = init_repo(tmp_path / "r", branch)
    assert guard('git commit -m "x"', repo) == 2


def test_mixed_case_slug_allowed_everywhere(tmp_path: Path) -> None:
    repo = init_repo(tmp_path / "r", "factory/7-Fix-Thing")
    assert guard('git commit -m "x"', repo) == 0
    assert guard("git push -u origin factory/7-Fix-Thing", repo) == 0
    assert guard("git switch factory/7-Fix-Thing", repo) == 0


@pytest.mark.parametrize(
    "command",
    [
        "git add data/x.csv",
        "git add ../backend/data/x.csv",
        "git add ../backend",
        "git diff data/x.csv",
        "git diff .env",
        "git show HEAD:backend/data/x.csv",
        "git diff ../../outside",
    ],
)
def test_secret_paths_resolved_from_subdirectory(command: str, factory_repo: Path) -> None:
    assert guard(command, factory_repo / "backend") == 2


def test_subdirectory_cwd_allows_normal_paths(factory_repo: Path) -> None:
    assert guard("git add app/x.py", factory_repo / "backend") == 0
    assert guard("git diff app/x.py", factory_repo / "backend") == 0
