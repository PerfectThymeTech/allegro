# Research: The end of a voice call shows the right result and every word

All observations come from the tests' stand-ins on `152d674`; the
[specification](spec.md) lists them. No real voice call was made for this fix.

## Decision: end first, store afterwards

The first ending is set in one step without a wait. Whatever comes later finds
the call over.

Rejected:

- **Set the result first, but let the call wait for the storage.** This corrects
  the result, but both sides and all places stay open until the storage answers.
  Answer Q2 decided against it.
- **Ignore errors while the last parts are stored.** Every way to end the call
  would need its own exception, and **End call** would still replace the result.
- **A limit for storing the last parts.** Parts could be missing without a note
  on the page. Answer Q2 decided against it.
- **Store the result first and the parts later.** Nothing is stored after the end
  of a call today, so a page never shows an ended call that still grows. Changing
  this would need more than this fix.

## Limits that stay

- If the app restarts before everything is stored, the call shows as interrupted
  and the waiting parts are lost.
- Another instance of the app can't know that a call is over while nothing about
  it is stored. **End call** there gives "cancelled". A stored field would close
  this gap, and answer Q2 decided against one.
- If the live version can't be read at the end of a call, its first answer counts.
- A start whose greeting can't be stored within a minute ends then and gives its
  places back. The person sees the refusal only when the storage answers again,
  because its outcome is stored first. This was so before and also counts for
  written conversations.
- At the edge of a part that is cut off, the words can be a few off, as for an
  interruption in #363.
- Quality runs call with voice callers since #517. They store their parts beside
  the call too, with the way in which a run already waits to store its results.
  The rules of #513 stay: **Cancel run** or a new live version before the call is
  stored makes it "cancelled", because it stops the whole run. A part that the
  storage refuses for good gives "not stored", not a missing part.
