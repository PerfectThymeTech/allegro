# Implementation Plan: The voice keeps the caller's language, promises nothing early and reads numbers clearly

**Branch**: `copilot/fix-voice-language-issues` | **Date**: 2026-12-30 | **Spec**: [#583](spec.md)

## Summary

Three default texts get new wording, the same in the runtime and the console:
`LANGUAGE_RULE`, `VOICE_INSTRUCTIONS` and `VOICE_PLATFORM_RULES`. No code around them changes.

Rationale: The voice does what its default texts tell it, and those texts cause the errors. New wording fixes them for every workflow that uses the defaults and leaves workflows with their own texts alone.

Checks: The regression in quickstart.md fails before the fix and passes after it, the tests of the default texts pass in the console and the runtime, the size check stays within 25 percent, and ci.py check and Project checks pass. The 20 calls in int follow after the deployment.

Evidence: {"track":"standard","reason":"intentChanged","required":["spec","ledger","scope","expected outcome","requirement link","acceptance scenarios","plan","rationale","checks","research","data model","quickstart","tasks","reproducer and linked fix","failed reproduction","passing regression","current scope"]}

## Technical Context

Python 3.15 in `code/backend` (FastAPI) and `code/management` (Reflex); pytest and Ruff. The
texts are constants. No new dependency, setting, stored field, message or log event, and no
change to hosting or storage.

## Design

The exact texts are in the [research](research.md#the-new-texts).

**Language (FR-001, FR-002).** `LANGUAGE_RULE` says what changes the language and what never
does. The voice instructions and both platform rules already include this constant, so the
speaking voice, the agents behind it and text conversations get the same rule. Nothing else
in the text rules changes.

**`VOICE_INSTRUCTIONS`, for the speaking model.**

- *Personality and speaking style* gets the rules for the answer (FR-009), numbers (FR-008),
  acknowledgements (FR-003) and promises (FR-004).
- *Backchannel policy* asks for listening sounds instead of silence (FR-005).
- *Interruption policy* covers interruptions (FR-007) and patience after a question (FR-006).
- *Delegation policy* and the introduction stay exactly as they are (FR-010, FR-013).

**`VOICE_PLATFORM_RULES`, for the agents that write the answers.** They start with the answer,
write numbers in digits, and announce no result before it is known (FR-003, FR-004, FR-008,
FR-009). `PROGRESS_RULES` and `HANDOVER_RULES` follow unchanged (FR-013).

**Fit with other issues.** Issue #582 changes `PROGRESS_RULES`, and issue #586 the words in
*Delegation policy*. This change touches neither, so the three can be merged in any order. If
Git reports a conflict in the two files, both changes are kept.

**Tests (SC-001, SC-002).** `test_default_prompts.py` gets one test per user story, which
looks for the rules in the console's texts. `test_modality_defaults.py` already proves that
the runtime's copies are equal; `LANGUAGE_RULE` joins its list (FR-011). The size is measured
once, because a permanent size test would fail as soon as #582 changes the progress rules.

**Documentation (FR-014).** `docs/configuration-guide.md`, *Voice and text behavior*, says
what the shipped voice texts ask for.

## Check in `int` (SC-003)

After the merge and the deployment, and before the release, the maintainer repeats the 20
calls of runs 20 and 21 and links the result in this pull request or the release record
(constitution, Principle XVIII). It isn't a task, because it needs the merged change. If the
result falls short, the release waits or the change is reverted.

## Constitution Check

Checked before and after the design; no violations.

- **II**: the texts are fixed and contain no words of a call. They grant no permission.
- **III**: the configuration guide changes together with the texts.
- **IX**: the regression is committed and seen to fail before the fix. The tests for the other
  two stories are written and seen to fail first, within their task.
- **X, XI, XIII, XIV**: approval comes before any test or code. Separate agents review the
  change, and a person merges it. No shared asset changes.
- **XVI**: only the wording changes. No new mechanism, setting or permanent size test.
- **XVIII**: the 20 calls are the evaluation, with runs 20 and 21 as the baseline.
- The other principles aren't affected.

## Project Structure

```text
code/backend/src/caller_runtime/services/modality_defaults.py       # the texts
code/management/management_app/services/default_prompts.py          # the equal copy
code/management/tests/unit/test_default_prompts.py                  # regression and rules
code/backend/tests/contract/test_modality_defaults.py               # equal copies
docs/configuration-guide.md                                         # what the texts ask for
```

## Rollback

Revert the fix commits. The previous texts apply to new conversations after the next
deployment. No data or configuration needs to be restored.
