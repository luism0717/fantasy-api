---
name: dev-help
description: Answer which skill fits a task and draft the prompt, without starting any work. Use when unsure how to run something.
argument-hint: "<question>"
disable-model-invocation: true
---
Answer the question, hand back a prompt the user can send, and stop. Do not edit files or run the task; a real run spends tokens, so let the user send the prompt. A message that asks for work ("fix this bug") is not a help question: run `/dev-mode` on it.

A good prompt states the goal and how to tell it is done, and does not list skills (the playbook sequences them). Example: `/dev-mode fix: GET /games/1/pool returns 500 when the game has no season. Done when a test for it passes.`

| Situation | Use |
|---|---|
| Bug, feature or refactor, or a GitHub issue (`/dev-mode #64`) | `/dev-mode <goal and how you'll know it's done>` |
| Tiny edit you made yourself, or CI failed | `/run-ci-checks` |
| Prove the real app works | `/verify-running-app <flow>` |
| Diff feels padded | `/deslop` |
| Docs may be stale | `/update-docs` |
| Edited `models.py` | `/make-migration` |
| Know the route you want | `/add-endpoint <resource> <verb> <description>` |
| Know the screen you want | `/add-screen <name> <route>` |
| UI needs an API that does not exist | `/file-api-gap <screen> <what is missing>` |

The steps live in `.claude/skills/<name>/SKILL.md` and the rules in CLAUDE.md; read the skill you recommend before quoting it, and trust it over this table.
