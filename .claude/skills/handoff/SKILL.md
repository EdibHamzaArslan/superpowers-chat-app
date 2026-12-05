---
name: handoff
description: Handoff notes for pausing and resuming work across sessions. Use when the user asks to write a handoff (stopping mid-task, "for later", "to continue tomorrow"), to continue or resume from a handoff, or when the work a handoff describes is finished.
---

# Handoff

A handoff note is the only context the next session gets (after `/clear` or the next day), so it
must stand on its own: exact file paths, commit hashes and command names, no narrative.

Notes live in `docs/handoffs/YYYY-MM-DD-HHMM-<topic>.md` (local time, short kebab-case topic) and
are committed on the branch the work is on. A note exists only while its work is open.

## Write

1. Look for an open note on the same work in `docs/handoffs/`; update it in place if one exists.
2. Otherwise create a new note from the template below.
3. Fill every section. "Next step" names the first concrete action, specific enough to start
   without rereading the conversation.
4. Commit the note on the current branch. Done when the commit exists and `git status` is clean
   for the note.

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

## Resume

1. Read the note the user names, or the newest `IN PROGRESS` note in `docs/handoffs/`.
2. Check out the branch it names and compare HEAD with its commit. If they differ, tell the user
   what changed before continuing.
3. Start from "Next step".

## Finish

When the work a note describes is done, remove the note with `git rm docs/handoffs/<file>.md` and
commit the removal. Git history keeps the old note.
