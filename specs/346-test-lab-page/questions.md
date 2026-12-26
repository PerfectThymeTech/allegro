---
feature: 346-test-lab-page
gate: analyze
round: 4
status: answered
---

# Implementation approval: #346

Two separate decisions, both answered by @marvinbuss himself on 2026-12-26 in
[his reply](https://github.com/PerfectThymeTech/allegro/pull/348#issuecomment-8088023425).
The Copilot app posted it.

## Q7: Implementation approval

**Question:** Do you approve the spec, plan, and tasks for implementation, as
they are at a6658be4? Approving also confirms these agent decisions: Q5: the
visual check lists the parts that later issues add as expected differences from
the images (they are out of scope here); Q6: the full project check must pass
after every task (the test command alone skips types, lint and tool tests).
Separate question Q8: does @marvinbuss himself defer the two independent reviews
of the product page to #299? Approving Q7 does not answer Q8. Answer both, for
example "Q7: approve, Q8: A".

Why it matters: implementation starts automatically once Q7 is approved and Q8
is A. No product code has changed yet.

| Option | Description |
| --- | --- |
| A | Approve: start implementation |
| B | Request changes (describe them, or name an agent decision to overturn) |

What you approve: the [spec, plan and tasks at a6658be4](https://github.com/PerfectThymeTech/allegro/tree/a6658be4/specs/346-test-lab-page).
Four tasks move the tested page into the product, show it only in Console v2,
add the missing tests for who gets which page, and correct the docs. Analyze
pass 4 found nothing open.

**Answer:** A, approved by @marvinbuss at a6658be4. He approved the design that
contains Q5 and Q6, but they were not listed for him one by one, so they stay
Copilot's decisions.

### Q8: Review deferral

**Decision:** Do you, @marvinbuss, defer the two independent reviews of the
product page to [#299](https://github.com/PerfectThymeTech/allegro/issues/299)?

**What the reviews look at:** The privacy and security review checks who can
read the conversation that stays on screen after End, when it disappears, and
that microphone and recording consent hold and nothing new is stored or logged.
The page owner review checks the roles at every entry point, and that late
events, failed cleanup and starting a new session are handled safely.

**What you accept by postponing them:** The page is merged and ships in the
package, switched off everywhere, before either reviewer has checked it.
Anything they find must be fixed before v2 is first switched on (#297) or any
affected live work, whichever comes first, and may mean rework.

| Option | Description |
| --- | --- |
| A | Defer both reviews to #299 for the product page |
| B | Finish both reviews first; implementation waits for them |

There is no recommendation on purpose. Constitution X leaves this choice to a
person, and the
[standing instruction](https://github.com/PerfectThymeTech/allegro/issues/176#issuecomment-8077649685)
doesn't list review deferrals. The earlier deferral covers only the #132 test
fixture.

Good to know:

- Why the page stays off, and how to undo it:
  [plan, Constitution Check](plan.md#constitution-check). T004 proves it before
  merge.
- Pull request reviews are never deferred.
- [#299 also asks](https://github.com/PerfectThymeTech/allegro/issues/299#issuecomment-7907602708)
  for a stricter rule on who may ask if recording is available, in its own
  change before activation. Q4 kept today's rule for this issue only, so that
  request stays open. Q4 did not mention it when it was asked.

**Answer:** A, by @marvinbuss: both reviews of the product page are deferred to
#299. Findings must be fixed before v2 is first switched on (#297) or any
affected live work starts. This covers neither merging nor switching anything on.

## Earlier decisions

[Q1 to Q4](spec.md#clarifications) were decided by Copilot under the standing
instruction. @marvinbuss confirmed them as his own in the same reply. Q5 and Q6 are agent decisions,
listed in Q7. The Q4 question is kept
[as it was asked](https://github.com/PerfectThymeTech/allegro/blob/f9831d26/specs/346-test-lab-page/questions.md).
