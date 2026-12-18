"""PreToolUse hook for the factory profile. Exit 0 = allow, exit 2 = block.

Allowlist design: a Bash command that mentions git or gh at all is allowed only if the
whole command is a single line matching one of the exact shapes below. Everything else
that mentions git/gh is refused. Commands that do not mention git/gh are left alone.
Fails closed: any error or bad input exits 2.

It reads command text only. It cannot see git aliases or config, scripts that run git,
remote URLs, `gh api`/`curl`, or reads like `cat .env`.
"""

import json
import os
import re
import subprocess
import sys

STATE_LABELS = {"factory:in-progress", "factory:blocked", "factory:needs-review"}
MENTIONS_GIT = re.compile(r"(?<![\w-])(git|gh)(?![\w-])", re.IGNORECASE)
FORBIDDEN = re.compile(r"[\n\r;&|(){}`$<>\\]")
PATH = r"[A-Za-z0-9._/-]+"
QUOTED = r"(?:\"[^\"]*\"|'[^']*')"
BRANCH = r"factory/\d+(?:-[a-z0-9][a-z0-9-]*)?"
READ_FLAG = (
    r"--?(?!output|git-dir|work-tree|exec-path|ext-diff|textconv)[A-Za-z0-9][A-Za-z0-9-]*(?:="
    + PATH
    + ")?"
)

READ_ONLY = re.compile(rf"git (?:status|diff|log)(?: (?:{READ_FLAG}|(?!-){PATH}))*")
SWITCH = re.compile(rf"git switch -c {BRANCH}")
ADD = re.compile(rf"git add(?: (?!-){PATH})+")
COMMIT = re.compile(rf"git commit -m {QUOTED}")
PUSH = re.compile(rf"git push(?: --dry-run)? -u origin ({BRANCH})")
PR_ARG = re.compile(rf" (--draft|--base main|--title {QUOTED}|--body {QUOTED})")
ISSUE_COMMENT = re.compile(rf"gh issue comment \d+ --body {QUOTED}")
ISSUE_LABEL = re.compile(r"gh issue edit \d+ --(?:add|remove)-label ([a-z:-]+)")

QUOTED_ANY = re.compile(QUOTED)


def check_quoted(text: str) -> str:
    unsafe = r"[\n\r$`\\]" if text[0] == '"' else r"[\n\r]"
    if re.search(unsafe, text):
        raise Refuse(
            "quoted strings may not contain newlines, $, backticks or backslashes"
        )
    return "Q"


SHAPES = """Allowed shapes (single line; outside quotes none of ; & | ( ) { } ` $ < > \\, so no 2>&1;
inside quotes no newline, $, backtick or backslash):
  git status|diff|log [flags] [paths]
  git add <paths>                           (on a factory/* branch)
  git commit -m "<one message>"             (on a factory/* branch; no heredocs)
  git switch -c factory/<n>[-<slug>]
  git push [--dry-run] -u origin factory/<n>[-<slug>]   (must equal the current branch)
  gh pr create --draft [--base main] --title "<t>" --body "<b>"
  gh issue comment <n> --body "<b>"
  gh issue edit <n> --add-label|--remove-label <state label>
Refused outright: git -c, --git-dir, --work-tree, GIT_* env, wrappers, compound commands."""


class Refuse(Exception):
    pass


def current_branch(cwd: str) -> str:
    out = subprocess.run(
        ["git", "-C", cwd, "branch", "--show-current"],
        capture_output=True,
        text=True,
        check=True,
    )
    return out.stdout.strip()


def require_factory_branch(cwd: str) -> str:
    branch = current_branch(cwd)
    if not branch.startswith("factory/"):
        raise Refuse(f"only allowed on factory/* branches (on {branch!r})")
    return branch


def check_pr_create(command: str) -> None:
    rest = command.removeprefix("gh pr create")
    names: list[str] = []
    while rest:
        m = PR_ARG.match(rest)
        if not m:
            raise Refuse("unexpected gh pr create argument")
        names.append(m.group(1).split(" ")[0])
        rest = rest[m.end() :]
    if sorted(names) != ["--body", "--draft", "--title"] and sorted(names) != [
        "--base",
        "--body",
        "--draft",
        "--title",
    ]:
        raise Refuse(
            "gh pr create needs exactly --draft, --title, --body (and optionally --base main)"
        )


def check(command: str, cwd: str) -> None:
    if not MENTIONS_GIT.search(command):
        return
    command = command.strip()
    unquoted = QUOTED_ANY.sub(lambda m: check_quoted(m.group()), command)
    if FORBIDDEN.search(unquoted):
        raise Refuse("git/gh commands must be a single plain line")
    if command.startswith("gh pr create"):
        check_pr_create(command)
    elif READ_ONLY.fullmatch(command) or SWITCH.fullmatch(command):
        pass
    elif ADD.fullmatch(command) or COMMIT.fullmatch(command):
        require_factory_branch(cwd)
    elif m := PUSH.fullmatch(command):
        if require_factory_branch(cwd) != m.group(1):
            raise Refuse("push branch must equal the current branch")
    elif ISSUE_COMMENT.fullmatch(command):
        pass
    elif (m := ISSUE_LABEL.fullmatch(command)) and m.group(1) in STATE_LABELS:
        pass
    else:
        raise Refuse("command is not an allowed shape")


def main() -> int:
    try:
        payload = json.load(sys.stdin)
        command = payload["tool_input"]["command"]
        cwd = payload.get("cwd") or os.getcwd()
        check(command, cwd)
    except Refuse as e:
        print(f"factory profile: {e}.\n{SHAPES}", file=sys.stderr)
        return 2
    except BaseException as e:  # fail closed
        print(f"factory profile: guard error, blocking ({e!r})", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
