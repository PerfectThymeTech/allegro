# Implementation Plan: The voice service no longer asks for "let me check"

**Branch**: `copilot/fix-redundant-check-voice-prompts` | **Date**: 2027-01-01 | **Spec**: [#704](spec.md)

## Summary

A voice start asks the service to wait 0.8 seconds before its automatic acknowledgement. What
the service answers decides only whether later attempts ask again. A small shared object
remembers this while the replica runs, and one new log entry shows a refusal or a missing
confirmation.

Rationale: The setting belongs in the request that starts a voice session, and the second attempt of issue 696 already gives a start that the service refuses another chance. Leaving the setting out there, until the service has accepted it once, also protects calls from a refusal that the runtime doesn't recognize. No other way needs fewer attempts or less new code.

Checks: The regression in quickstart.md fails before the fix and passes after it, each of the five answers of the service has a test in which the call begins, the existing tests of voice starts pass, and the repository check, the docs check and Project checks pass.

Evidence: {"track": "standard", "reason": "intentChanged, interface", "required": ["spec", "ledger", "scope", "expected outcome", "requirement link", "acceptance scenarios", "plan", "rationale", "checks", "research", "data model", "quickstart", "contract", "compatibility", "tasks", "reproducer and linked fix", "failed reproduction", "passing regression", "current scope"]}

## Technical Context

Python 3.15, FastAPI and asyncio in `code/backend`; pytest, ruff and mypy through `ci.py`. No
new dependency, environment setting, stored field, or message to the browser or console.

## Design

**What is asked for (FR-001, FR-003, FR-004).** The delegation part of the start becomes
`{"type": "client", "acknowledgement_delay_ms": 800}`. `AcknowledgementDelay` in `gpt_live.py`
holds two facts, `refused` and `accepted`. Each attempt decides when it is built:

| Attempt | Asks for the setting |
| --- | --- |
| First | unless it was refused |
| Second | only if it was accepted and never refused |

`ConversationRuntime` creates this object once and gives it to each `GptLiveAdapter`, because
there is one adapter per call. Real and simulated callers share it (FR-010). Without it, an
adapter makes its own. `GptLiveProtocol` leaves the setting out unless it is asked to send it, so
the script for the voice samples sends the same request as today.

**When a refusal counts as caused by the setting (FR-003, FR-004).** Only an `error` event in
answer to an attempt with the setting is examined. The first matching row decides:

| The error | Counts as |
| --- | --- |
| `param` or `message` contains `acknowledgement_delay_ms` | the setting |
| `param` names another part than the session or its delegation | another reason |
| `code` is on a short fixed list with its own cause: model not deployed or not found, too many requests, quota, refused sign-in, fault of the service | another reason |
| `type` or `code` says that the request is invalid, or that something in it is unknown, unsupported or unexpected | the setting |
| anything else | another reason |

Codes are compared without regard to capitals and underscores, because Azure uses both forms.
An error that names the setting gets a second attempt even with a code for a refused sign-in,
because the sign-in isn't what was refused.

**A start that the service accepts (FR-006).** The delegation in the answer is compared as today,
but without `acknowledgement_delay_ms`, whose value may be anything or missing. All other checks
stay. A valid answer to an attempt with the setting sets `accepted`.

**Where it is recorded (FR-003, FR-007).** `_send` sets `refused` or `accepted` directly after the
service's answer. So it also counts for a start that gets no second attempt, and for a call that
starts at the same time and is still in its pause.

**The log (FR-007).** `test.live.acknowledgement_delay` has the fixed code `refused` or
`unconfirmed`. The [contract](contracts/acknowledgement-delay.md) has its fields and the request.
The entries `test.live.second_attempt` and `test.live.failure` stay as they are. The runbook also
covers a refusal that the runtime doesn't recognize: a second attempt for every call, or calls that
fail until the replica is restarted if the service had accepted the setting before.

**What doesn't change (FR-002, FR-008, FR-009).** The quiet note, the voice text, the remarks, the
number and timing of attempts, the stored records and the hash of the voice binding.

**Tests.** A new file, `tests/integration/test_acknowledgement_delay.py`, has one table for the
answers of the service. It reuses the fixtures of issue 696. Two existing tests change, because
each expects the old request:

- `test_a_call_begins_after_one_refusal_and_ends_as_normal` expects two equal requests. The
  second one now lacks the setting.
- `test_gpt_live_connection_confirms_intent_and_exact_started_binding_before_audio` expects a
  delegation with only a type.

**Limits that stay.** In each of these cases a call can still fail. The [research](research.md)
says why they are not solved here.

- An answer that is invalid for another reason than the setting's value, for example with an
  extra field that nobody expects, ends the start as today.
- If the service never answers, the start ends after ten seconds, as today.
- The exceptions in FR-005.

## Constitution Check

Checked before and after the design; no violations.

- **II**: address, identity, encryption and the check of the voice, instructions and model stay
  the same. The service's text is read in memory to recognize a refusal and is never logged.
- **III**: the page about the voice session, the configuration guide and the monitoring runbook
  change with the code. No boundary or flow changes, so there is no diagram.
- **VI**: no more attempts than today. If the service refuses the setting, the first call after a
  restart begins about a second later.
- **VII**: the entry follows the shared log format, and a test checks that no text of the
  service gets in.
- **IX**: the regression is committed and seen to fail before the fix.
- **X**: standard track. The change is small and reversible, with no change of trust,
  permissions or sensitive data.
- **XI, XIII, XIV**: approval comes before any test or code in this branch. Separate agents
  review the change, and a person merges it.
- **XVI**: no switch and no environment setting, because the existing switch is enough to compare.
- **XVIII**: no prompt, instruction, tool or routing changes, but callers hear the voice speak at
  other times. So the recorded run with the usual 20 callers in `int` (SC-004 and SC-005) is
  due before a release beyond `int`. Nothing is due before the merge.
- The other principles aren't affected.

## Project Structure

```text
code/backend/src/caller_runtime/
├── adapters/gpt_live.py     # the setting, what a refusal means, what each attempt asks for
├── composition.py           # creates the shared object once
└── observability.py         # the new log entry
code/backend/tests/
├── integration/test_acknowledgement_delay.py   # new
├── integration/test_live_second_attempt.py     # one expectation changes
├── unit/test_admission.py                      # one expectation changes
└── unit/test_observability.py                  # the new log entry
docs/
├── conversation-endpoints.md     # what the quiet note cancels, and the setting
├── configuration-guide.md        # what the switch off means now
└── runbooks/monitoring.md        # explains the entry
```

## Rollback

Revert the change or deploy the version before it. Nothing is stored, so nothing needs to be
restored.
