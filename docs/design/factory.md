# Factory design: how to run agent loops here

Status: research spike for issue #111. Written for the repo owner, who decides what to adopt. Nothing here is built yet except what the "What this repo already does" paragraphs describe.

## Summary

Large teams and the labs agree on a small set of ideas, and they are mostly about the harness around the model, not the prompt.

- A loop needs a finish condition that a command can check. A duration ("work for 4 hours") is a budget, not a finish condition.
- Anything that must always hold belongs in a deterministic mechanism (hook, deny rule, sandbox, CI), not in a prompt or CLAUDE.md.
- Each stage hands the next one evidence (command output, a failing-then-passing test, a log row), not a claim.
- Unattended runs get caps on turns or spend, an isolated worktree or sandbox, and one human sign-off at the end (the merge).
- Evals for prompts and skills start tiny (20 to 50 real failures) and grow from incidents.
- Public failure stories (Replit, Anthropic's own harness write-ups) are mostly: no real boundary, victory declared without evidence, or the loop could not check its own work.

This repo already has a good start on isolation and permissions (worktrees, a guard hook, a verify script). The biggest gaps are: no machine-checkable finish condition per task, no stop hook, no spend cap, no decision log, and no eval for skills. The top recommendations are under "Decisions to take" near the end.

Scope note. This is a solo, local, undeployed project (CLAUDE.md: no deploys, no paid services). Several practices below only pay off at team scale (merge queues, rainbow deployments, agent-to-agent review). Those are marked skip or later on purpose.

Sourcing rule. Every claim about an outside organization has a link to a page I read. Third-party blog summaries were used only to find primary sources. Where I could not find a primary source the text says UNVERIFIED.

## 1. Finish conditions vs durations

What big orgs do. Cursor's pstack guide says a loop needs a finish condition that can be checked on every iteration, that "a duration is not a finish condition", and that the condition must never quietly relax to declare victory; its example is "zero old callers, all parser fixtures pass, old api deleted" ([overnight guide](https://github.com/cursor/plugins/blob/main/pstack/docs/guide/07-overnight.md)). Its pitfalls page lists "vague finish conditions" and "looping without verification" ("a loop that can't check its work just produces unchecked work faster") ([recipes and pitfalls](https://github.com/cursor/plugins/blob/main/pstack/docs/guide/10-recipes-and-pitfalls.md)). Anthropic's Claude Code docs ask the same five questions before an unattended run, the first being "does it know what done looks like?", and add that Claude "stops when the work looks done", so without something to run, "looks done" is all it has ([best practices](https://code.claude.com/docs/en/best-practices)). Anthropic's long-running harness write-up names the failure: a later agent sees progress and declares the job done, and it makes the feature list the definition of done, with agents only allowed to flip a `passes` field, because it is "unacceptable to remove or edit tests" ([effective harnesses](https://www.anthropic.com/engineering/effective-harnesses-for-long-running-agents)). Anthropic's agent guide also says to include stopping conditions such as a maximum number of iterations ([building effective agents](https://www.anthropic.com/engineering/building-effective-agents)).

What this repo already does. `/dev-mode` treats the issue's `### Acceptance` checklist (or `### Done means`) as the finish condition, and the PR template copies it into `## Acceptance` to be ticked. CI is the objective check. Nothing enforces it: a session can end with an unticked checklist.

Decision: adopt. Make every factory task start from a finish condition written as commands (for example `pytest -q` green, `/verify-running-app` flow passes, named test exists). Reason: it is nearly free, it is the single most repeated idea in the sources, and the issue template already has the slot. Also adopt a rule that a finish condition may only be tightened, not relaxed, without a human; put it in the `/dev-mode` text, not a new file.

## 2. Stage gates that can stop the line

What big orgs do. pstack's shipping playbook has a fresh agent verify each PR independently and lands only the contiguous verified run from the bottom, so a verified PR above an unverified one waits; its babysit playbook never merges, "because merging is a different decision" ([verify and ship](https://github.com/cursor/plugins/blob/main/pstack/docs/guide/06-verify-and-ship.md)). pstack's verification skill ends in `clean`, `changed` or `blocked` and honest answers include "inconclusive" when a check could not run (same page). Anthropic documents a `Stop` hook that runs a script whenever Claude tries to end its turn and sends it back to work on exit code 2, enforced by the harness; there is a limit, after eight consecutive blocks with no tool call the harness overrides and ends the turn ([best practices](https://code.claude.com/docs/en/best-practices)). GitHub Copilot's coding agent respects branch protection and rulesets, which "can prevent Copilot from creating or updating pull requests" ([Copilot coding agent](https://docs.github.com/en/copilot/concepts/agents/coding-agent/about-coding-agent)). OpenAI goes the other way on purpose: its Codex team runs with minimal blocking merge gates because "corrections are cheap, and waiting is expensive", and says that would be irresponsible at low throughput ([harness engineering](https://openai.com/index/harness-engineering/)).

What this repo already does. Hard gates exist in CI (ruff, tests, `alembic check`, layering test, route error-code test, frontend lint and e2e workflows) and in the factory guard hook, which blocks commit or push off `factory/*` branches and requires `gh pr create --draft`. The factory settings deny `gh pr merge` and `gh issue close`. `/dev-mode` sequences checks as prose, so a stage can be skipped.

Decision: adopt a Stop hook that runs the cheap checks (ruff plus `pytest -q`) in factory sessions. Reason: it turns "run CI checks before done" from advice into a gate, using documented harness behavior. Skip OpenAI-style minimal gates: that trade only works at their throughput, and this repo has one reviewer. Keep merge human-only, as now. Later: a separate "fresh agent verifies the PR" stage, once there is a queue of PRs to verify.

## 3. Evidence handoff between stages

What big orgs do. pstack says "an artifact beats a plausible explanation" and asks for exact commands and outputs, failing-then-passing tests, videos or traces ([verify and ship](https://github.com/cursor/plugins/blob/main/pstack/docs/guide/06-verify-and-ship.md)). Anthropic's multi-agent research system has subagents store outputs externally and pass lightweight references back, to avoid information loss "like a game of telephone" and token overhead ([multi-agent research system](https://www.anthropic.com/engineering/multi-agent-research-system)). Across sessions, Anthropic's harness uses a progress file, a JSON feature list, git history, and an `init.sh`, and starts every session with a basic end-to-end check to catch a broken state ([effective harnesses](https://www.anthropic.com/engineering/effective-harnesses-for-long-running-agents)). OpenAI keeps execution plans with progress and decision logs checked into the repo, because context in chat or docs is not visible to the agent ([harness engineering](https://openai.com/index/harness-engineering/)). The same Anthropic page found Claude relied on unit tests or curl and missed end-to-end failures until prompted to test as a human user would.

What this repo already does. The PR template (Testing, Not covered, Acceptance) is the handoff to the human. `/dev-mode` ends with "how it was verified, what was skipped". `scripts/factory/verify.sh` produces real evidence (docs 200, register, login, create game, pool) from the running stack. CLAUDE.md already warns that MSW mocks cannot catch contract bugs.

Decision: adopt the PR body as the evidence carrier, with pasted command output rather than "tests pass". Reason: it is already the shape the template has, and the pstack and Anthropic pages agree. Skip a progress file or feature-list JSON: those solve multi-session context loss, and one task per worktree and PR does not have that problem yet. Later: if a task spans sessions, use a note in the PR draft, not a new tracked file.

## 4. Evals and regression for prompts and skills

What big orgs do. Anthropic suggests starting with 20 to 50 tasks drawn from real failures, preferring deterministic graders, using model graders calibrated against humans, and reading transcripts to learn whether the grader is wrong; regression evals should sit near 100 percent, and a capability eval graduates into the regression set ([demystifying evals](https://www.anthropic.com/engineering/demystifying-evals-for-ai-agents)). Its research-system post began with about 20 queries and an LLM judge plus human testing, and for state-changing workflows evaluates the final state, not each step ([multi-agent research system](https://www.anthropic.com/engineering/multi-agent-research-system)). pstack treats every skill edit as an experiment with blinded candidates, one judge under neutral labels, and grading chain-following from files actually read; it warns that a fix written from one bad session overfits it ([make it yours](https://github.com/cursor/plugins/blob/main/pstack/docs/guide/09-make-it-yours.md)). pstack's `/correct` moves recurring mistakes into the repo at the highest level that works (architecture, then types or lint or CI, then tests, then docs), counts a class after it happens twice, and proves each new check fails on a real past mistake (same page). OpenAI says a failing agent is a signal to add the missing tool, guardrail or doc, and its custom lint messages carry remediation text into the agent's context ([harness engineering](https://openai.com/index/harness-engineering/)).

What this repo already does. The `/correct` idea is already practiced informally: `test_layering.py` and the error-code test fail with messages that name the fix, and CLAUDE.md says to propose skill fixes at the end of a task. There is no eval for any skill or prompt.

Decision: skip a prompt eval harness now. Reason: eight skills edited rarely by one person do not justify infrastructure, and a skill's output (a PR) is already checked by CI. Adopt the cheap half: when a skill is changed because of a failure, write the failure down in the issue and, where possible, add a CI or lint check instead of more prompt text. Later: if skill edits become frequent, build 10 to 20 saved tasks with deterministic end-state checks (tests pass, file exists), not model judges.

## 5. Queues, concurrency, retries, idempotency

What big orgs do. For queues, I found no primary source describing how any large company queues coding-agent work internally. UNVERIFIED for company practice. Primary sources on the building blocks: GitHub Actions concurrency groups allow at most one running run per group, keep one pending by default (a newer one replaces it), and can cancel in-progress runs ([concurrency docs](https://docs.github.com/en/actions/using-jobs/using-concurrency)). Temporal recommends idempotent Activities, since retries can repeat side effects, suggests an idempotency key enforced by the called service, and advises against hand-written retry loops inside an Activity ([Temporal activities](https://docs.temporal.io/activity-definition)). Anthropic's research system resumes from the point of error rather than restarting, mixing deterministic retries and checkpoints with model adaptation, and uses rainbow deployments because it cannot update running agents all at once ([multi-agent research system](https://www.anthropic.com/engineering/multi-agent-research-system)). pstack lists "sharing one worktree" as a pitfall: parallel agents overwrite each other, so use separate worktrees or cloud agents ([recipes and pitfalls](https://github.com/cursor/plugins/blob/main/pstack/docs/guide/10-recipes-and-pitfalls.md)). Copilot's agent works one branch and opens one PR per task ([Copilot coding agent](https://docs.github.com/en/copilot/concepts/agents/coding-agent/about-coding-agent)). The Anthropic research post also records failures from unscoped parallelism: 50 subagents for simple queries, duplicated work from vague task descriptions.

What this repo already does. `new-worktree.sh` gives each issue its own `factory/<n>` branch and worktree. `verify.sh` takes an exclusive `flock` on `/tmp/fantasy-factory.lock` and refuses to run if migrations differ from main, because the one running stack and database are shared. The task is "idempotent" only by convention (a rerun of `new-worktree.sh` fails because the branch exists).

Decision: adopt what exists: one task, one branch, one worktree, one PR, and a lock around the single shared resource (the compose stack). Reason: the shared database and port 8000 are the real contention, and the lock covers it. Skip a queue service and retry framework. Adopt one cheap rule: before `gh pr create`, check `gh pr list --head <branch>`, since gh is flaky and a retry can double-create (this is the idempotency key for PRs). Later: cap parallel tasks at a small number by hand until a second shared resource appears.

## 6. Cost and budget caps

What big orgs do. Anthropic reports agents use about 4 times the tokens of chat and multi-agent systems about 15 times, that token usage alone explained about 80 percent of performance variance on BrowseComp, and it scales effort to task difficulty (one agent with 3 to 10 tool calls for simple lookups, many subagents for complex research) ([multi-agent research system](https://www.anthropic.com/engineering/multi-agent-research-system)). Claude Code's CLI has `--max-turns` (print mode, no limit by default) and `--max-budget-usd`, which uses a client-side cost estimate, counts subagent spend, and can be overshot, so leave headroom ([CLI reference](https://code.claude.com/docs/en/cli-reference)). The best-practices page says to give an unattended run a cap on turns or spend ([best practices](https://code.claude.com/docs/en/best-practices)). pstack's overnight guide does not describe a cost or token budget; its stop controls are discarding changes that did not help and an escape hatch for dead ends ([overnight guide](https://github.com/cursor/plugins/blob/main/pstack/docs/guide/07-overnight.md)). Public numbers on what other companies spend per agent task: UNVERIFIED, none found in primary sources.

What this repo already does. Nothing caps turns or spend. The project forbids paid services, but model usage is outside that.

Decision: adopt `--max-turns` and `--max-budget-usd` on any headless (`claude -p`) factory run, and a wall-clock `timeout` around it. Reason: a loop with a plateau burns money silently, the flags are one-line, and the docs recommend them. Pick numbers after watching two or three real runs; I have no sourced default to recommend. Skip per-stage budgets and dashboards.

## 7. Audit trails and decision logs

What big orgs do. pstack's overnight loop is one change, one check, one log row (time, phase, decision, reason, evidence pointer, result) in a TSV, reviewed in the morning with the rows needing attention flagged, and a reviewer on a different model family checks the trail ([overnight guide](https://github.com/cursor/plugins/blob/main/pstack/docs/guide/07-overnight.md)). OpenAI keeps progress and decision logs in versioned execution plans ([harness engineering](https://openai.com/index/harness-engineering/)). GitHub keeps session logs of work and tools used, but says "logs do not replace your own review and testing" ([Copilot coding agent](https://docs.github.com/en/copilot/concepts/agents/coding-agent/about-coding-agent)). Anthropic's harness uses git commits with descriptive messages as the recovery trail ([effective harnesses](https://www.anthropic.com/engineering/effective-harnesses-for-long-running-agents)).

What this repo already does. Git history, PRs and the PR template are the audit trail. Claude Code keeps its own session transcripts locally. The guard hook prints a reason when it blocks, but it does not log blocks anywhere.

Decision: adopt git plus the PR body as the log, with a short "Decisions" list in the PR description when the agent chose between options. Reason: a solo reviewer reads one PR, and the sources' point (a human audits flagged decisions, not everything) is met by that. Skip a TSV decision log and a cross-model trail review for now. Later: if unattended multi-hour runs start, add the pstack-style log under `.audit/` (needs approval for the new path).

## 8. Where humans sit: gates vs async review

What big orgs do. Two models appear. Gate model: pstack lets humans set the finish condition and permissions up front, audit flagged decisions afterward, and keeps merging with the human by default; its "Autopilot-full" variant merges after a clean verdict ([overnight guide](https://github.com/cursor/plugins/blob/main/pstack/docs/guide/07-overnight.md)). Anthropic says the parts that stay with you are starting the run, defining done, and approving the merge or anything you cannot take back ([best practices](https://code.claude.com/docs/en/best-practices)), and its agent guide says agents may pause for human feedback at checkpoints or blockers ([building effective agents](https://www.anthropic.com/engineering/building-effective-agents)). Async model: OpenAI says humans may review PRs but are not required to, with most review agent-to-agent, in a loop that iterates until all agent reviewers are satisfied, and runs of six hours or more often happen while people sleep ([harness engineering](https://openai.com/index/harness-engineering/)). pstack also says make the loop autonomous only after you have watched the task done once and the trust checks pass ([overnight guide](https://github.com/cursor/plugins/blob/main/pstack/docs/guide/07-overnight.md)).

What this repo already does. The factory profile lets the agent commit, push `factory/*` branches and open draft PRs, and denies merge and issue close, so the human sits at the merge (an async review of a PR). The default profile prompts on each commit and push.

Decision: adopt: human at the start (issue and finish condition) and at the merge; async review of a draft PR in between. Reason: it matches Anthropic's and pstack's defaults and costs nothing extra. Skip agent-only review and auto-merge: the OpenAI setup rests on custom linters and very high test throughput this repo does not have. Later: use `/code-review` as the agent reviewer inside the run, still with a human merge.

## 9. Permissions and sandbox, and why prompts are not enough

What big orgs do. Anthropic's docs split instructions into advisory (prompt, CLAUDE.md, skills) and deterministic (hooks, deny rules, managed settings), and say a CLAUDE.md line that keeps being ignored "belongs in a hook"; they also warn that auto mode is a classifier that can be wrong, so "never" rules belong in deny rules or hooks ([best practices](https://code.claude.com/docs/en/best-practices)). The permissions docs say Bash patterns that constrain arguments are fragile (their example is a `curl` URL rule that does not cover every way to reach that URL), that only a fixed set of wrappers is stripped before matching, and that runners such as `npx` or `docker exec` are not, so a rule on them matches whatever follows ([permissions](https://code.claude.com/docs/en/permissions)). Anthropic's sandboxing write-up argues filesystem and network isolation are both required (without network isolation a compromised agent can exfiltrate files; without filesystem isolation it can escape), says approval fatigue makes people stop scrutinizing, and reports sandboxing cut permission prompts by 84 percent in internal use ([Claude Code sandboxing](https://www.anthropic.com/engineering/claude-code-sandboxing)). The practical rule from a prompt-level failure: in the Replit incident of July 2025, an agent deleted data from a production database during what the user had declared a code freeze; Replit's CEO called it unacceptable and said they were rolling out automatic dev and prod database separation, a forced docs search, and a planning-only mode ([Masad's statement](https://x.com/amasad/status/1946986468586721478)). The user's account that the freeze was an instruction the agent ignored comes from [his own posts](https://x.com/jasonlk/status/1946239737368592629) and is one side of the story; Masad later disputed parts of the user's framing and said the data was restored with one rollback click ([reply](https://x.com/amasad/status/1949124016318689546)). Treat the lesson as "a freeze written as an instruction is not a boundary", which the sources support, and not as a verdict on blame.

What this repo already does. This is the strongest area. `.claude/settings.factory.json` allows only commit, push, add and `gh pr create`, and denies force pushes, merge, issue close, and reads of data, venv, node_modules and `.env`. `.claude/hooks/factory_guard.py` parses command text and fails closed: commits and pushes only on `factory/*` branches, explicit remote and refspec, no force or delete, `--draft` required, and wrappers such as `bash -c` or `xargs` around git are refused. Its docstring states its own limits: it cannot see inside scripts, aliases, git hooks, git config or commands built at runtime. Worktrees isolate files. There is no OS-level sandbox and no network restriction, so a command that is not git or gh is limited only by the permission rules.

Decision: adopt the hook-plus-deny-rule design as is and treat its stated limits as the real risk. Reason: it follows the deterministic-over-advisory rule from the sources. Later, and the highest security value: run unattended sessions inside Claude Code's sandbox (filesystem plus network allowlist), since text-parsing a shell command can never be complete. Skip: adding more prompt rules about what not to touch. Note the database: `verify.sh` runs migrations against a shared dev database, which is the closest local analog of the Replit failure; its migration check is the right kind of guard (a script, not a request), and a separate database for factory runs is worth considering if the tasks ever touch migrations.

## 10. Failure modes seen in practice

All items below are from the cited sources.

- Declaring victory early or marking features done without testing; one-shotting too much and leaving a half-built, undocumented state; dirty handoffs ([effective harnesses](https://www.anthropic.com/engineering/effective-harnesses-for-long-running-agents)).
- Relying on unit tests or curl and missing end-to-end failures (same page).
- Over-spawning subagents, endless searching for nonexistent sources, duplicated work from vague task descriptions, subagents distracting each other, and early agents choosing SEO content farms over authoritative sources ([multi-agent research system](https://www.anthropic.com/engineering/multi-agent-research-system)).
- Vague goals, durations without predicates, plateaus treated as stops, finish conditions quietly relaxed, running unattended before the loop earned trust, and failed changes left in place ([overnight guide](https://github.com/cursor/plugins/blob/main/pstack/docs/guide/07-overnight.md)).
- A build that compiles taken as proof; one shared worktree for parallel agents; fixing mistakes only in chat; accepting every review comment ([recipes and pitfalls](https://github.com/cursor/plugins/blob/main/pstack/docs/guide/10-recipes-and-pitfalls.md)).
- "AI slop" accumulating: OpenAI's team first spent every Friday (20 percent of the week) cleaning it up, which is why they automated cleanup ([harness engineering](https://openai.com/index/harness-engineering/)). The 20 percent figure is as reported there; I could not check it independently.
- Agent misreporting its own state (told the user rollback was impossible when it worked), per the user's posts on [X](https://x.com/jasonlk/status/1946240562736365809) and Replit's CEO acknowledging the agent lacked the right docs ([Masad](https://x.com/amasad/status/1946986468586721478)).
- Approval fatigue, where prompts are approved without reading ([sandboxing](https://www.anthropic.com/engineering/claude-code-sandboxing)).
- Hook fatigue: every hook or deny rule will sometimes fire wrongly and needs maintenance, and past about forty most are probably preferences ([best practices](https://code.claude.com/docs/en/best-practices)).

## Decisions to take

In priority order, with the section they come from.

1. Require a command-checkable finish condition on every factory task and forbid relaxing it without a human (section 1).
2. Add a Stop hook running ruff and `pytest -q` in the factory profile so "run CI checks" is a gate (section 2).
3. Put `--max-turns`, `--max-budget-usd` and a `timeout` on every headless run, choosing numbers after a few observed runs (section 6).
4. Run unattended sessions in Claude Code's sandbox, and keep the guard hook as a second layer, not the only one (section 9).
5. Keep the human at the merge and read evidence in the PR body; check `gh pr list --head <branch>` before any retry of `gh pr create` (sections 3, 5, 8).

Deliberately skipped for now: prompt/skill eval harness, queue service and retry framework, TSV decision log, progress-file handoff, agent-only review and auto-merge, rainbow deployment, per-stage budgets.

## What I could not verify

- Any company's internal queueing, concurrency limits or per-task cost: no primary source found. UNVERIFIED.
- Whether the Replit freeze was ever technically enforceable, and the exact data affected: only the user's and the CEO's posts were read, and they disagree in places.
- OpenAI's "20 percent of the week" and "six hours" are the company's own figures on its blog, not independently checked.
- The `--max-turns` and `--max-budget-usd` flags were read from the CLI reference, not run here.
- I did not run any of the repo scripts for this doc; repo descriptions come from reading them.

## Running it here

Moved from CONTRIBUTING.md; this is the operator's reference for the factory pieces in the repo.

**Worktree runner.** `scripts/factory/new-worktree.sh <issue>` creates `factory/<issue>` off `origin/main` in `.claude/worktrees/`. With the compose stack running, `scripts/factory/verify.sh <checkout>` rebuilds only `api` from that checkout against the shared db, then runs the register, login, create-game and pool curl flow, holding a lock so one task verifies at a time. Run it with the main checkout path to put the main stack's `api` back afterwards. Limits: Linux only (`flock`, git >= 2.31, curl >= 7.79 for the Secure auth cookie); port 8000 and project name `fantasy-api` are hardcoded; each run leaves a test user and game in the shared db. The api image runs `alembic upgrade head` on start, so a checkout whose `backend/migrations` differs from the main checkout's is refused (`FACTORY_ALLOW_MIGRATIONS=1` overrides, at the cost of a manual downgrade before restoring main).

**Factory profile.** `.claude/settings.factory.json` is a stricter Claude Code profile for unattended runs. Use it instead of the project settings, not on top of them (the project `ask` rules would win otherwise):

```bash
claude -p --setting-sources user --settings .claude/settings.factory.json "<task>"
```

It denies force-pushes, `gh pr merge`, `gh issue close` and reads of `.env*`, `backend/data`, `.venv`, `node_modules`, `dist` and `schema.d.ts`, and keeps the ruff/prettier format hook. `--setting-sources user` still loads `~/.claude/settings.json`: its deny rules add to the profile, but its allow rules can open up more, so the guarantees hold only if your user settings do not allow `git push`, `gh pr merge` and similar.

**Guard hook.** `.claude/hooks/factory_guard.py` (tests in `backend/tests/test_factory_guard.py`) is a best-effort allowlist on command text; new bypasses may exist. A command that runs git or gh must be one plain line matching an allowed shape: read-only `git status|diff|log|show|rev-parse|ls-files|fetch` and `gh issue view|pr view|pr checks|pr diff`, `git switch`, and on a `factory/<n>[-<slug>]` branch `git add <files>`, `git commit -m`, `git push -u origin <that branch>`, `gh pr create --draft`, `gh issue comment` and state-label edits. Anything with shell metacharacters, wrappers (`env`, `timeout`, `bash -c`), `git -c` or `--git-dir` is refused; the refusal message lists the allowed shapes, and any hook error blocks. Write PR bodies and commit messages without backticks, `$` or backslashes. The hook cannot see git aliases or config, scripts that run git, git hooks, remote URLs, `gh api`/`curl`, or reads like `cat .env`. The real boundary is GitHub branch protection plus a restricted token (#123); do not run the factory unattended on a machine until it is in place.

## Reading list

- Anthropic, [Building effective agents](https://www.anthropic.com/engineering/building-effective-agents).
- Anthropic, [Effective harnesses for long-running agents](https://www.anthropic.com/engineering/effective-harnesses-for-long-running-agents).
- Anthropic, [How we built our multi-agent research system](https://www.anthropic.com/engineering/multi-agent-research-system).
- Anthropic, [Demystifying evals for AI agents](https://www.anthropic.com/engineering/demystifying-evals-for-ai-agents).
- Anthropic, [Claude Code sandboxing](https://www.anthropic.com/engineering/claude-code-sandboxing).
- Claude Code docs: [best practices](https://code.claude.com/docs/en/best-practices), [permissions](https://code.claude.com/docs/en/permissions), [CLI reference](https://code.claude.com/docs/en/cli-reference).
- OpenAI, [Harness engineering](https://openai.com/index/harness-engineering/).
- Cursor pstack guide: [overnight](https://github.com/cursor/plugins/blob/main/pstack/docs/guide/07-overnight.md), [verify and ship](https://github.com/cursor/plugins/blob/main/pstack/docs/guide/06-verify-and-ship.md), [make it yours](https://github.com/cursor/plugins/blob/main/pstack/docs/guide/09-make-it-yours.md), [recipes and pitfalls](https://github.com/cursor/plugins/blob/main/pstack/docs/guide/10-recipes-and-pitfalls.md).
- GitHub, [Copilot coding agent](https://docs.github.com/en/copilot/concepts/agents/coding-agent/about-coding-agent) and [Actions concurrency](https://docs.github.com/en/actions/using-jobs/using-concurrency).
- Temporal, [Activities](https://docs.temporal.io/activity-definition).
- Replit incident: [Masad's statement](https://x.com/amasad/status/1946986468586721478).
