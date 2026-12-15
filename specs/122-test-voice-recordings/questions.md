---
feature: 122-test-voice-recordings
gate: clarify
round: 1
status: answered
---

# Open questions: clarify round 1

The agent paused because these decisions need a human. Answer them from any
device (GitHub web, GitHub Mobile, VS Code, Copilot CLI, or the Copilot app):

- **On the pull request**, add one comment that starts with `@copilot`, for
  example: `@copilot Q1: A, Q2: yes, Q3: B, Q4: A, Q5: A`.
- **In a live agent session**, answer in chat when the agent asks.

`yes` or `recommended` accepts the recommended option. You can also answer in
your own words in five words or fewer for short-answer questions. Write
`defer Qn: <reason>` to defer a low-impact clarify question.

Q2 to Q5 are the open questions from the issue. Later rounds will cover the
remaining scope questions (for example, whether this feature builds the
dataset copy operation, and how deleting an owning run reaches recordings
while runs don't exist yet).

## Q1: Disclosure line and switch on the Test page

**Question:** Should the Test page, in Speech mode and before a session starts, show one 12 px `--fg-subtle` line with an info icon directly above the Start and mute controls, followed on the same row by a "Record this session" switch, with the switch disabled during the session and the line then reading "This session is recorded." or "This session is not recorded."? (FR-009, FR-010, User Story 1)

Why it matters: this is the only screen this feature builds, and testers must
see at a glance, before the microphone opens, that they are recorded and how
to decline.

**Recommended:** Option A: it follows the issue's *Expected visuals or UX*
(one subtle line with an info icon above the controls, plus a `role="switch"`
"Record this session"), keeps the notice next to the action that opens the
microphone, and tells the tester during the call which state applies.

| Option | Description |
| --- | --- |
| A | One line with an info icon above the Start and mute controls, the switch on the same row (wrapping below it on narrow screens); during a session the switch is disabled and the line states whether this session is recorded |
| B | The same line and switch, but both hidden once the session starts (no in-call state) |
| C | A confirmation dialog after Start and before the microphone opens, with the notice and a "Record this session" checkbox |
| Short | Provide a different short answer (<=5 words) |

**Answer** (@marvinbuss, PR comment 7733573744): A. In Speech mode, the info line and the "Record this session" switch sit above Start and mute and wrap on narrow screens; the switch is disabled during the session and the line shows whether recording is active.

## Q2: Recording default on the Test page

**Question:** Should Test page voice sessions be recorded by default, with the notice and a switch to turn recording off, or only when the tester turns recording on? (User Story 1, scenario 1)

Why it matters: the default decides how many tester voices are stored and
which consent model the jurisdictional review must approve.

**Recommended:** Option A: the notice appears before the microphone opens and
declining takes one action, which matches the issue's proposal; simulated
callers and quality runs record without a human voice either way.

| Option | Description |
| --- | --- |
| A | On by default, with the notice and the switch to turn it off for the session |
| B | Off by default; the tester turns it on for each session (opt-in) |
| C | The Test page never records; only simulated caller and quality runs are recorded |
| Short | Provide a different short answer (<=5 words) |

**Answer** (@marvinbuss, PR comment 7733573744): B. Off by default on the Test page; the tester opts in explicitly for each session before the microphone opens, with no carry-over to the next session. Production stays out of scope.

## Q3: Who may play recordings

**Question:** Who may play a recording and read its peaks: only the owner for Test page recordings, and any user with the tester or editor role for simulated caller and quality run recordings? (FR-018, User Story 4)

Why it matters: a tester's voice is personal data, and the access rule sets
the disclosure text, the role checks and the tests.

**Recommended:** Option A: a Test page recording holds one person's voice, so
only that person plays it; simulated and quality runs hold synthetic voices
that the team reviews together.

| Option | Description |
| --- | --- |
| A | Test page: owner only. Simulated caller and quality runs: any tester or editor of the environment |
| B | Owner only for every source (runs are owned by the user who started them) |
| C | Any tester or editor of the environment for every source |
| D | Test page: owner and editors. Simulated caller and quality runs: any tester or editor |
| Short | Provide a different short answer (<=5 words) |

Deletion stays with the owner in every option (User Story 6); deleting a run
deletes its recordings.

**Answer** (@marvinbuss, PR comment 7733573744): A. Test page playback and peaks are owner-only; simulated caller and quality run recordings and peaks are available to the environment's testers and editors. Owner deletion and owning-run deletion still apply.

## Q4: Retention period

**Question:** How long should a recording be kept before it is deleted automatically? (FR-021, User Story 6)

Why it matters: retention is one of the rules the constitution requires
before any audio is kept, and it appears in the disclosure line.

**Recommended:** Option A: it matches the 30-day retention of test text
conversations, so testers and reviewers have one rule to remember, and an
owner or run deletion can still remove a recording earlier.

| Option | Description |
| --- | --- |
| A | 30 days after the recording starts, or earlier when the owner or the owning run deletes it |
| B | 7 days after the recording starts, or earlier on deletion |
| C | 14 days after the recording starts, or earlier on deletion |
| D | As long as the owning run exists, at most 90 days |
| Short | Provide a different short answer (<=5 words) |

**Answer** (@marvinbuss, PR comment 7733573744): A. Recordings expire 30 days after the recording starts, or earlier on owner or owning-run deletion.

## Q5: Downloads

**Question:** Should users only stream recordings for playback, or also download them as audio files? (FR-017)

Why it matters: a download leaves the environment's controls (retention,
audit, deletion), which widens the exfiltration threat.

**Recommended:** Option A: playback covers every consumer in the issue
(#155, #156, #158, #167), and the dataset copy (#158) stays inside the
environment.

| Option | Description |
| --- | --- |
| A | Playback only; no download in this feature |
| B | The owner may download their own recordings; others play only |
| C | Anyone who may play a recording may also download it |
| Short | Provide a different short answer (<=5 words) |

**Answer** (@marvinbuss, PR comment 7733573744): A. Streaming playback only; no file downloads.
