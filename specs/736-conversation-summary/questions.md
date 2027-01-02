---
feature: 736-conversation-summary
gate: analyze
round: 1
status: answered
presentation_id: P736A1
---

# Open questions: analyze round 1

**Answered** by @marvinbuss in [this comment](https://github.com/PerfectThymeTech/allegro/pull/751#issuecomment-8306319256): Q12: A, all eight findings, without a judge stopping a running summary and without the second try, with a limit of 650 new lines of product code.

An independent review agent read the design at `8aa8eccc`: **OK after changes**, four MEDIUM and two LOW
findings, none critical or high. My own check of the design added E1 and C1. Nothing of this is changed
yet, and no code is written. Presentation ID: **P736A1**

- **On the pull request**, add one comment, for example `@copilot P736A1 Q12: A`.
- **In a live agent session**, answer in chat when the agent asks.

A short answer of your own may have up to ten words, for example `Q12: A without P6`. Approval is a
separate question, after the changes and a new check.

### Analysis scan

```json
{"revision": "commit:db5878329f06ae6da5b5e728bbad01075bc665aa", "pass": 1, "finding_ids": ["P1", "P2", "P3", "P4", "P5", "P6", "E1", "C1"]}
```

```json
{"gate": "analyze", "revision": "commit:db5878329f06ae6da5b5e728bbad01075bc665aa", "presentation_id": "P736A1", "ready_ids": ["Q12"], "prior_ids": ["P736C1"]}
```

## Ready

## Q12: Findings of the privacy review

**Question:** How should I follow up on the independent privacy review and the two small gaps that I found? (P1 to P4 MEDIUM; P5, P6, E1 and C1 LOW)

Why it matters: you asked for this review before you approve, and P1 means that switching off wouldn't hide a summary that should never have been stored.

**Recommended:** Option A: all changes are small, and they make the design safer or more honest. I estimate 10 to 15 more lines of product code, on top of the 608 counted.

| Option | Description |
| --- | --- |
| A | Fix all issues: small changes to the spec, plan and tasks for all eight, as listed below |
| B | Fix highest severity issues: only P1 to P4. The four LOW ones stay open until you accept each with a reason or ask for its fix |
| C | Commit a summary of findings: only write them into SECURITY-REVIEW.md. All stay open, so the design can't be approved yet |
| Short | Your own resolution (10 words or fewer) |

| Finding | What is wrong | Change with A |
| --- | --- | --- |
| [P1](plan.md#impact-and-recovery) (MEDIUM) | Switching off stops new summaries, but stored ones stay readable and exportable for up to 90 days. The plan also says wrongly that nobody can delete one: the runbook has an exceptional deletion. | While the setting is off, the runtime also sends no stored summary, with a test. The plan links the exceptional deletion and says that backups keep a summary until they end. |
| [P2](https://github.com/PerfectThymeTech/allegro/blob/8aa8eccc/specs/736-conversation-summary/spec.md#user-story-3---nothing-personal-is-kept-priority-p1) (MEDIUM) | The spec promises that nothing personal is kept, but a name can pass the check, and so can a spelled-out e-mail address or a sensitive reason such as an illness or a debt. | The spec says what is removed for certain and what is only asked of the model, and names these gaps. The second review counts how many test summaries have a name. |
| [P3](plan.md#who-can-see-what-and-for-how-long) (MEDIUM) | The model service may keep flagged text for its abuse monitoring, although the request asks it to store nothing. Live agents and judges have this today. | The plan says so, and the status of the account is checked before the switch. |
| [P4](plan.md#who-can-see-what-and-for-how-long) (MEDIUM) | The text of a conversation expires after 1 day, but its summary stays 30 or 90 days for every editor. The plan doesn't say so. | The plan and the security page say it. |
| [P5](data-model.md#log-entry) (LOW) | Who has access is described inexactly, and the log entry would carry the usual correlation and trace ids, which can link it to other entries of the conversation. | The plan names the runtime, the console and open pages. The log entry gets an id of its own and no link to the conversation. |
| [P6](plan.md#impact-and-recovery) (LOW) | Nothing tells an editor that a model wrote the summary, and that it can be wrong or steered by the caller. | One short note on the card, and a row in the table of threats. |
| [E1](plan.md#constitution-check) (LOW) | The Constitution Check doesn't have the result of the privacy review yet. | The plan names the result and the follow-up. |
| [C1](tasks.md#phase-6-finish) (LOW) | No task names FR-014, the second privacy review before the switch. | The last task hands the second review over to #297. |

Depends on: none. Covers: P1 to P6, E1 and C1, with their links above.
Scope, premises and consequences: With A or B, I change the documents, let the same reviewer look at the changes, and check the whole design again. Then I ask for your approval. The reviewer couldn't check the real settings in `int` (abuse monitoring, backups, log retention, access to the database), nor how often the model lets a name through.

## Settled

- Q1 to Q6 were answered by @marvinbuss in [this comment](https://github.com/PerfectThymeTech/allegro/pull/751#issuecomment-8305593810). The [questions as asked](https://github.com/PerfectThymeTech/allegro/blob/25cd9c1b/specs/736-conversation-summary/questions.md) and the [spec](spec.md#clarifications) keep them.
- Q7 to Q11 are decisions of the agent, listed in the [ledger](gates.md#history). You confirm them with the approval.
