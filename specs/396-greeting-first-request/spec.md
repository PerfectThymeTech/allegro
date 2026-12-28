# Feature Specification: A request during the greeting is answered

**Issue**: [#396](https://github.com/PerfectThymeTech/allegro/issues/396)

**Observed behavior**: A caller speaks while the greeting is still being
written, and hears "I could not finish that, please try again." instead of an
answer.

**Expected behavior**: The caller's request waits until the request for the
greeting has ended, within its own budget of 30 seconds, and is then answered.

**Cause**: A session has one place for model requests, and the greeting's
request holds it until it ends. The caller's request finds it taken and is
refused with `work_busy`. A throwaway test on the current code confirmed this:
the refusal came after 8 ms, followed by the failure line.

```sdd-scope
{
  "repair": true,
  "expected": "A voice request that arrives while the greeting's request still runs waits for it within its own 30-second budget and is then answered.",
  "source": {
    "kind": "contract",
    "revision": "d05196320ad3eed809f2f93272146c002f745abd",
    "reference": "specs/006-modality-aware-agents/contracts/voice-live.md#L42",
    "authority": "Merged voice contract of feature 006: the greeting gives way when the caller speaks or a delegation arrives first. FR-004 of its spec requires that the caller's input is then handled normally. Feature 006 predates the gate ledger, so its spec has no recorded approval."
  },
  "impact": {
    "internalOnly": {"value": "yes", "fact": "Only the runtime changes: it waits where it refused. Callers get the answer that FR-004 of feature 006 already requires."},
    "intentChanged": {"value": "no", "fact": "FR-004 of feature 006 already requires normal handling of a caller who speaks before the greeting."},
    "interaction": {"value": "no", "fact": "The greeting, the wait remarks and the failure line keep their wording and timing; the console doesn't change."},
    "interface": {"value": "no", "fact": "Messages, fields, codes and settings stay as documented."},
    "data": {"value": "no", "fact": "No stored field or format changes."},
    "access": {"value": "no", "fact": "Sign-in, roles and admission checks are untouched."},
    "security": {"value": "no", "fact": "One model request at a time per session stays, and the request passes the same checks again after the wait."},
    "privacy": {"value": "no", "fact": "No caller content is newly kept, sent or logged."},
    "breaking": {"value": "no", "fact": "Clients see the existing remarks and answer instead of an error."},
    "destructive": {"value": "no", "fact": "Nothing is deleted or overwritten."},
    "irreversible": {"value": "no", "fact": "Reverting the runtime change restores the previous behavior."}
  }
}
```

**Feature Branch**: `copilot/bug-fix-greeting-failure-line`

**Created**: 2026-12-28

**Status**: Draft

**Input**: "[Bug]: A caller who speaks during the greeting can get the failure
line instead of an answer"

**Restores**: `FR-004` of the
[modality-aware agents spec](../006-modality-aware-agents/spec.md) for voice:
"if the caller speaks before the greeting is delivered, the system MUST handle
the caller's input normally".

## Clarifications

### Session 2026-12-28

Decided in a
[comment on issue #396](https://github.com/PerfectThymeTech/allegro/issues/396#issuecomment-8134001132)
before this spec was written. Copilot decided these points under the
[standing instruction](https://github.com/PerfectThymeTech/allegro/issues/176#issuecomment-8077649685)
of @marvinbuss and posted them from his account. They aren't personal decisions
of his:

- Q: Refuse or wait? → A: Wait within the request's own 30 seconds, with the
  usual remarks. One model request at a time stays.
- Q: What about a skipped greeting? → A: It gives its place back as soon as that
  is safe. If cancelling isn't safe, waiting alone is enough; the plan says
  which and why.
- Q: What about a second request while the caller's first one runs? → A: As
  today.
- Q: How large is the repair? → A: One table of voice contract tests. No change
  to the greeting or the console, and no new setting.

## User Scenarios & Testing

### User Story 1 - Speak during the greeting and get an answer (Priority: P1)

As a caller, when I speak before the greeting comes, I want an answer to what I
said, so that I don't have to repeat it.

**Why this priority**: It is the only story.

**Independent Test**: Hold the greeting's request, send speech and a request,
and check what the caller hears and when the model gets the caller's request.

**Acceptance Scenarios**:

| # | Given | When | Then |
| --- | --- | --- | --- |
| 1 | The greeting's request still runs | The caller asks, and the greeting's request ends within the budget | The caller hears a remark if the wait is long enough, then the answer. The model gets the request only after the greeting's request has ended |
| 2 | The greeting's request doesn't end | The budget of the caller's request runs out | The caller hears the failure line once, the model never gets the request, and the call goes on |
| 3 | The greeting's request hasn't been sent yet | The caller asks | The greeting gives its place back at once, and the caller is answered without waiting for it |
| 4 | The greeting has been spoken | The caller asks | The caller is answered without a wait, as today |

In scenarios 1 to 3 the greeting is skipped and never spoken.

### Edge Cases

- **The greeting missed its 5 seconds** and its request still runs: the caller's
  request waits in the same way.
- **The greeting's request fails without a clear result**: it can hold its place
  for up to 60 seconds, as today. The caller's request may then run out of
  budget (scenario 2).
- **The call ends during the wait**: the waiting request is dropped, as other
  running work is today.

## Requirements

### Functional Requirements

- **FR-001**: A caller's voice request that arrives while the greeting's request
  holds the session's place MUST wait until that place is free, and MUST then be
  answered normally.
- **FR-002**: The wait MUST count toward the request's own budget. If the budget
  runs out, the request MUST end as other requests out of budget do today.
- **FR-003**: The usual wait remarks MUST play during the wait, with unchanged
  wording and timing.
- **FR-004**: A session MUST NOT have more than one model request at a time. A
  greeting's place MUST be given back early only when its request was never
  sent or has verifiably ended.
- **FR-005**: Every other refusal, including a request while other work of the
  caller runs, MUST stay as it is.

## Success Criteria

### Measurable Outcomes

- **SC-001**: All four scenarios pass in one table of tests. Scenarios 1 and 2
  fail before the correction.
- **SC-002**: All existing tests pass with unchanged assertions.

## Assumptions

- If a request runs out of budget and the greeting's request still runs, the
  caller's next request waits in the same way, with its own budget.
- Text conversations and the goodbye are out of scope; the issue is about the
  caller's voice requests.
