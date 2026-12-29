---
feature: 513-voice-caller-runs
gate: analyze
round: 1
status: answered
presentation_id: P513-2
---

# Open questions: analyze round 1

Four decisions need a person before I can ask for your approval to implement. Answer them in one pull
request comment, for example `@copilot P513-2 Q4: A, Q3: A, Q7: A, Q5: A`. `yes` accepts a
recommendation. An answer you leave out stays open.

They are about the [design at 70aa61b](https://github.com/PerfectThymeTech/allegro/tree/70aa61bb6bc15a56f785260a5c659730344dcb10/specs/513-voice-caller-runs).
The approval is a separate question afterwards.

### Analysis scan

```json
{"revision": "commit:70aa61bb6bc15a56f785260a5c659730344dcb10", "pass": 2, "finding_ids": ["F1", "F2", "F4", "F6"]}
```

```json
{"presentation": {"gate": "analyze", "revision": "commit:70aa61bb6bc15a56f785260a5c659730344dcb10", "presentation_id": "P513-2", "ready_ids": ["Q4", "Q3", "Q7", "Q5"], "prior_ids": ["P513-1"]}}
```

## Ready

## Q4: Security and privacy reviews

**Question:** Who reviews the security and privacy of calls in a run, and when? (F2, CRITICAL)

Why it matters: The constitution (principle X) wants an independent review of a change like this before you approve it. The plan only names reviews that are due later, so the approval can't be asked for yet.

**Recommended:** Option A: this follows the way that #273 describes for one person with made-up data. An independent agent has read this design and found no security or privacy problem.

| Option | Description |
| --- | --- |
| A | As for #363: an independent agent reviews the design now and the finished code before it goes to "int". Reviews by another person stay in #273, before anyone else gets access or real data is used |
| B | Another person, whom you name, reviews the design first. Implementation waits for that |
| C | Build it now, but keep calls in a run off behind a setting until another person has reviewed them |
| Short | Your own resolution (10 words or fewer) |

Depends on: none. Covers: [Assumptions](spec.md#assumptions); F2 CRITICAL ([plan](https://github.com/PerfectThymeTech/allegro/blob/70aa61bb6bc15a56f785260a5c659730344dcb10/specs/513-voice-caller-runs/plan.md)); [#273](https://github.com/PerfectThymeTech/allegro/issues/273#issuecomment-8155968860).
Scope, premises and consequences: Calls in a run while only one person uses the evaluation, with made-up data. The evaluation is live in int for one person with made-up data. The maintainer owns the reviews in #273 and names the reviewers. A and B are written into the plan. C contradicts "no extra switch" in the issue and adds work.

## Q3: Judges that read the trace

**Question:** What should happen when a judge needs the trace, which a call doesn't store? (F1, HIGH)

Why it matters: "Tool use" and "Grounded answer", two of the five starter judges, read which tools Allegro used. This is stored for written conversations only. Without a rule, every call with such a judge would fail the release gate.

**Recommended:** Option A: a call shouldn't fail because of something that nobody recorded, and the runtime stays as it is.

| Option | Description |
| --- | --- |
| A | The judge shows "Not applicable" with the reason and doesn't count for that call |
| B | It counts as an error, so a call with such a blocking judge fails the gate |
| C | The runtime also stores the trace of calls, so these judges can score them. This is a larger change |
| Short | Your own resolution (10 words or fewer) |

Depends on: none. Covers: [FR-010](spec.md#functional-requirements); F1 HIGH ([research](https://github.com/PerfectThymeTech/allegro/blob/70aa61bb6bc15a56f785260a5c659730344dcb10/specs/513-voice-caller-runs/research.md#findings)).
Scope, premises and consequences: Judges of voice callers that read the trace. The runtime stores the history that the trace is read from for written conversations only. With A, a call whose only blocking judges read the trace has no verdict, so wrong tool use in a call isn't found. The answer is added to FR-010.

## Q7: Cancel while the storage is slow

**Question:** How should "Cancel run" end a call within two seconds when the storage answers slowly? (F4, HIGH, reappeared after remediation)

Why it matters: A call notices the cancel by reading the stored run. My first fix repeats a slow read, so a call could go on for minutes if every read is slow.

**Recommended:** Option A: the app normally runs as one instance, so the cancel reaches the call directly, and a short delay of the storage doesn't break a good call.

| Option | Description |
| --- | --- |
| A | The cancel also reaches the call directly inside the app. The stored run is still read for a cancel from another instance, which can take longer only while the storage is slow |
| B | The call ends as an error as soon as one read takes longer than half a second. Two seconds then always hold, but a short delay of the storage fails the call |
| Short | Your own resolution (10 words or fewer) |

Depends on: none. Covers: [FR-008](spec.md#functional-requirements), [SC-003](spec.md#measurable-outcomes); F4 HIGH ([plan](https://github.com/PerfectThymeTech/allegro/blob/70aa61bb6bc15a56f785260a5c659730344dcb10/specs/513-voice-caller-runs/plan.md#endings-of-a-call)).
Scope, premises and consequences: Cancelling a call of a run. Two instances exist only during a deployment. Agent decision Q7 of pass 1 repeats a slow read and is replaced by this answer. A adds this one exception to FR-008 and SC-003. B changes only the plan and the tests.

## Q5: Places during a deployment

**Question:** May the evaluation hold four of the five conversations for a moment during a deployment? (F6, MEDIUM)

Why it matters: Each instance counts its own places. While the old and the new one run side by side, a call and two text conversations can overlap, so only one conversation stays free for people.

**Recommended:** Option A: it can only happen during a deployment, and "Try one call" already behaves this way.

| Option | Description |
| --- | --- |
| A | Yes. SC-005 and the plan name this exception |
| B | No. The places are stored, so that all instances share them. This also changes "Try one call" and is more work |
| Short | Your own resolution (10 words or fewer) |

Depends on: none. Covers: [FR-006](spec.md#functional-requirements), [SC-005](spec.md#measurable-outcomes); F6 MEDIUM ([plan](https://github.com/PerfectThymeTech/allegro/blob/70aa61bb6bc15a56f785260a5c659730344dcb10/specs/513-voice-caller-runs/plan.md)).
Scope, premises and consequences: The time in which two instances of the management app exist. The management app has one instance except during a deployment. A changes the wording of SC-005 only. B needs a change of the plan and probably another task.

## Blocked

None.

## Settled

- Q1: Only the runs of the Quality page make calls. **Run all callers** still leaves voice callers out and says so. [@marvinbuss](https://github.com/PerfectThymeTech/allegro/pull/517#issuecomment-8167717297), about the [specification at f5c587c](https://github.com/PerfectThymeTech/allegro/blob/f5c587c63eaebdb2a32e56526ffb451353072138/specs/513-voice-caller-runs/spec.md). Covers: [FR-001](spec.md#functional-requirements). Current answer.
- Q2: At most 20 calls. With more voice callers on, the run doesn't start, and the page says how many to switch off. [@marvinbuss](https://github.com/PerfectThymeTech/allegro/pull/517#issuecomment-8167717297), about the same version. Covers: [FR-004](spec.md#functional-requirements). Current answer.
