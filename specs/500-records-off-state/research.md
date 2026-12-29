# Decisions: records that are switched off

The issue decides the new code, the status, the empty state and the rule for insights.
These decisions fill in the rest.

## 1. A new version of the contract

**Decision**: 1.2.0, a complete copy in this directory, published to `code/contracts/`.

The published contract lists all error codes and must equal an approved source, byte for
byte. Issue 350 made 1.1.0 the same way.

**Rejected**: editing the 1.1.0 file of issue 350, because a feature never changes the
directory of another one. A new status or a header, because the issue keeps 503.

## 2. One empty state for the whole Overview

**Decision**: one card in place of all cards that need records, and no time range.

**Rejected**: the same sentence in every card, because the issue wants it said once. An
empty state in only the first card, because the others would be empty without a reason.

## 3. The first "off" is enough

**Decision**: the Overview counts as off when either of its two reads says so.

The live read and the figures answer at different times. Waiting for both would show red
errors for a moment.

**Rejected**: a separate read that asks only for the state, because it adds load and a
third answer that can disagree.

## 4. The Overview comes back by itself, Conversations when opened

**Decision**: the timers of the Overview keep running while records are off. Conversations
reads when it is opened, as today.

**Rejected**: a new timer on Conversations, because the list has none today and switching
records on is rare.

## 5. An incomplete page fails the whole calculation

**Decision**: treat it as numbers that can't be read, not as a rule that ran out of time.

**Rejected**: skipping only that rule. A skipped result is kept for an hour, and the issue
says to keep nothing.

## 6. A console without a runtime stays as it is

**Decision**: only the code `records_off` leads to the empty state.

**Rejected**: treating a missing connection the same way. It can be a mistake in the
configuration, and the issue names only the missing record store.
