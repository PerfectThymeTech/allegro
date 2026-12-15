---
feature: 122-test-voice-recordings
gate: clarify
round: 2
status: answered
---

# Open questions: clarify round 2

The agent paused because these decisions need a human. Answer them from any
device (GitHub web, GitHub Mobile, VS Code, Copilot CLI, or the Copilot app):

- **On the pull request**, add one comment that starts with `@copilot`, for
  example: `@copilot Q1: B, Q2: A, Q3: A`.
- **In a live agent session**, answer in chat when the agent asks.

`yes` or `recommended` accepts the recommended option. You can also answer in
your own words in five words or fewer for short-answer questions. Write
`defer Qn: <reason>` to defer a low-impact clarify question.

Round 1 (answered in PR comment 7733573744) is integrated in `spec.md` under
`## Clarifications`. These questions come from the fresh scan of the updated
spec. They all touch scope or compliance, so none can be deferred.

## Q1: Turning test recording on in `int`

**Question:** Should this feature turn test recording on in the `int` environment, or ship with the switch off in every environment and leave turning it on to a separate change? (FR-002, FR-025, SC-003, SC-004)

Why it matters: FR-025 requires the jurisdictional review of recording and
disclosure to be recorded in `docs/security.md` before any environment turns
the switch on, an agent can't perform that review (`docs/security.md` says no
legal jurisdiction review has been done), and without recording in `int` the
playback start time (SC-003) and the capacity comparison (SC-004) can only be
measured locally.

**Recommended:** Option B: the review stays with the people accountable for
it, this pull request can merge without waiting for a legal review, and SC-003
and SC-004 are still measured with the local load test; the `int` measurement
follows in the change that turns the switch on.

| Option | Description |
| --- | --- |
| A | Turn it on in `int` in this feature. Before merge, a maintainer provides the jurisdictional review (reviewer, jurisdictions, outcome, date), which is recorded in `docs/security.md`; SC-003 and SC-004 are measured in `int` |
| B | Off in every environment. This feature documents the rules, lists the review as an open prerequisite in `docs/security.md`, and measures SC-003 and SC-004 with the local load test; a later change records the review, turns `int` on and repeats the measurements there |
| C | Off in every environment, but a maintainer provides the review now and this feature records it, so turning `int` on later only needs the configuration change and the `int` measurements |
| Short | Provide a different short answer (<=5 words) |

**Answer** (@marvinbuss, PR comment 7737169955): Modified A. The central voice backend records for every authorized test client, not the management app. A backend application configuration flag, off by default, gates recording for all test clients and is set on explicitly for `int` in this feature through Terraform; it only makes recording available, and the Test page still needs an explicit opt-in for each session, with no carry-over. The backend is reusable by future call sources without enabling production, telephony or customer calls now. No separate jurisdictional review is required for non-production test recording, `int` included; the constitution's review before production use stays, and #198 is not a dependency. SC-003 and SC-004 are measured in `int` after the authorized deployment. No review has been performed or attested.

## Q2: Copying a recording into a dataset

**Question:** Should this feature build the operation that copies a recording into a dataset, or leave the copy to #158 and only set who may copy? (FR-024, User Story 6 scenario 4)

Why it matters: datasets (#130, #145) don't exist yet, so a copy built now has
no destination to test against, and a copy outlives the owner-only access and
30-day deletion that the Test page disclosure promises.

**Recommended:** Option A: #158 owns saving cases, and a rule that only a user
who may play a recording may copy it keeps a Test page recording in its
owner's hands; #158 then tells the owner at save time that the copy follows
the dataset's access and retention.

| Option | Description |
| --- | --- |
| A | Leave the copy to #158. This feature states the rule: only a user who may play a recording may copy it (the owner for a Test page recording; testers and editors for run recordings), and the original keeps its 30-day retention |
| B | Build a copy operation now with the same rule, tested against a stand-in destination until datasets exist |
| C | Leave the copy to #158, and never allow a Test page recording into a dataset (only simulated caller and quality run recordings) |
| Short | Provide a different short answer (<=5 words) |

**Answer** (@marvinbuss, PR comment 7737169955): A. #158 owns the copy. Only users authorized to play a recording may copy it, subject to the dataset's permissions and to disclosure of the dataset's different access and retention; the source recording keeps its 30-day limit.

## Q3: Deleting the recordings of a run

**Question:** Should this feature provide an operation that deletes every recording of a run, for #156 and #167 to call when they delete a run? (FR-022, User Story 6 scenario 3)

Why it matters: runs don't exist yet, so without such an operation this
feature can't test that deleting the owning run deletes its recordings, and a
run deletion that misses one leaves a recording until it expires.

**Recommended:** Option A: one audited operation keyed by run id is simple to
test now with synthetic run ids and gives #156 and #167 a single call to make.
Conversations have no deletion today (voice conversations aren't stored and
text conversations only expire, `docs/runbooks/text-history.md`), which is why
round 1's answer names only owner and run deletion.

| Option | Description |
| --- | --- |
| A | Yes: an audited, content-free operation deletes every recording with a given run id, allowed for the run's owner; this feature tests it with synthetic run ids, and #156 and #167 call it when they delete a run |
| B | No: this feature offers only the per-recording delete; #156 and #167 delete each recording of a run themselves, and FR-022 moves to them |
| C | As A, plus an operation that deletes every recording of a conversation, for a future conversation deletion |
| Short | Provide a different short answer (<=5 words) |

**Answer** (@marvinbuss, PR comment 7737169955): A. One audited, content-free delete-by-run operation, allowed for the run's owner and tested with synthetic run ids; #156 and #167 call it when they delete a run. No conversation deletion operation.
