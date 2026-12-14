---
feature: 119-evaluation-foundation
gate: clarify
round: 2
status: answered
---

# Open questions: clarify round 2

The agent paused because these decisions need a human. Answer them from any
device (GitHub web, GitHub Mobile, VS Code, Copilot CLI, or the Copilot app):

- **On the pull request**, add one comment that starts with `@copilot`, for
  example: `@copilot Q1: A, Q2: A, Q3: A, Q4: B`.
- **In a live agent session**, answer in chat when the agent asks.

`yes` or `recommended` accepts the recommended option. You can also answer in
your own words in five words or fewer for short-answer questions. Write
`defer Qn: <reason>` to defer a low-impact clarify question.

Round 1 (placement, versioning, retention, roles, diagrams, transcripts and
tool expectations) is answered and recorded in `spec.md` under
*Clarifications*. These four questions remain after a fresh scan. Q1 and Q2
are the trade-offs left by the retention answer: identifying data is never
kept past 90 days and pinned versions never change silently, but what stays
and what a run may do with it is still open. Q3 follows from "preserve
private per-user drafts separately", and Q4 is a role that round 1 did not
cover. None of them can be deferred: they affect personal data, the data
model or roles.

## Q1: What a de-identified case keeps

**Question:** When the identifiable content of a real-personal-data case is deleted after 90 days, which fields should the remaining de-identified case keep? (FR-017)

Why it matters: the case stays in every kept version that references it,
so anything it keeps must be free of personal data, and past run results
use it to say which case was run.

**Recommended:** Option A: it keeps only fields the editor cannot fill with
caller details, so nothing identifying survives expiry without relying on
editors. Past results still show the case id, scenario tag and expected
agent, and coverage (#144) still counts it.

| Option | Description |
| --- | --- |
| A | Only structured fields: case id, scenario tag, channel, audio duration, expected agent or community, and the expiry time. The name and the expected result statement are deleted with the audio, transcript and text turns |
| B | As A, plus the case name and expected result statement. Editors must write them without personal data for real-personal-data cases, and the service cannot check that |
| C | As B, plus a short de-identified summary that the editor writes and confirms when adding the case |
| Short | Provide a different short answer (<=5 words) |

## Q2: Running a dataset version with expired cases

**Question:** May a new run pin a dataset version in which some cases have already expired? (FR-017)

Why it matters: a quality gate (#169) built on a real-personal-data dataset
loses cases within 90 days, and a run that quietly skipped them would
change its pinned input.

**Recommended:** Option A: a run never covers fewer cases than its pinned
version promises, so a gate can't pass on a shrunken set. Past runs keep
reading the version, with the expired cases marked.

| Option | Description |
| --- | --- |
| A | No. New runs refuse the version with a fixed code. It stays readable for past runs, and editors save a new version that drops or replaces the expired cases |
| B | Yes. The expired cases are not run, and the run reports them as "not run (expired)" with counts |
| C | Yes for exploratory and judge-calibration datasets, as in B. Quality-gate datasets refuse as in A |
| Short | Provide a different short answer (<=5 words) |

## Q3: Where private drafts are kept

**Question:** Where should a user's unsaved changes to a caller, dataset or judge be kept until they save them as the next shared version? (FR-006)

Why it matters: it decides whether the evaluation service stores private
drafts (with staged audio) that survive sign-out, like the configuration
drafts of #129, or whether unsaved work lives only in the screens (#130,
#131, #140) and is lost on sign-out.

**Recommended:** Option A: it keeps your round 1 answer ("preserve private
per-user drafts separately") and matches #129's one-draft-per-user model.
Staged audio needs a private place before the save anyway.

| Option | Description |
| --- | --- |
| A | The evaluation service keeps one private draft per user and asset, including staged audio. Only its owner sees it, it is never pinnable, saving turns it into the next shared version, and discarding deletes it. Real personal data in a draft follows the same access, 90-day retention and audit rules |
| B | Unsaved changes live only in the screen and are lost on sign-out. The service keeps only staged audio uploads, which are deleted after 24 hours unless a save uses them |
| C | A for datasets only, whose cases and audio build up over several sessions. Callers and judges are saved directly from the screen, as in B |
| Short | Provide a different short answer (<=5 words) |

## Q4: Who may save human ratings

**Question:** Which roles may save a human rating of a conversation for a judge criterion? (FR-005, FR-013)

Why it matters: it sets the role check on the ratings endpoint and who can
take part in judge calibration (#157). Round 1 gave testers read-only access
to callers and judges but did not cover ratings.

**Recommended:** Option B: testers listen to test conversations and read
verdicts, so they are the natural raters. A rating holds only a verdict or
score and references, so it adds no personal data. Rating a
real-personal-data case still needs the administrator or personal-data
reader role, because rating requires hearing it.

| Option | Description |
| --- | --- |
| A | Editors (`Configuration.Manager`) only |
| B | Editors and testers. Rating a real-personal-data case also needs the administrator or personal-data reader role |
| C | A new dedicated rater role, assigned to no one by default (another reviewed `Initialize-Identity.ps1` change) |
| Short | Provide a different short answer (<=5 words) |
