"""PreToolUse hook for the factory profile. Exit 0 = allow, exit 2 = block.

Fails closed: any error, bad input, or command it cannot prove safe blocks.
Limits: it parses command text. It cannot see inside scripts, aliases, git hooks,
git config (push.default, remote.*.push), or commands built at runtime.
"""

import json
import os
import re
import shlex
import subprocess
import sys

OPERATORS = {"&&", "||", ";", ";;", "|", "&", "(", ")"}
BRANCH_CHANGERS = {
    "checkout", "switch", "branch", "reset", "rebase", "merge", "cherry-pick",
    "worktree", "stash", "pull", "symbolic-ref", "update-ref", "revert", "am",
}  # fmt: skip
WRAPPERS = {
    "bash",
    "sh",
    "zsh",
    "eval",
    "xargs",
    "env",
    "sudo",
    "command",
    "nohup",
    "time",
    "exec",
    "cd",
    "pushd",
}
PUSH_VALUE_OPTS = {"-o", "--push-option", "--repo", "--receive-pack", "--exec"}
PUSH_BANNED = {
    "--all",
    "--mirror",
    "--delete",
    "-d",
    "--prune",
    "--force",
    "-f",
    "--force-with-lease",
    "--force-if-includes",
}
GIT_VALUE_OPTS = {"-C", "-c", "--git-dir", "--work-tree", "--namespace", "--exec-path"}


class Refuse(Exception):
    pass


def split_segments(command: str) -> list[list[str]]:
    lex = shlex.shlex(command, posix=True, punctuation_chars=True)
    lex.whitespace_split = True
    segments: list[list[str]] = [[]]
    for tok in lex:
        if tok in OPERATORS or set(tok) <= set("&|;()"):
            segments.append([])
        else:
            segments[-1].append(tok)
    return [s for s in segments if s]


def branch_in(directory: str) -> str:
    out = subprocess.run(
        ["git", "-C", directory, "branch", "--show-current"],
        capture_output=True,
        text=True,
        check=True,
    )
    return out.stdout.strip()


def parse_git(tokens: list[str]) -> tuple[str, list[str], str | None] | None:
    """Return (subcommand, args, -C dir) if tokens run git, else None."""
    i = 0
    while i < len(tokens) and re.fullmatch(r"\w+=.*", tokens[i]):
        i += 1
    if i >= len(tokens) or os.path.basename(tokens[i]) != "git":
        return None
    i += 1
    directory = None
    while i < len(tokens) and tokens[i].startswith("-"):
        opt = tokens[i]
        if opt == "-C":
            directory = tokens[i + 1]
            i += 2
        elif opt in GIT_VALUE_OPTS:
            i += 2
        else:
            i += 1
    if i >= len(tokens):
        return ("", [], directory)
    return (tokens[i], tokens[i + 1 :], directory)


def check_push(args: list[str]) -> None:
    positionals: list[str] = []
    i = 0
    while i < len(args):
        a = args[i]
        if a in PUSH_BANNED or a.startswith(("--force", "--delete", "--repo=")):
            raise Refuse(f"git push option {a} is not allowed")
        if re.fullmatch(r"-[a-zA-Z]*[fd][a-zA-Z]*", a) and not a.startswith("--"):
            raise Refuse(f"git push option {a} is not allowed")
        if a in PUSH_VALUE_OPTS:
            i += 2
            continue
        if a.startswith("-"):
            i += 1
            continue
        positionals.append(a)
        i += 1
    if len(positionals) < 2:
        raise Refuse("git push needs an explicit remote and factory/* refspec")
    for spec in positionals[1:]:
        if spec.startswith("+"):
            raise Refuse(f"forced refspec {spec}")
        src, sep, dst = spec.partition(":")
        if sep and (not src or not dst):
            raise Refuse(f"delete or empty refspec {spec}")
        dst = dst if sep else src
        if dst == "HEAD":
            continue
        dst = dst.removeprefix("refs/heads/")
        if not dst.startswith("factory/") or ".." in dst:
            raise Refuse(f"push target {dst!r} is not under factory/")


def check(command: str, cwd: str) -> None:
    risky = re.search(r"\bgit\b[\s\S]*\b(commit|push)\b", command) or re.search(
        r"\bgh\b[\s\S]*\bpr\s+create\b", command
    )
    if not risky:
        return
    if re.search(r"\$\(|`|<\(|\\\n", command):
        raise Refuse("command substitution around git/gh is not provable")
    segments = split_segments(command)
    guarded = False
    changes_branch = False
    for seg in segments:
        git = parse_git(seg)
        if git is None:
            exe = next((t for t in seg if not re.fullmatch(r"\w+=.*", t)), "")
            name = os.path.basename(exe)
            if name in WRAPPERS and re.search(r"\b(git|gh)\b", " ".join(seg)):
                raise Refuse(f"wrapper {name!r} hides git/gh from the guard")
            if name == "cd" or name == "pushd":
                changes_branch = True
            if (
                name == "gh"
                and ["pr", "create"] in [seg[k : k + 2] for k in range(len(seg))]
                and not {"--draft", "-d"} & set(seg)
            ):
                raise Refuse("gh pr create requires --draft")
            continue
        sub, args, directory = git
        if sub in BRANCH_CHANGERS:
            changes_branch = True
        if sub in ("commit", "push"):
            guarded = True
            target_dir = os.path.join(cwd, directory) if directory else cwd
            branch = branch_in(target_dir)
            if not branch.startswith("factory/"):
                raise Refuse(f"git {sub} only on factory/* branches (on {branch!r})")
            if sub == "push":
                check_push(args)
    if guarded and changes_branch and len(segments) > 1:
        raise Refuse(
            "command changes branch or directory alongside commit/push; run them separately"
        )


def main() -> int:
    try:
        payload = json.load(sys.stdin)
        command = payload["tool_input"]["command"]
        cwd = payload.get("cwd") or os.getcwd()
        check(command, cwd)
    except Refuse as e:
        print(f"factory profile: {e}", file=sys.stderr)
        return 2
    except BaseException as e:  # fail closed
        print(f"factory profile: guard error, blocking ({e!r})", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
