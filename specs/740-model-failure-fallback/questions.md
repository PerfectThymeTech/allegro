---
feature: 740-model-failure-fallback
gate: clarify
round: 1
status: answered
presentation_id: P757C1
---

# Open questions: clarify round 1

The agent paused because these decisions need a human. Answer them from any
device (GitHub web, GitHub Mobile, VS Code, Copilot CLI, or the Copilot app):

- **On the pull request**, add one comment that starts with `@copilot`, for
  example: `@copilot P757C1 Q1: yes, Q2: B, Q7: 8 seconds`.
- **In a live agent session**, answer in chat when the agent asks.

To accept every recommendation, copy this and change what you want to decide differently:

```text
@copilot P757C1 Q1: yes, Q2: yes, Q3: yes, Q4: yes, Q5: yes, Q6: yes, Q7: yes, Q8: yes, Q9: yes, Q10: yes, Q11: yes, Q12: yes, Q13: yes, Q14: yes
```

You can name any or all questions in one reply. Questions that you leave out stay open.
`Q2: yes` or `Q2: recommended` accepts that recommendation. Short answers allow five words.
Write `defer Qn: <reason>` to defer a low-impact question.

The questions refer to the [spec](spec.md) at `b268ae6`. Presentation:

```json
{"gate": "clarify", "revision": "commit:b268ae6795a494eea557e8ad0f8d88c28ac785da", "presentation_id": "P757C1", "ready_ids": ["Q1", "Q2", "Q3", "Q4", "Q5", "Q6", "Q7", "Q8", "Q9", "Q10", "Q11", "Q12", "Q13", "Q14"], "prior_ids": []}
```

## Ready

### Size and voice (Q1 to Q5)

## Q1: Size of this change

**Question:** Should everything in the issue come in one pull request, although I expect more than the 500 lines you named? (all requirements)

Why it matters: The issue asks for seven behaviors and for about 500 new lines of product code. My rough estimate, not a measurement, is 800 to 1,000 lines without tests. The new start of a broken voice is the largest part, followed by Test Lab.

**Recommended:** Option A: The parts share the same rules for failures, and Test Lab is how you can check them. I will count the lines again in the plan, before you approve it.

| Option | Description |
| --- | --- |
| A | One pull request, and about 1,000 lines are fine. |
| B | Split: the new start of a voice that breaks during a call gets its own issue. Until then, such a call ends with the last sentence. Q3 to Q6 then count for that issue. |
| C | Keep to 500 lines: also leave out Test Lab and the notice on Overview for now. |

