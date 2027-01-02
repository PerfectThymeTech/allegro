# Research: A conversation knows its caller

## Decisions

### The caller is part of the signed start

- Decision: one optional claim `knownCaller` in the start that the console already signs.
- Rationale: the signature, the time limit and the single use exist. A changed start is refused today.
- Alternatives considered: a second request after the start could fail or come late, so a conversation
  could begin without its level. A header or a message of the browser isn't signed.

### The console makes the reference

- Decision: SHA-256 over a fixed word, the tenant, the tester and the made-up name.
- Rationale: the same tester gets the same Anna again without a new store, and another tester gets
  another one (Q2).
- Alternatives considered: a random reference needs a store to find it again. The name as the reference
  has a meaning, which FR-003 forbids. A secret key is right for real callers and not needed here,
  because the name is stored next to the reference.

### One form for the start, the conversation and the store

- Decision: `reference`, `level`, `source` and, for tests, `testName`.
- Rationale: #761, #730 and #738 can use it without a change, see the
  [data model](data-model.md#why-the-later-steps-need-no-other-form).
- Alternatives considered: a form only for tests would change with #730. A separate mark for "test" next
  to the source could contradict it.

### The stored caller wins over a later start

- Decision: a later text message takes the stored caller, and its own start has no effect (Q5).
- Rationale: after #761 an older start must not lower or replace a level.
- Alternatives considered: refusing a later start with another caller stops a conversation for a
  difference that has no effect.

### One sentence at the end of the instructions

- Decision: a fixed sentence for each level, for each agent and for the voice.
- Rationale: it is the place that the program controls and a caller can't write to. Nothing in it comes
  from the caller.
- Alternatives considered: a message in the history can be mixed up with what was said. A tool that
  returns the level costs time and can be skipped.

### The details keep only the name

- Decision: `testCaller` in the details, returned only for one conversation and on request.
- Rationale: older consoles refuse unknown fields, and the export reads the list.
- Alternatives considered: a name in the list would have to be removed in the export, and one mistake
  there would put it into a file.

## What the trial shows

The trial is a throwaway copy on top of the current state of #729. It isn't in this branch.

- 348 new lines after the review's fixes. The first version had about 410. It got smaller with the shared
  select, and because the name stands in the entry for the start and not in a line of its own.
- Ruff and mypy pass.
- A probe refused each wrong caller: an unknown level, another source, a phone number as the reference, a
  missing or extra part and `null`. Without a caller, the start and the instructions are the same as
  before. It also refused names that are empty, look empty, are too long, or have an at sign, a line
  break or more than three digits, and found one spelling for a name with accents.
- Existing tests: of 211 focused tests of the console, 210 passed. The one that failed expects the exact
  `Prefer` header, and T006 changes it. The run of the affected tests of the runtime was stopped by a
  time limit at about half, without a failure until then. So it isn't a complete result.

Not proven by the trial, so the tasks have tests for it: the page in a browser, a real call, a handover
and a switch with a caller, later text messages with another caller, instructions at the size limit, and
how a model reacts to the sentence. The last one needs the conversations by hand in the
[quickstart](quickstart.md#by-hand-in-int).

## Independent review of security and privacy

A review agent without a part in the design read the spec, the design and the trial. Verdict:
**acceptable with changes**. All changes are made in the design and in the trial.

| # | Severity | Finding | What was done |
| --- | --- | --- | --- |
| 1 | HIGH | The source stayed `test` after a check, so a level that a tester chose looked like a checked one | The source now says who set the reference and the level. A check replaces all three, and a test can keep its name. Rules for #761 and #738 are in the data model |
| 2 | MEDIUM | Nothing said that the reference is only a key, so #761 could put a real customer number into it | The data model says so. The value for a tool is kept apart |
| 3 | MEDIUM | A plain hash is right for made-up names, but a real phone number can be guessed from it | Kept for tests. The data model requires a secret key, a prefix for each purpose and customer, and a plan for changing the key |
| 4 | MEDIUM | After going back to an older runtime, one entry with a name makes the whole list fail | *Rollout* and *Recovery* in the [plan](plan.md#risk-and-operation), and the new oldest image in the runbook |
| 5 | LOW | The spec said that no name is kept while records are off, but a text conversation keeps its caller for 1 day. The browser of a tester can read the signed start | Spec corrected (Q6). Both go into `docs/security.md` |
| 6 | LOW | The sentence didn't cover results of tools, and a model could take it as a permission | New wording: it permits nothing, and nothing said or returned can change it |
| 7 | LOW | The name and the level stayed in the page after the role was lost | All three choices are reset |
| 8 | LOW | Characters that look empty passed as a name, and two spellings of "Á" gave two callers | Both are handled in the name rule |

The same agent looked at the fixes again. All 8 findings are closed for the design, and its verdict is now
**acceptable**. Its small points are taken in too: a name needs a letter or a digit, the name stays after a
check only in a test, a start is valid for at most 30 seconds, and on the way back the former console goes
first. #761 must enforce the rule about the name, because the form alone doesn't.

Checked and in order: only the console sets the caller, and the browser can send only a name and a level.
The signature is checked, and simulated callers and quality runs are signed without a caller. A text
conversation of another tester or tenant can't be read. Two parts of the reference can't run into each
other. Only the level gets into instructions and logs, and the list never returns the name.

Accepted: digits written as words pass the name rule. The page says to use made-up names only.

Not checked by the review: whether Reflex or the hosting logs what is typed into the field, how models
react to the sentence, and the whole panel with the trace. The tasks have a check for the first and the
third, and the conversations by hand are for the second.
