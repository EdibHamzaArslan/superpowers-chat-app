# Coordinator rules

When a session runs work through subagents (e.g. subagent-driven-development), the main session is
the coordinator. Everything it reads stays in its context and is re-read on every later turn, so it
should hold decisions and short reports, not detail. Where these rules conflict with a skill's
defaults, these rules win.

## What the coordinator reads

- Read only what CLAUDE.md requires (STATUS.md, the plan's "How this plan is executed" section, your
  milestone), once.
- Don't `cat` whole source files, plan files or review files into the main session. Delegate the
  reading to a subagent, or read only the lines you need (`sed -n`, `grep`).
- Run verification commands with summary output (`pytest -q`, `tail -n 20`), not full logs. The
  checks themselves are never skipped.

## What subagents report

Every brief ends by asking for this report and nothing else (at most ~15 lines):

```
Status: <one line>
Commit: <short hash>
Files: <paths only>
Tests: <one line, e.g. "42 passed, 0 failed">
Concerns: <one line each, or "none">
```

- No diffs, file contents or full test output in reports.
- Reviewers write full findings to a file (path given in the brief) and report back only the
  verdict plus one line per issue.
- The coordinator opens that file only when a report is unclear or a finding is disputed, and then
  reads only the relevant section.

## Follow-ups

- After fixes, send the re-review to the same reviewer with SendMessage; it remembers what it
  flagged. Start a fresh reviewer only for an independent second opinion.
- Keep progress notes short: task, status, commit hash.
