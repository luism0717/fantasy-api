"""PreToolUse hook for the factory profile. Exit 0 = allow, exit 2 = block.

BEST-EFFORT GUARDRAIL on command text. New bypasses may exist. The real boundary is GitHub
branch protection plus a restricted token (#123); do not run the factory unattended without it.

Allowlist design: a Bash command with a git/gh command word (after removing quotes and
backslashes) is allowed only if it matches one of the exact shapes below. Any `$`, backtick,
backslash, glob character in a command word, or git/gh hidden in an assignment makes
every non-harmless segment suspect. Commands whose first words are all harmless
(ls, echo, grep, cat, pytest...) and that never mention a git/gh command word are left alone.
Fails closed: any error or bad input exits 2.

It cannot see git aliases or config, scripts that run git, git hooks, remote URLs,
`gh api`/`curl`, or reads like `cat .env`.
"""

import json
import os
import re
import subprocess
import sys

STATE_LABELS = {"triage", "needs-human", "planned", "building", "in-review", "stuck"}
GIT_WORD = re.compile(r"(git|gh)(-[\w.-]*)?", re.IGNORECASE)
SPECIAL_RAW = re.compile(r"[$`\\]")
SPECIAL_UNQUOTED = re.compile(r"[{}*?\[\]~]")
SEGMENT_OPERATORS = ";&|()<>\n\r"
WRAPPERS = {
    "env", "timeout", "xargs", "nice", "sudo", "bash", "sh", "zsh", "eval", "exec",
    "command", "nohup", "setsid", "stdbuf", "time", "watch", "busybox",
}  # fmt: skip
HARMLESS = {"cd", "ls", "echo", "grep", "rg", "cat", "head", "tail", "wc", "pytest"}
FORBIDDEN = re.compile(r"[\n\r;&|(){}`$<>\\]")
PATH = r"[A-Za-z0-9._/-]+"
REF = r"(?![-/~])[A-Za-z0-9._/~^@:%,-]+"
QUOTED = r"(?:\"[^\"]*\"|'[^'\n\r]*')"
BRANCH = r"factory/\d+(?:-[A-Za-z0-9][A-Za-z0-9-]*)?"
READ_ARG = (
    r"(?:--(?:stat|oneline|name-only|name-status|cached|staged|no-color|graph|short|porcelain)"
    r"|-s|-n \d+|-\d+|--format=[A-Za-z0-9%_:,.-]+"
    rf"|--(?:since|until)=(?:{QUOTED}|[A-Za-z0-9.-]+)|--|{REF})"
)
SECRET_PATH = re.compile(r"(^|[/:])\.env|(^|[/:])backend/data(/|$)|\.(pem|key)$")

READ_ONLY = re.compile(rf"git (?:status|diff|log|show)((?: {READ_ARG})*)")
REV_PARSE = re.compile(
    rf"git rev-parse(?: (?:--show-toplevel|--abbrev-ref|--short|--verify|--is-inside-work-tree|{REF}))*"
)
LS_FILES = re.compile(rf"git ls-files((?: {REF})*)")
SIMPLE_READS = re.compile(
    r"git branch --show-current|git fetch origin(?: main)?|gh (?:issue view|pr view|pr checks|pr diff) \d+"
)
SWITCH = re.compile(rf"git switch (?:-c )?{BRANCH}")
ADD = re.compile(rf"git add((?: (?![-/]){PATH})+)")
COMMIT = re.compile(rf"git commit -m {QUOTED}(?: -m {QUOTED}){{0,3}}")
PUSH = re.compile(rf"git push(?: --dry-run)? -u origin ({BRANCH})")
PR_ARG = re.compile(rf" (--draft|--base main|--title {QUOTED}|--body {QUOTED})")
ISSUE_COMMENT = re.compile(rf"gh issue comment \d+ --body {QUOTED}")
ISSUE_LABEL = re.compile(r"gh issue edit \d+ --(?:add|remove)-label ([a-z:-]+)")

QUOTED_ANY = re.compile(QUOTED)

SHAPES = """Allowed shapes (outside quotes none of ; & | ( ) { } ` $ < > \\ or newline, so no 2>&1;
inside double quotes newlines are fine, but no $, backtick or backslash):
  git status|diff|log|show [--stat|--oneline|--name-only|--name-status|--cached|-n N|--format=..|--since=..] [refs/relative paths]
  git rev-parse [--show-toplevel|--abbrev-ref|--short|--verify|<ref>]   git ls-files [paths]
  git branch --show-current    git fetch origin [main]
  gh issue view|pr view|pr checks|pr diff <n>
  git add <explicit file paths>             (on a factory/* branch; no dirs, ., .env*, backend/data, *.pem, *.key)
  git commit -m "<msg>" [-m "<msg>" ...]    (up to 4 -m, on a factory/* branch; no heredocs)
  git switch [-c] factory/<n>[-<slug>]
  git push [--dry-run] -u origin factory/<n>[-<slug>]   (must equal the current branch)
  gh pr create --draft [--base main] --title "<t>" --body "<b>"   (on a factory/* branch)
  gh issue comment <n> --body "<b>"
  gh issue edit <n> --add-label|--remove-label <state label>
Refused outright: git -c, --git-dir, --work-tree, GIT_* env, wrappers, compound commands, rebase/merge/reset/restore."""


