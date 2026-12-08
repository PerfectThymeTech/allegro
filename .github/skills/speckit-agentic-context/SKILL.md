---
name: speckit-agentic-context
description: Resolve the active feature and print a one-line context summary for a
  new agent session
compatibility: Requires spec-kit project structure with .specify/ directory
metadata:
  author: PerfectThymeTech/agentic-engineering
  source: extension:agentic
  version: 1.2.0
---

# Agentic Context Skill

# SDD session context

This command backs the `session_start` runtime event. When a coding-agent
session starts, Spec Kit runs `.specify/extensions/agentic/scripts/bash/resolve-feature.sh --hook` directly. The script restores the
gitignored `.specify/feature.json` pointer for this checkout and prints a
one-line summary (feature, issue, phase, and whether the feature is waiting on
a human) that becomes model context.

When invoked manually, run `.specify/extensions/agentic/scripts/bash/resolve-feature.sh --hook` from the repository root and relay its
output. For the full picture, run `/speckit-agentic-status`.
