---
name: dev-mode
description: Run a task end to end (plan, build, check, review). Use to start any non-trivial bug, feature, refactor or screen.
argument-hint: "<task or issue #>"
---
You lead: plan, build, verify. Pick one playbook, say which in one line, and track its steps as todos. Do the work inline; spawn a subagent only for a search too big for a few greps.

**Finish condition:** the issue's `### Acceptance` checklist for features, `### Output` for spikes, otherwise `### Done means`; the issue body when it has none.

**Bug**
1. Read the issue and note its finish condition. Reproduce it (a failing test, or `/verify-running-app` for API/UI) and keep the output.
2. Find the cause with runtime evidence (test output, a log line, a query result), not greps alone. Name the root cause before editing. A change that "might help" without evidence does not ship; revert what the evidence refutes.
3. Land the failing test, then fix it once in the shared code, then `/run-ci-checks`.
4. Reply with the failing-then-passing output.

**Feature** (route: `/add-endpoint`; screen: `/add-screen`; model change: `/make-migration`)
1. Read the issue and note its finish condition, then the nearest existing code. List everything the change must reach.
2. Frontend needs an API that is missing: `/file-api-gap` and stop.
3. Build in small steps, test each with the behavior test it needs.
4. `/run-ci-checks`; `/verify-running-app` if it touches API, auth or a screen.

**Refactor**
1. Read the issue and note its finish condition. Pin behavior: `/run-ci-checks` must be green, and if the area has thin tests, write one that captures current behavior before moving anything.
2. Change in behavior-free steps; grep every caller, migrate them all and delete the old code in the same change (no shims).
3. `/run-ci-checks` again.

**Every playbook ends**
1. `/simplify` (touch only the diff; keep `shortcut:` and `noqa` comments), then `/update-docs`.
2. `/code-review high`; fix what it finds. It does not check that `models.py` changes have a migration or that new behavior and error paths have tests: confirm both yourself.
3. `/run-ci-checks` last, so the docs edits and review fixes are checked too.
4. Reply: what changed and why, how it was verified, what was skipped or unverified, open decisions.

**PR title and description** (only when asked; give them in a fenced `md` block, short and simple)
- Title: imperative, under ~60 chars, ending with the issue number, e.g. `Add brackets and week breakdown to results screen (#85)`.
- Body: fill in `.github/PULL_REQUEST_TEMPLATE.md`, copying the issue's `### Acceptance` checklist (or its Done means, or Output for spikes) into `## Acceptance` and ticking it. Strip the HTML comments, and delete the `Closes #` line when there is no issue.

**Autonomous mode** (headless run, no human present; applies on top of the playbooks)
1. Authorized only when the human started the run in autonomous mode under the factory profile: then commit, push and open a DRAFT PR whose body carries the decision log (`## Decisions`) and the pasted output of each `/run-ci-checks` step in `## Testing`, not "tests pass". Pass the body as one `--body "..."` argument with real newlines and no backticks, `$` or backslashes (the guard refuses them; write file names as plain text, and strip the backticks from the template). Never otherwise.
2. Reversible how-to choices: don't ask. Decide, and add one row each to the PR `## Decisions` table: `| time | decision | reason | evidence | result |` (evidence = file, test or command output; result = what happened). The PR body is the log; a reviewer should audit it without the transcript.
3. Blockers, never decisions: ambiguity in what the task is, files beyond what the task needs, new dependencies, skill or CLAUDE.md changes, a missing API, two failed attempts at the same step, a denied tool call. Run `gh issue comment N --body ...` saying what is blocked and what you tried; `gh issue edit N --add-label stuck` (remove `building`); exit. A missing API is reported in that comment (no `gh issue create`); the human files the gap. Never retry a denied call or work around it.
4. Never relax the finish condition (see above) or the checks to declare success; unmet means blocker.
5. Reply: the normal "Every playbook ends" step 4 reply first (including skipped or unverified items and risks), then the decision log and pasted output of each check (the same content as the PR body).
6. Never merge, close an issue or PR, force-push, or push outside `factory/*` branches.
