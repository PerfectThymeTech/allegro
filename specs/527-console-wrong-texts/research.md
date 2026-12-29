# Decisions: Try a new simulated caller, and correct six wrong texts in Console v2

## Why a new caller can't be tried

Measured on 2026-12-29 in a browser with the synthetic host, with code that was removed
again:

| Step | Today | With a keyed `rx.memo` reader |
| --- | --- | --- |
| Open the page | The panel opens | The panel opens |
| **New caller** | "Loading…" stays | "no conversation yet" |
| **Save** | "Loading…" stays; "1 text caller" stays | The number is right |
| **Try one call** | Nothing happens | The conversation starts |

`open_panel` ran once per visit today. Reflex puts the effect behind `on_mount` into the
surrounding component, so a new `key` on the element itself doesn't run it again. The key
of an `rx.memo` component does. The fault is wider than the issue says: "Loading…" also
stays after switching to another stored caller. The number of callers (fault 2) has the
same cause.

**Decision**: a keyed `rx.memo` reader for both, and the ID goes with the event.
**Rejected**: only passing the ID, as the issue suggests, because the event still wouldn't
run. **Rejected**: starting the read from each place that changes the selection, because the
state of the list would have to know the states that build on it, and a new place could
forget it.

## One count for all pages

`share()` in `services/run_summary.py` already feeds all pages except one sentence in
"Latest run", which counts by itself. The rule changes there once, and that sentence uses
it too. An error still counts as not passed, if a judge that can block a release applies to
the conversation. Otherwise a run without a verdict could still say "0 of 1 passed".
**Rejected**: a correction in `state/quality.py`, as the cause in the issue suggests, because
the other pages would keep the old number.

The rates of single judges are another number: they count the conversations that the judge
scored. They stay, because the thresholds use them.

## No page says 0% without a verdict

Quality already shows "–" when nothing counts, for example after a cancelled run. The same
sign is used now. **Rejected**: hiding the row "Pass rate", because the numbers beside it
would move and `components/quality.py` would need a change that isn't necessary.

## Advisory failures as an addition

A conversation keeps its standing and also carries the advisory judge that failed it.
**Rejected**: a new standing "advisory", because every count and the comparison with the
live version would have to know it. **Rejected**: a list of all judges that failed, because
rows name one judge today.

## Formatting with the rules of Test Lab

The server already turns an answer into a tree of listed elements, and Test Lab already
draws it safely. Both are reused, and the drawing part moves into a script that both pages
load. **Rejected**: a second copy, because a later security fix could miss one.
**Rejected**: HTML made on the server and `rx.markdown`, because the rules of Test Lab
would not apply there, such as the one that no image loads by itself.

## Names of a draft's agents

The console can't read a tested draft by its ID as it reads a published version. The issue
asks for the names of the live version. They aren't cached, because another version can be
live a minute later. **Rejected**: storing names in the record, because the format would
change.
