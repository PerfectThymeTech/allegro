# Research: Latency of turns in conversation records

Each decision was checked against the code on `main` on 2026-12-26. Sizes and
errors were measured with short scripts that aren't part of the change.

## R1 Storage: one histogram for each kind of turn

- **Decision:** 38 counts for each kind (voice, text) and the number of estimated
  turns. A kind without turns isn't stored.
- **Rationale:** the issue decides this. Counts can be added up, so percentiles
  over many conversations are computed over turns.
- **Rejected:** single turns (the issue excludes them, and size would grow);
  percentiles in each record (they can't be combined); a sketch library (new
  dependency).

## R2 Steps

- **Decision:** 36 steps of equal ratio from 100 to 60,000 ms, one step below
  100 ms and one for 60,000 ms and more. The limits are literal numbers in the
  code, the same for voice and text. A percentile is found by nearest rank and
  reported as the geometric middle of its step. The two outer steps report 50 and
  60,000.
- **Rationale:** the largest measured error over all whole milliseconds from 100
  to 60,000 is 9.41 percent. 60 seconds is also the longest time that an agent
  may work on a turn.
- **Rejected:** fewer steps (more than 10 percent off); steps of equal width (far
  more counts for the same accuracy); computing the limits at start (rounding
  could differ, and the limits must never change by accident).

## R3 Recognizing other steps

- **Decision:** the record stores `steps: 1` with the counts. This code accepts
  only version 1. Another version is an invalid record: the read fails with
  `503`, as for every unknown stored value, and nothing is added up.
- **Rationale:** a wrong number would be worse than a failed read. Whoever changes
  the steps adds version 2 and decides how to read version 1.
- **Rejected:** storing all limits in each record (about 200 bytes more, same
  effect); ignoring other versions silently (percentiles would miss turns).

## R4 Where the times come from

- **Decision:** `TurnTiming` in `services/turn_timing.py` runs for every turn,
  also when the client didn't ask. Its total for turns that end as `completed` is
  counted, together with its `estimated` mark.
- **Rationale:** nothing is measured a second time, and the record matches what
  the Test Lab shows. Interrupted and failed turns have another end reason.
- **Order:** for text, a turn completes before its record is saved. For voice,
  timing finishes before the record ends after a stop and after a goodbye, but
  not after a lost client or a failure. The plan changes that order.
- **Rejected:** reading `test.turn` from the log (the log isn't a data source for
  records); measuring in the record writer (a second measurement).

## R5 Both release orders

- **Decision:** the runtime returns `latency` only for `Prefer: turn-latency`.
  The console always sends it.
- **Rationale:** today's console refuses unknown fields, so a newer runtime must
  not send them unasked. Today's runtime ignores unknown headers, so a newer
  console can always ask. `Prefer` is made for this
  ([RFC 7240](https://www.rfc-editor.org/rfc/rfc7240)): a server ignores
  preferences that it doesn't know.
- **Rejected:** sending the fields always and releasing the console first (an
  older console would fail with a newer runtime); a query parameter (today's
  runtime answers `400`); a new endpoint (excluded); a private header (the
  standard one does the same).

## R6 Room in the record

- **Decision:** event rows get 1 KiB less, and a count stops at 999,999,999. An
  older text record whose rows already use that room gets no timing.
- **Rationale:** both kinds with counts at the maximum take 949 bytes. The fixed
  part of a record has 5 KiB, but with the longest possible ids and numbers it
  already needs 5,444 bytes. Timing therefore needs its own room.
- **Effect:** a record is marked truncated at most 1 KiB (about 4 percent of the
  room for rows) earlier. Its counters stay exact.
- **Rejected:** taking it from the 5 KiB (the largest record could pass 32 KiB);
  dropping rows that are already stored (loses data).

## R7 Record version

- **Decision:** `schemaVersion` stays `1.0.0`; only the contract becomes 1.1.0.
- **Rationale:** both applications accept only that literal. A new value would
  break older consoles and stored records. The field is optional, and `steps` has
  its own version.
- **Rejected:** `schemaVersion: 1.1.0` for new records (breaks both sides).

## R8 Going back to an older runtime

Today's runtime refuses unknown stored fields. With a record that holds timing:

| Operation of the older runtime | Result |
| --- | --- |
| Detail of this record, or a list page that contains it | `503` |
| Totals filtered by revision, community, agent or tool | `503` if it is in the range |
| Other totals, live | Work, without timing |
| Continuing or closing this text conversation | The conversation works; its record isn't updated |

The same applies for a moment while old and new replicas run side by side. The
records expire on their own. Going forward again solves it at once.

- **Rejected:** storing timing in a second document (an extra write, excluded by
  the issue); releasing a tolerant reader first (a second release for data that
  doesn't exist yet, because recording is off everywhere).
