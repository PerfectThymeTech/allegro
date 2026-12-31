# Research: No long pause after the first sentence of an answer

## R1. What holds the rest back

**Decision**: Remove the wait for GPT-Live's confirmation before the first piece of the rest.

**Rationale**: A trial with the scripted voice measured when the finished rest was given:

| First word after | Confirmation after | Rest given after |
| --- | --- | --- |
| 0.0 s | 0.0 s | 0.06 s |
| 0.0 s | 1.0 s | 1.00 s |
| 0.8 s | 0.5 s | 0.82 s |
| 0.0 s | never | 2.06 s |
| 0.8 s | never | 2.82 s |

The confirmation says that GPT-Live accepted the text, not that it spoke it. So it protects nothing
that the first word doesn't already show. With the wait removed, the rest followed the first word at
once in the same scripted call, both with a late and with a missing confirmation.

**Alternatives considered**:

- A shorter limit than 2 seconds: still a pause without a use.
- Giving the rest before the first word: the order would depend on GPT-Live, against FR-005.
- More pieces while the agent writes, or a longer first part: left out by Q1.

## R2. How to see our share of a pause

**Decision**: One new log value, the time from the finished answer until the voice got the rest.

**Rationale**: `pause_seconds` alone can't tell who caused a pause. With the new value it can
(see the [contract](contracts/turn-log-fields.md#how-to-read-a-long-pause)).

**Alternatives considered**: Logging the confirmation time. After this change nothing waits for it.

## R3. Which silence is the pause

**Decision**: The longest silence from the moment the rest was given until its words are heard.

**Rationale**: The log takes the first silence of 0.2 seconds after the rest was given. That was
nearly right while the rest came late. The same sound (0.3 seconds of silence inside the first
sentence, 1.5 seconds after it) gave:

| Rest given | First silence (today) | Longest silence (decision) |
| --- | --- | --- |
| at the first word | 0.3 s | 1.5 s |
| inside the later silence | 1.5 s | 1.5 s |

Without this, the next run could reach the 0.6 seconds although callers still hear a long gap. The
result was the same when the words were noticed 1 second before, right before or right after the
sound of the rest.

**Alternatives considered**:

- Leave it and explain the limit in the runbook: smaller, but the run couldn't prove SC-002.
- The longest silence of the whole answer: would also count pauses between later sentences, and
  would send `turn.timing` later.
- Measuring recordings by hand: exact, but only for calls that were recorded.

## R4. What isn't known

How long GPT-Live needs to go on when it already has the rest, and whether the early rest ever cuts
off the first sentence. An *instruction* did that in feature 007; the rest is a commentary, which is
another kind of message. Q2 decided to learn this from the next recorded run.
