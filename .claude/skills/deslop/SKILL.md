---
name: deslop
description: Strip filler from the current diff (restating comments, dead code, speculative layers). Use before review or commit.
---
Scope: `git diff main` plus untracked files. Touch only lines the diff added or changed.

Remove:
1. Comments that restate the code; keep ones that explain why, `shortcut:` notes and `noqa` reasons.
2. Unused imports, params, variables and functions the change introduced.
3. Wrappers with one caller, options nobody sets, abstractions for a second use that does not exist.
4. Guards, retries or `try/except` for states that cannot happen. Keep validation at trust boundaries, data-loss handling and security checks.
5. Docstrings on new private helpers that repeat their signature.

Then run `/run-ci-checks`; a removal that breaks a test was not slop, so restore it. Report what was removed in one line each, and anything you kept that looked like slop and why. Do not commit.
