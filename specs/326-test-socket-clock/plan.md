# Implementation Plan: A small clock correction doesn't end a test session

**Branch**: `copilot/fix-test-session-socket-issue` | **Date**: 2026-12-28 | **Spec**: [#326](spec.md)

## Summary

Each application reads the system clock for test sessions through one steady
clock. After a small backward step, time stands still until the system clock has
caught up. After a larger step the steady clock passes the real time on, and the
existing checks refuse as today.

Rationale: One wrapper where each application reads the clock covers all four checks and the other time limits, and leaves the checks themselves unchanged.

Checks: The new end-to-end test fails before the fix and passes after it; the unit tests of both clocks pass, and so do ci.py check, ci.py quick and ci.py e2e. Project checks run the complete suite.

Impact: Clock checks that guard tickets and admission accept a step of at most one second back. Steadied time is never earlier than the system clock, so no signed or configured limit is reached later. The checks of tickets, permits and sessions already stop one allowed skew before their limit, so a tolerated step doesn't stretch it in elapsed time either. The runtime reads the same clock for conversation records and history, so their times can be up to one second ahead of the system clock until it has caught up.

Rollout: Both applications ship with the normal deployment, in either order. No setting, message or stored data changes, so versions can be mixed; a small step on the application that isn't updated yet is refused as today.

Success and failure checks: Success is a test session that goes on after a small step, with no `test.clock.refused` entry. Failure is a session refused without a larger step, or repeated `test.clock.refused` entries, which point at the host's time synchronization.

Recovery: Revert the pull request and deploy again. Nothing needs to be restored. If an application still refuses tests after a larger step, restart it, as today.

Evidence: {"track":"high-risk","reason":"intentChanged, security","required":["spec","ledger","scope","expected outcome","requirement link","acceptance scenarios","plan","rationale","checks","research","data model","quickstart","impact","rollout","success and failure checks","recovery","tasks","reproducer and linked fix","failed reproduction","passing regression","current scope"]}

## Technical Context

Python 3.15; FastAPI in `code/backend`, Reflex and Starlette in
`code/management`. Tests use pytest; `ci.py check` runs the linter and the type
checker. No new dependency, setting, store, hosting or infrastructure.

## Design

- **Steady clock** (FR-001 to FR-003): `caller_runtime/clock.py` and
  `management_app/clock.py` each hold a small `SteadyClock`. The applications
  share no library, so each has its own copy. [data-model.md](data-model.md)
  defines the rule.
- **Management application**: `composition.py` makes one steady clock when
  console tests are configured, and gives it to everything there that reads the
  time for tests: the permit signer, the link to the runtime, the test session
  API, and the permits of evaluations and their judge.
- **Runtime**: `LiveConversationRuntime` wraps its clock at the start of the
  constructor, before it builds the permit checks.
- **Admission deadline** (FR-001, Q4): the two applications have separate clocks,
  so a runtime that is slightly behind sees a deadline more than ten seconds away
  and fails. `services/admission.py` takes the earlier of the signed deadline and
  its own start plus ten seconds. That only shortens the limit.
- **Log entry** (FR-005): the steady clock reports each refused step once, as
  warning `test.clock.refused` with the fixed code `test_clock_unavailable`
  (management) or `clock_unavailable` (runtime). It can be written while no
  session runs, so the session's mode is left out. The browser's codes and
  reasons don't change.
- **Test output** (FR-004): the end-to-end tests open their connections through
  one helper that names the close code and reason when the connection is refused.
- **Documentation**: `docs/runbooks/monitoring.md` explains the entry and the
  restart after a larger step; `docs/configuration-guide.md` explains the
  tolerance.

| Alternative | Why not |
| --- | --- |
| A tolerance in each check | Four copies of one rule, and replies and cleanup would still see time go back |
| Time from the elapsed-time clock only | Many small corrections would add up in a long-running process |
| No tolerance, only better test output | Testers would still lose sessions |

## Threats

| Threat | Answer |
| --- | --- |
| A ticket or permit is used after it expired | Steadied time is never earlier than the system clock, and the checks stop one skew early |
| A ticket is used twice | Single use doesn't depend on the clock rule and doesn't change |
| Someone who controls the host's clock turns it back in small steps | Steps that add up to more than the skew before the clock has caught up are refused. Whoever controls the host's clock can already mislead every check |
| The log entry reveals content or floods the log | Fixed codes only, one entry for each refused step |

## Known limits

- After a larger step, the checks that compare both clocks refuse until the
  application restarts, as today. The log has one entry, at the step.
- Small steps that add up between two readings of the same check are refused by
  that check, as today, without that entry (Q7).
- The cause of the original CI failure stays unproven. If it returns, the test
  output names the close code and reason.

## Constitution Check

Checked before and after the design.

- **II**: no limit gets longer, larger steps and any step back of the elapsed-time
  clock stay refused, and the log entry has only fixed codes.
- **III**: the two documents change together with the fix.
- **IV**: each application keeps its own clock; no message between them changes.
- **VII**: the log entry follows the shared schema and is in the runbook.
- **IX**: the end-to-end test comes first and fails without the fix.
- **X**: Standard is proposed, and the approver decides. The change alters no
  identity, role, grant, signature or handling of data, lengthens no limit, costs
  nothing and can be reverted. It does relax a clock rule that guards tickets.
  Whoever counts that as changed trust chooses Enhanced, and then a security
  review of this design comes before the approval. "High-risk" above only decides
  which files the feature needs.
- **XI**: the ledger names the decisions and who made them. Nothing is built
  before the approval.
- **XIII**: feature 002's directory isn't edited; this spec replaces its rule for
  small steps.
- **XIV**: separate agents review the change, and a person merges it.
- **XVI**: one small class per application, required by Q1.
- Not affected: I, V, VI, VIII, XV, XVII, XVIII.
