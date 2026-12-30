# Feature Specification: In a long voice call, the caller's words keep counting

**Issue**: [#580](https://github.com/PerfectThymeTech/allegro/issues/580)

**Observed behavior**: In a five-minute voice call in `int`, everything worked for about
two and a half minutes. Then the agent answered every clear request with "Could you tell
me a little more about what you need?", five times in a row, until the caller gave up.
The words were in the transcript each time, but no agent ever got a request.

**Expected behavior**: The caller's words count for the whole call. The agent gets the
request, the idle limit starts again, and speech in progress is interrupted.

**Cause**: The runtime ignores the caller's words when the voice service's clock is
further ahead of the elapsed time than 2 % plus 10 seconds. In this call it was 13.9
seconds ahead after 147.7 seconds, and the limit was 13.0. That clock also moves forward
with every text that the runtime sends, so the gap only grows. Once it is over the limit,
every later sentence is ignored.

```sdd-scope
{
  "repair": true,
  "expected": "However far the voice service's clock is ahead, the caller's words count while caller audio was forwarded in the last 10 seconds: the active agent gets the request, the idle limit is renewed and speech in progress is interrupted.",
  "source": {
    "kind": "spec",
    "revision": "commit:436c4c92d76d05106ff3f108ba81dbef0204b502",
    "reference": "specs/551-voice-request-check/spec.md#FR-001",
    "authority": "Approved and merged spec of issue 551: the active agent must get every voice request that has transcribed words. FR-013 of spec 007 also lets the caller interrupt by speaking, and FR-019 of spec 008 counts idle time only while the caller is expected to respond."
  },
  "impact": {
    "internalOnly": {"value": "yes", "fact": "Only the runtime's own decision whether words count changes; callers get what the specs already promise."},
    "intentChanged": {"value": "no", "fact": "Specs 551, 007 and 008 already require that spoken words reach the agent, interrupt and keep the call open."},
    "interaction": {"value": "no", "fact": "No page, text, control or look changes."},
    "interface": {"value": "no", "fact": "Messages, settings and the name and fields of the log entry stay the same."},
    "data": {"value": "no", "fact": "No stored field or format changes."},
    "access": {"value": "no", "fact": "Sign-in, roles and permissions are untouched."},
    "security": {"value": "no", "fact": "Words still count only from the signed-in voice service and with caller audio forwarded in the last 10 seconds. The clock comparison protected nothing else."},
    "privacy": {"value": "no", "fact": "The log entry still holds times only, never words."},
    "breaking": {"value": "no", "fact": "Calls that work today work as before."},
    "destructive": {"value": "no", "fact": "Nothing is deleted."},
    "irreversible": {"value": "no", "fact": "Reverting the change restores the previous behavior."}
  }
}
```

**Feature Branch**: `copilot/fix-voice-call-request-drop`

**Created**: 2026-12-30

**Status**: Draft

**Input**: "[Bug]: After a few minutes of a voice call, every request is dropped"

**Restores**: FR-001 of [`specs/551-voice-request-check`](../551-voice-request-check/spec.md),
FR-013 (interrupting by speaking) of
[`specs/007-shared-conversation-history`](../007-shared-conversation-history/spec.md) and
FR-019 (idle time) of
[`specs/008-allegro-platform-hardening`](../008-allegro-platform-hardening/spec.md).

## User Scenarios & Testing

### User Story 1 - A long call goes on (Priority: P1)

As a caller, I want Allegro to deal with what I say for the whole call, so that a longer
call doesn't break for good.

**Independent Test**: Put the voice service's clock 60 seconds ahead, forward caller
audio, and say a request.

**Acceptance Scenarios**:

1. **Given** the voice service's clock is far ahead of the elapsed time, **When** the
   caller says a request, **Then** the active agent gets it and answers.
2. **Given** the same call, **When** the caller speaks, **Then** the idle limit starts
   again.
3. **Given** the same call while Allegro is speaking, **When** the caller speaks, **Then**
   Allegro's speech is interrupted.
4. **Given** no caller audio was forwarded in the last 10 seconds, or none at all,
   **When** a transcript arrives, **Then** it doesn't count, as today.
5. **Given** the clock is unusually far ahead, **When** the caller speaks several times,
   **Then** the log says so once for the call, without words, and nothing is ignored.

### Edge Cases

- A transcript that isn't newer than the last one that counted doesn't count again, as
  today.
- The log already names the clock, and later words don't count because no audio was
  forwarded: the log names this case once too, so that the first entry doesn't hide it.

## Requirements

### Functional Requirements

- **FR-001**: How far the voice service's clock is ahead MUST NOT decide whether the
  caller's words count.
- **FR-002**: A transcript MUST still count only if caller audio was forwarded in the last
  10 seconds and it is newer than the last one that counted.
- **FR-003**: Words that count MUST reach the agent as a request, renew the idle limit and
  interrupt speech in progress, as they do early in a call.
- **FR-004**: The log MUST say once per call, with times only, that the clock is further
  ahead than 2 % plus 10 seconds. It MUST also still say once per call that words didn't
  count. The times MUST tell the two cases apart.
- **FR-005**: The code comment and the row in `docs/runbooks/monitoring.md` MUST describe
  this.

## Success Criteria

- **SC-001**: In the automated tests, a request with the clock 60 seconds ahead reaches
  the agent, renews the idle limit, and later words interrupt the answer. Before the
  change this fails.
- **SC-002**: In the automated tests, words still don't count 10.5 seconds after the last
  forwarded audio, or without any.
- **SC-003**: In `int`, after the next deployment, no request with words ends with
  `invalid_input` in a call longer than three minutes.

## Assumptions

- The limit of 2 % plus 10 seconds stays as the meaning of "unusually far ahead". It only
  decides about the log.
- The log keeps the entry `test.speech.unobserved` with its three times. The issue asks
  for the log to "still" say so, and a new name would change what operators search for.

## Out of scope

- How often the runtime sends text to the voice service, which moves its clock.
- The 10 seconds for forwarded audio and the wait for a transcript.

Visual decision: nothing visible changes; only the runtime's handling of speech and one log entry

Diagram decision: not required
