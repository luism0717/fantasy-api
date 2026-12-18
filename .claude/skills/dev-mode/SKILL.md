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
1. Reversible work: don't ask. Decide, and append one line per decision (what, why) to a decision log in the reply or PR body.
2. Blockers: a missing API (`/file-api-gap`, then stop), ambiguous scope, two failed attempts at the same step, or a denied tool call. Comment on the issue with what is blocked and what you tried, apply the `needs-human` label if it exists, and exit. Never retry a denied call or work around it.
3. Never relax the finish condition (see above) or the checks to declare success. If it is not met, it is a blocker.
4. The reply ends with the decision log and the evidence: pasted command output for each check, not a claim that it passed.
5. Never merge, close an issue or PR, force-push, or push outside `chore/*`, `docs/*` and `factory/*` branches.
