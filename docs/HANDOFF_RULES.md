# Handoff rules

A handoff note lets a fresh session (after `/clear` or the next day) continue work without the old
conversation. The note is the only context the next session gets, so it must stand on its own.

## Writing a handoff

- Path: `docs/handoffs/YYYY-MM-DD-HHMM-<topic>.md` (local time, short kebab-case topic).
- Commit it on the branch the work is on.
- Keep it short and concrete: exact file paths, commit hashes, command names. No narrative.
- If a handoff for the same work already exists, update that file instead of creating a new one.

Use this template:

```markdown
# Handoff: <topic>

**Status:** IN PROGRESS
**Written:** YYYY-MM-DD HH:MM
**Branch:** <branch> @ <short commit hash>

## Goal
What the task is and what "done" looks like.

## Done
- What is finished: files changed, commits.

## In progress
- Where exactly work stopped (file, function, failing test, half-made change).

## Next step
- The first thing to do when resuming.

## Decisions
- Choices made and why, so they aren't re-argued.

## Open questions
- Anything unresolved or waiting on the owner.
```

## Resuming from a handoff

1. Read the named handoff, or the newest file in `docs/handoffs/` with status `IN PROGRESS`.
2. Check the branch and commit it names match the repo; if they don't, say so before continuing.
3. Start from "Next step".

## Finishing

When the work a handoff describes is done, delete the handoff file and commit the deletion
(`git rm docs/handoffs/<file>.md`). Git history keeps the old note. Don't leave `DONE` handoffs lying around.
