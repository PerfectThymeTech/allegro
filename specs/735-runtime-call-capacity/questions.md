---
feature: 735-runtime-call-capacity
gate: clarify
round: 1
status: answered
presentation_id: P735C1
---

# Open questions: clarify round 1

Presentation ID: **P735C1**

Answer on the pull request with one comment that starts with `@copilot`. To
accept all four recommendations:

`@copilot P735C1 Q1: yes, Q2: yes, Q3: yes, Q4: yes`

You can also name a letter, for example `Q2: B`. Questions you leave out stay
open. These answers don't approve the implementation; that is a separate question
after the plan.

## Ready

## Q1: Speed of the database

**Question:** How fast should the stand-in for the database answer?

Why it matters: All calls write the same record, one after the other. So this time can decide at how many calls the writes collide. I found no time measured in `int`, neither in `docs/capacity.md` nor in the issues I read. So the criterion "as slowly as in `int`" can't be met for the database yet.

**Recommended:** Option A: 10 ms for a read and 30 ms for a write. Microsoft names these as the upper bounds it aims for with this kind of database, but doesn't guarantee them. The table marks them as an assumption.

| Option | Description |
| --- | --- |
| A | 10 ms for a read and 30 ms for a write ([Microsoft](https://learn.microsoft.com/en-us/azure/cosmos-db/throughput-serverless)), marked as an assumption. The command can take other times later, for example measured ones. |
| B | You read the real times from the Azure metrics of the database in `int` and add them to your answer, for example `Q1: read 5, write 12 ms`. |
| C | The implementation waits until the runtime logs these times in `int`. That needs another issue first. |
| Short | A different short answer (at most 5 words) |

Depends on: none. Covers: FR-006 in the [spec](spec.md).

## Q2: Processor and memory

**Question:** Should the runtime get only half a processor and 1 GB during the measurement, as in Azure?

Why it matters: In Azure, one copy has half a processor. With a whole one, the sound could stay on time for more calls than a real copy can carry.

**Recommended:** Option A: half a processor and 1 GB. This comes closest to a real copy. A processor in Azure can still be faster or slower, so the table names the computer.

| Option | Description |
| --- | --- |
| A | Yes, half a processor and 1 GB. Where a computer can't limit them, the command says so and measures without the limits. |
| B | No, the whole computer. The table shows the processor time, and the reader works out what half a processor would carry. |
| C | Both, one after the other. The run takes about twice as long. |
| Short | A different short answer (at most 5 words) |

Depends on: none. Covers: FR-007 in the [spec](spec.md).

## Q3: When a number of calls counts as carried

**Question:** Which limits must a step keep, so that the result says "one copy carries this many calls"?

Why it matters: The issue asks how many calls one copy can carry, but names no limits. Without them, everyone can read the table differently.

**Recommended:** Option A: limits for lost calls, late sound and added time. The two times are my proposal, not measured values. They are easy to change after the first results.

| Option | Description |
| --- | --- |
| A | No call is refused or ends too early, 99 % of the pieces of sound are at most 0.1 seconds late, and the runtime adds at most 0.5 seconds to 90 % of the answers. |
| B | Only this: no call is refused or ends too early. The delays are shown without a limit. |
| C | No limits. The table shows the numbers, and you decide. |
| Short | A different short answer (at most 5 words) |

Depends on: none. Covers: FR-008 in the [spec](spec.md).

## Q4: Seeing whether it got worse

**Question:** Should the command itself compare a run with an earlier one?

Why it matters: You want to run it again after a change and see whether it got worse. That only works on the same computer, so the table in `docs/capacity.md` isn't enough for everyone.

**Recommended:** Option A: the command shows both results side by side. Then nobody has to compare many numbers by eye.

| Option | Description |
| --- | --- |
| A | Yes. The command saves each result in a file. Given an earlier file, it shows the old value next to the new one and warns when the computers differ. It never fails because of a difference. |
| B | No. The command prints the table, and you compare it by eye with an earlier one. |
| C | Yes, and the command fails when a value is more than 20 % worse. |
| Short | A different short answer (at most 5 words) |

Depends on: none. Covers: FR-009 in the [spec](spec.md).

## Not questions, but tell me if they are wrong

- **Times of the models:** `docs/capacity.md` has times for a handover (2.89 s for half, 4.11 s for 90 %). For the rest I take times from `int` in other issues: 1.6 s without a handover (#674) and about 1.4 s for the voice (#587).
- **Start of the calls:** they start one after the other within a few seconds, not all at once.
- **Computer of the first results:** the one on which I work (4 processors, 16 GB). You can run the command again on yours.
- **Records** of the conversations are on, as in `int`. Recording of sound is off.

## Presentation record

```json
{"gate": "clarify", "revision": "commit:bb07aea23d98d8203150a3fd3e390edd3726a897", "presentation_id": "P735C1", "ready_ids": ["Q1", "Q2", "Q3", "Q4"], "prior_ids": []}
```

## Settled

@marvinbuss [answered](https://github.com/PerfectThymeTech/allegro/pull/753#issuecomment-8305674657) all four on 2027-01-02, for this presentation:

- Q1: read 20, write 30 ms, with the spread of `int` (140 ms for one write in a hundred). Covers: FR-006.
- Q2: A. Covers: FR-007.
- Q3: A. Covers: FR-008.
- Q4: A. Covers: FR-009.