Depends on: none. Covers: [all requirements](spec.md#functional-requirements).
Scope and consequences: The whole issue. With B or C, this pull request doesn't meet every acceptance criterion of the issue.

## Q2: Time for a start with the other voice model

**Question:** Should the other voice model only be tried within the ten seconds that a start has today? (FR-002)

Why it matters: Refusals in `int` came within about half a second, so after two of them and the pause most of the ten seconds are left. But if the first model gives no answer at all, the time is used up and the other model gets no turn.

**Recommended:** Option A: It solves the refusals that we saw. A start without an answer gets the last sentence and counts as a failure, so after a few of them new calls go to the other model at once.

| Option | Description |
| --- | --- |
| A | Yes, ten seconds for all attempts together. |
| B | Ten seconds, but the first model must answer within four seconds. This also helps if it gives no answer, but can give up on a slow start that would have worked. |
| C | Five more seconds for the other model. The caller can then wait up to 15 seconds for the greeting. |

Depends on: none. Covers: [FR-001, FR-002](spec.md#functional-requirements).
Scope and consequences: Starts of a voice call. The contract of feature 002 limits a start to ten seconds; only C changes it.

## Q3: Start of the three seconds

**Question:** Should the three seconds count from the moment the runtime notices the break? (FR-003)

Why it matters: A connection that is closed is noticed at once. One that only goes silent is noticed after up to about 15 seconds today, and the caller hears nothing until then.

**Recommended:** Option A: Checking more often can take a short network pause for a break and interrupt a healthy call, and we have no numbers on how often that happens.

| Option | Description |
| --- | --- |
| A | Yes, from noticing it. A silent connection still takes up to about 15 seconds to be noticed. |
| B | Yes, and also check more often, so that a silent connection is noticed after about 5 seconds. |

Depends on: none. Covers: [FR-003](spec.md#functional-requirements).
Scope and consequences: Breaks during a call. If the voice isn't back after three seconds, the caller hears the last sentence.

## Q4: Model after a break

**Question:** Which voice model should a broken call start again with? (FR-003)

Why it matters: A broken connection can be a fault of the network or of the model, and we can't tell which. The two models can speak and react a little differently.

**Recommended:** Option A: The caller keeps the same way of speaking if it was only the network. The other model still helps if the first one is really down.

| Option | Description |
| --- | --- |
| A | The same one. If it refuses and time is left, the other one within the same three seconds. |
| B | Always the other one, if there is one. |
| C | Only the same one. |

Depends on: none. Covers: [FR-003](spec.md#functional-requirements).
Scope and consequences: Breaks during a call. A model that is marked as broken is skipped in every case.

## Q5: What the voice knows after a break

**Question:** If a call is too long to give every word to the restarted voice, should it get the newest part word for word? (FR-005)

Why it matters: A start can take 16 KiB, including the instructions. By my estimate that holds the words of most ten-minute calls. The agents that write the answers keep everything in any case, so only what the voice says by itself is affected.

**Recommended:** Option A: It costs no time. A summary needs a text model and would rarely be ready within three seconds.

| Option | Description |
| --- | --- |
| A | Yes, the newest part that fits. The agents still know everything. |
| B | A summary of the older part as well, written during long calls in advance. This costs extra model requests in calls that never break. |

Depends on: none. Covers: [FR-005](spec.md#functional-requirements).
Scope and consequences: Long calls with a break. With A, the voice itself can miss something from the start of a very long call.

### Break, text model and answers (Q6 to Q10)

## Q6: Request during a break

**Question:** Should a request that an agent is working on during a break be finished and then answered? (FR-006)

Why it matters: An agent can be looking something up or changing something while the voice is gone.

**Recommended:** Option A: The caller doesn't have to ask again, and nothing is done twice. An answer that the caller already heard in part isn't read again; the voice knows what it had said.

| Option | Description |
| --- | --- |
| A | Yes, finish it and say the answer after "Sorry, I lost you for a moment". |
| B | No, stop it. The caller has to ask again, and a change that was already made stays made. |

Depends on: none. Covers: [FR-006](spec.md#functional-requirements).
Scope and consequences: Breaks during a call. With A, the time limit of the request goes on during the break.

## Q7: Limit of the main text model

**Question:** After how many seconds without a first word should the fast model take over? (FR-007)

Why it matters: Today one request can use all the time there is: 30 seconds by voice and 20 by text. Nothing would be left for the fast model. The usual remark comes after about 2.5 seconds and the next one at least 5 seconds later.

**Recommended:** Option A: The caller then hears one remark in most cases, as the issue asks. In the measurements of November, the slowest handover took 6.9 seconds, often with more than one request. That was before today's text model, so I will measure again before the plan.

| Option | Description |
| --- | --- |
| A | 6 seconds for each request to the model. |
| B | 10 seconds. Fewer changes to the fast model, but usually two remarks. |
| Short | Another number of seconds. |

Depends on: none. Covers: [FR-007](spec.md#functional-requirements).
Scope and consequences: Each request to the main text model, by voice and by text. A lower limit replaces more slow but good answers with those of the fast model.

## Q8: Answer that has already begun

**Question:** If the main text model fails after the person received the first words of an answer, should the fast model stay out? (FR-008)

Why it matters: The fast model would write its own answer. The person could hear the beginning twice or two answers that don't agree.

**Recommended:** Option A: This is rare, and today's behavior is clear: the caller hears "I could not finish that, please try again." and the call goes on.

| Option | Description |
| --- | --- |
| A | Yes, stay out. The person hears today's sentence and can ask again. |
| B | No, the fast model goes on from the words that were already said. This needs a new instruction and tests of its quality. |

Depends on: none. Covers: [FR-008](spec.md#functional-requirements).
Scope and consequences: Answers that broke off. With A, one case of a failed text model still needs a second question.

## Q9: Agents set to Fast

**Question:** Should the main model also step in once if the fast model fails for an agent that is set to "Fast"? (FR-009)

Why it matters: The issue only names the other direction. Agent Studio suggests "Fast" for Welcome and Routing, so without this a broken fast model hits nearly every call at its beginning.

**Recommended:** Option A: It is the same rule in both directions, and it costs little more. It replaces the rule of feature 605 that the strong model doesn't step in.

| Option | Description |
| --- | --- |
| A | Yes, once, with the same limits. |
| B | No, as today. |

Depends on: none. Covers: [FR-009](spec.md#functional-requirements).
Scope and consequences: Agents set to Fast. With A, many failures of the fast model also send new calls to the main model.

## Q10: When a conversation ends because of the text models

**Question:** Should a conversation only end if both text models fail for two requests in a row? (FR-010)

Why it matters: Today a failed answer doesn't end a call: the caller hears "I could not finish that, please try again." The issue says that the call ends if nothing works.

**Recommended:** Option A: One short fault shouldn't end a call that could go on. If the voice fails for good, or the text models already fail when the call starts, it ends at once in any case.

| Option | Description |
| --- | --- |
| A | Yes: after the first time the caller can ask again, after the second in a row the conversation ends. |
| B | No, it ends after the first request for which both fail. |

Depends on: none. Covers: [FR-010, FR-011](spec.md#functional-requirements).
Scope and consequences: Both text models fail, by voice and by text. With B, a connector can send the call elsewhere sooner, but short faults end calls that go on today.

### Failures, recordings, tests and notices (Q11 to Q14)

## Q11: Many failures in a short time

**Question:** Should a model count as broken after three failures in a row within one minute? (FR-012)

Why it matters: Too few failures move calls away for a single fault; too many keep new callers waiting for a model that is down. At most five conversations run at the same time.

**Recommended:** Option A: The existing alarm for failed services uses the same numbers. Voice and text count separately, and every success starts the count again.

| Option | Description |
| --- | --- |
| A | Yes, three in a row within one minute. |
| B | Five within five minutes, also with successes in between. This also finds a model that fails only now and then. |
| Short | Other numbers. |

Depends on: none. Covers: [FR-012](spec.md#functional-requirements).
Scope and consequences: All real conversations together, per model. Running calls stay with their model; only new ones avoid it.

## Q12: Languages of the last sentence

**Question:** Should the last sentence be recorded in all seven languages that have a voice? (FR-010)

Why it matters: Without a model nothing can be translated during the call. The languages are English, German, French, Portuguese, Hindi, Japanese and Korean. Somebody has to check each recording.

**Recommended:** Option A: Only this meets "in the language of the call". I would create the recordings once with the sound model of `int`. You or a colleague then listen to them before the merge. The text is "I'm sorry, our service isn't available right now."

| Option | Description |
| --- | --- |
| A | Yes, all seven. Any other language gets the English one. |
| B | English and German now. Every other language gets the English one. |
| Short | Other languages. |

Depends on: none. Covers: [FR-010](spec.md#functional-requirements).
Scope and consequences: Voice calls that end with the last sentence. With A, people who know these languages have to listen to seven short recordings.

## Q13: Reach of a pretended failure

**Question:** Should a pretended failure only affect the test that it was chosen for? (FR-015)

Why it matters: If it counted like a real one, a tester could send the calls of other people to the other model and raise an alarm by mistake.

**Recommended:** Option A: Everyone who can start a test can then use it without harm. The price is that the real alarm and the notice can't be caused from Test Lab; automated tests cover them.

| Option | Description |
| --- | --- |
| A | Yes, only this test. It is marked in the log, doesn't count as a failure and raises no alarm. |
| B | No, it counts like a real failure, so the alarm and the notice can be tried too. Only editors may then choose it. |

Depends on: none. Covers: [FR-015](spec.md#functional-requirements).
Scope and consequences: Tests in Test Lab. With A, a test can still start as if a model were already marked as broken.

## Q14: Alarm and notice

**Question:** Should the alarm and the notice on Overview only come when a model counts as broken or a call ended with the last sentence? (FR-014)

Why it matters: An e-mail for every single fault would soon be ignored. Without the notice, nobody sees that calls run on the second model.

**Recommended:** Option A: Single faults that the caller hardly noticed stay in the log. A notice that stays for an hour is also seen by people who weren't on the page.

| Option | Description |
| --- | --- |
| A | Yes. The notice stays until one hour after the last such event and says since when, and whether the model works again. Everyone who can open Overview sees it. |
| B | Already for every single change to another model or connection. |
| C | As A, but the notice disappears as soon as the model works again. |

Depends on: none. Covers: [FR-014](spec.md#functional-requirements).
Scope and consequences: Real failures only. The alarm goes to the address that gets the existing alarms.

## Blocked

None.

## Settled

None.

## Answers

@marvinbuss answered every question in
[one comment](https://github.com/PerfectThymeTech/allegro/pull/757#issuecomment-8306667040): Q1 is B,
Q12 is "no recording for now", and every other one is A. Q3 to Q6 now count for
PerfectThymeTech/allegro#758. The [spec](spec.md#clarifications) has each answer.
