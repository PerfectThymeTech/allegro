---
description: "Resolve the active feature and print a one-line context summary for a new agent session"
scripts:
  sh: scripts/bash/resolve-feature.sh --hook
  ps: scripts/powershell/resolve-feature.ps1 -Hook
---

# SDD session context

This command backs the `session_start` runtime event. When a coding-agent
session starts, Spec Kit runs `{SCRIPT}` directly. The script restores the
gitignored `.specify/feature.json` pointer for this checkout and prints a
one-line summary (feature, issue, phase, and whether the feature is waiting on
a human) that becomes model context.

When invoked manually, run `{SCRIPT}` from the repository root and relay its
output. For the full picture, run `__SPECKIT_COMMAND_AGENTIC_STATUS__`.
