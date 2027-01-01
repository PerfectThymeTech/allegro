# Data model: A refused voice start gets a second attempt

No stored field, format or allowed value changes. The record of a running call already counts
its attempts and knows settled ones without confirmation. What is new is one allowed step.

Integrity: The step is allowed only if all of these hold, and the store checks them in the same write: it is a voice attempt; the call hasn't ended; the open attempt is the one that the runtime names; it is the first voice attempt of the call; and it has no session of the service. Every other second open attempt stays refused, and so does a third one.

Transition: No migration is needed. Records written before the change stay valid, and the version before the change can read the new ones, because such a state was already valid when a call was released.

## The step

| Field of the voice resource | After the first failure | After the step |
| --- | --- | --- |
| `ResourceProgress.attempted` | n | m, the next number of the call |
| `ResourceProgress.settled` | 0 | n |
| `ResourceProgress.settlement_ref` | empty | a reference that begins with `released-unconfirmed-` |
| `ResourceProgress.attempt` | the first | the second, without a session yet |

The service never sends its message that a session is closed for the first attempt, so nothing
claims that it did.

## States of a start

| State | Next |
| --- | --- |
| First attempt open | session begun; or failed, then the step above or the end of the start |
| Second attempt open | session begun, or end of the start |
| Second attempt stored, but never sent | settled at once as unconfirmed, after the end of the call is stored |
| Session begun | the normal end settles the attempt with the service's message, as today |
| End of the start | the release of the call settles the open attempt as unconfirmed, as today |

If the runtime doesn't know after reading the record again whether the step was stored, nothing
is sent and the start fails. The release or, if that can't settle it, the sweep then frees the
slot, as today after an unknown write.
