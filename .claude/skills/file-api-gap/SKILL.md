---
name: file-api-gap
description: File an issue when the frontend needs an API that does not exist.
argument-hint: "<screen> <what is missing>"
---
Gaps follow `docs/design/frontend.md` section 11.

1. Check for a duplicate: `gh issue list --label api-gap --state all --search "<keywords>"`. If one exists, link it and stop.
2. Draft the body with the sections of `.github/ISSUE_TEMPLATE/api-gap.yml` as `### <label>` headings (including **Done means**, one checkable line). Labels must match exactly and every section must be filled in: `gh issue create` bypasses the form's validation.
3. Create it (the web form sets only the `api-gap` label; this step also sets the type label and milestone): `gh issue create --label api-gap --label <feature|enhancement|tech-debt> --milestone "v0.6 - API gaps (frontend-driven)" --title "API gap: <short>" --body ...`. Add `someday` if it is not needed until later.
4. Add the issue number to the gap list in `docs/design/frontend.md` section 11, and, if code carries a workaround, a one-line comment naming the issue.
Retry `gh` on "error connecting to api.github.com" after checking the issue was not created.
