# Data Model: A small clock correction doesn't end a test session

Nothing is stored. These values live in memory, except for the log entry.

## SteadyClock

One per application, for test sessions.

| Field | Meaning | Rule |
| --- | --- | --- |
| `skew` | Allowed clock skew, from the existing setting | Zero to one second |
| `now` | System time at the last reading | UTC |
| `tick` | Elapsed-time clock at the last reading | Finite, never goes back |
| `highest` | Latest time given out | At most `skew` ahead of the system time |

A reading is **refused** if one of these holds:

- `tick` isn't finite or went back.
- The system time and `tick` moved apart by more than `skew` since the last
  reading, in either direction.
- The system time is more than `skew` behind `highest`.

A refused reading gives out the system time, starts again from it, and is
reported once. Every other reading gives out the later of `highest` and the
system time. A difference of exactly `skew` is allowed.

## ClockRefusal

The log entry for a refused reading.

| Field | Rule |
| --- | --- |
| `event` | `test.clock.refused`, level warning |
| `error_code` | `test_clock_unavailable` in the management application, `clock_unavailable` in the runtime |
| `mode` | Left out; the entry doesn't belong to a session |

## AdmissionWindow

| Field | Rule |
| --- | --- |
| `deadline` | The earlier of the signed deadline and the runtime's own start plus ten seconds |
