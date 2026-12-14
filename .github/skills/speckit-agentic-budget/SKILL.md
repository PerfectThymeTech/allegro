---
name: speckit-agentic-budget
description: Check the session time budget; runs automatically after every tool call
  (post_tool_use event)
compatibility: Requires spec-kit project structure with .specify/ directory
metadata:
  author: PerfectThymeTech/agentic-engineering
  source: extension:agentic
  version: 1.4.0
---

# Agentic Budget Skill

# Session time budget

This command backs the `post_tool_use` runtime event. After every tool call in
a Copilot session, Spec Kit runs `gates.py budget --format hook` directly, so
the time budget is checked without the agent having to remember it.

- Outside a Copilot cloud agent session on GitHub Actions (no session start
  in `SDD_SESSION_START` or the setup steps' copies), it prints nothing:
  there's no time limit.
- While time remains, it prints nothing, except a one-line note with the
  minutes left after each push (a tool whose name ends in
  `report_progress`).
- Under the 12-minute reserve, it adds a stop notice to the tool's result,
  once per minute left for each agent the hook identifies. Calls without an
  agent ID share the root throttle. When you see the notice, finish the
  current step, don't start another task, round, or pass, and pause cleanly
  as the active command describes.
- Each run appends one line (time, tool name, working directory, where the
  session start came from) to the gitignored
  `.specify/extensions/agentic/.runtime/budget-hook.log`.

When invoked manually, run
`python3 .specify/extensions/agentic/scripts/python/gates.py budget` from the
repository root and relay its output. It exits non-zero under the reserve.
