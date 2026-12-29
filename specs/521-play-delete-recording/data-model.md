# Data: remembered recordings

Nothing changes on the server. The browser stores one new entry in `localStorage`:

- **Key**: `caller-lab-recordings:<origin>:<actor_ref>`. `actor_ref` is the tester's
  object ID from Entra, used the same way by Agent Studio.
- **Value**: a list with at most ten entries, newest first. Each is a `Remembered recording` with `id` (`t_` and 32
  hexadecimal digits) and `at` (start of the session as the browser saw it, in
  milliseconds). Nothing else.

| Shown | From |
|---|---|
| Length and state | the answer of the server, never stored |
| Date and time | `at`, in the tester's time zone |
| Day of deletion | `at` plus 30 days, in the tester's time zone |

Integrity: Every read checks the form of the value and drops what doesn't fit, what is older than 30 days and what is beyond ten. Every change reads the stored list first, so two browser tabs keep each other's entries. When the page opens, it removes the expired entries under every key of this origin, also those of other testers. An ID gives no right: the server checks the owner each time. If the browser refuses to store, the page keeps the current recording in memory.

Transition: A recording goes from waiting to ready, incomplete, not stored or not found. An entry is added when the server accepts the request to record. It leaves after a **Delete** that the server confirmed with 204, after 30 days or when an eleventh pushes it out, never because of a 404. No existing data has to be moved.
