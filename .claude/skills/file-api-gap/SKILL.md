---
name: file-api-gap
description: File an api-gap GitHub issue when the frontend needs an API change that does not exist. Use instead of working around the gap silently.
argument-hint: "<screen> <what is missing>"
---
Gaps follow `docs/design/frontend.md` section 11.

1. Check for a duplicate: `gh issue list --label api-gap --state all --search "<keywords>"`. If one exists, link it and stop.
2. Draft the body with exactly three parts: **Screen that needs it**, **Today's workaround** (or "none"), **Proposed** (endpoint or schema field; for a frontend follow-up, name the file).
3. Create it: `gh issue create --label api-gap --label <feature|enhancement|tech-debt> --milestone "v0.6 - API gaps (frontend-driven)" --title "API gap: <short>" --body ...`. Add `someday` if it is not needed until later.
4. Add the issue number to the gap list in `docs/design/frontend.md` section 11, and, if code carries a workaround, a one-line comment naming the issue.
Retry `gh` on "error connecting to api.github.com" after checking the issue was not created.