class Refuse(Exception):
    pass


def check_quoted(text: str) -> str:
    if text[0] == '"' and re.search(r"[\r$`\\]", text):
        raise Refuse(
            "double-quoted strings may not contain $, backticks or backslashes"
        )
    return "Q"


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
    if not re.fullmatch(BRANCH, branch):
        raise Refuse(
            f"only allowed on branches named factory/<issue number>[-<slug>] (on {branch!r})"
        )
    return branch


def check_secret_free(token: str, cwd: str) -> None:
    """Refuse secret-looking paths, resolved against the repo root (cwd may be a subdirectory)."""
    root = os.path.realpath(
        subprocess.run(
            ["git", "-C", cwd, "rev-parse", "--show-toplevel"],
            capture_output=True,
            text=True,
            check=True,
        ).stdout.strip()
    )
    for candidate in {token, token.split(":", 1)[-1]}:
        rel = os.path.relpath(os.path.realpath(os.path.join(cwd, candidate)), root)
        if SECRET_PATH.search(candidate) or SECRET_PATH.search(rel):
            raise Refuse(
                "refusing secret-looking paths (.env*, backend/data, *.pem, *.key)"
            )
        if rel.startswith("..") and "/" in candidate and ":" not in candidate:
            raise Refuse("paths must stay inside the repository")


def check_read_args(args: str, cwd: str) -> None:
    for token in args.split():
        if not token.startswith("-"):
            check_secret_free(token, cwd)


def check_add(args: str, cwd: str) -> None:
    for path in args.split():
        parts = path.split("/")
        check_secret_free(path, cwd)
        if (
            ".." in parts
            or path.endswith("/")
            or path == "."
            or os.path.isdir(os.path.join(cwd, path))
        ):
            raise Refuse(
                "git add takes explicit file paths only (no directories, ., .., or secret-looking paths)"
            )


def check_pr_create(command: str, cwd: str) -> None:
    rest = command.removeprefix("gh pr create")
    names: list[str] = []
    while rest:
        m = PR_ARG.match(rest)
        if not m:
            raise Refuse("unexpected gh pr create argument")
        names.append(m.group(1).split(" ")[0])
        rest = rest[m.end() :]
    required = {"--draft", "--title", "--body"}
    if len(names) != len(set(names)) or not required <= set(names) <= required | {
        "--base"
    }:
        raise Refuse(
            "gh pr create needs --draft, --title, --body once each (and optionally --base main)"
        )
    require_factory_branch(cwd)


def is_git_word(word: str) -> bool:
    return bool(GIT_WORD.fullmatch(os.path.basename(word)))


def split_segments(command: str) -> list[str]:
    """Split on shell operators outside quotes; quotes stay in the segments."""
    segments, current, quote = [], [], ""
    for ch in command:
        if quote:
            if ch == quote:
                quote = ""
        elif ch in "\"'":
            quote = ch
        elif ch in SEGMENT_OPERATORS:
            segments.append("".join(current))
            current = []
            continue
        current.append(ch)
    segments.append("".join(current))
    if quote or "\\" in command:  # cannot split reliably: treat the whole command as one suspect segment
        return ["env " + command]
    return segments


def is_suspect(segment: str) -> bool:
    words = re.sub(r"[\\\"']", "", segment).split()
    while words and (m := re.fullmatch(r"\w+=(\S*)", words[0])):
        if is_git_word(m.group(1)):
            return True
        words.pop(0)
    if not words or os.path.basename(words[0]) in HARMLESS:
        return False
    names = [os.path.basename(w) for w in words]
    return bool(
        any(is_git_word(w) for w in words)
        or SPECIAL_RAW.search(segment)
        or SPECIAL_UNQUOTED.search(QUOTED_ANY.sub("Q", segment))
        or WRAPPERS & set(names)
        or "-exec" in words
        or ("-c" in words and any(n.startswith("python") for n in names))
    )


def mentions_git(command: str) -> bool:
    """True if some non-harmless segment could run git/gh in a way the guard cannot parse."""
    return any(is_suspect(segment) for segment in split_segments(command))


def check(command: str, cwd: str) -> None:
    if not mentions_git(command):
        return
    command = command.strip()
    unquoted = QUOTED_ANY.sub(lambda m: check_quoted(m.group()), command)
    if FORBIDDEN.search(unquoted):
        raise Refuse("git/gh commands must be a single plain line")
    if command.startswith("gh pr create"):
        check_pr_create(command, cwd)
    elif m := (READ_ONLY.fullmatch(command) or LS_FILES.fullmatch(command)):
        check_read_args(m.group(1), cwd)
    elif (
        REV_PARSE.fullmatch(command)
        or SIMPLE_READS.fullmatch(command)
        or SWITCH.fullmatch(command)
    ):
        pass
    elif m := ADD.fullmatch(command):
        check_add(m.group(1), cwd)
        require_factory_branch(cwd)
    elif COMMIT.fullmatch(command):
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
