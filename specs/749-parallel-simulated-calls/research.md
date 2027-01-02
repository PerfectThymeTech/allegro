# Research: A test run holds two simulated calls at the same time

## What the code does today

- A run has three workers and the app has three places, `evaluation-1` to `evaluation-3`. Once only
  calls are left, one worker takes two places, and the other two stop.
- A call uses only the first of its two places, for Allegro's side. The caller's side always uses
  `evaluation-voice-caller`. The second place only keeps others away.
- The runtime allows each identity one conversation, and five together. Both refusals let a call wait.
- `EvaluationRuns.call` is the only thing that two calls of a run would share.

## Trial

The whole design was written in a copy outside the repository on 2 January 2027, and then thrown away.

| Check | Result |
| --- | --- |
| Five calls of a run with made-up sides, 1 and 2 at the same time | 71 s and 43 s on the test clock, so 61 % |
| The same with two text callers before | 77 s and 49 s |
| Words and times of each call | all in their own item |
| Identities on both sides of calls at the same time | always different |
| Cancel while two calls speak | four connections closed within 2 s, no further call, three places free |
| Existing tests of the changed parts | 503 management tests and 114 backend tests pass. One fails as planned, because it expects that three sounds wait. A few stand-ins needed the changed signatures. The full suites and the browser tests didn't run. |
| Load line in a container with half a processor that is fully used | 100.1 %, limit known |
| Load line outside a container | limit unknown |
| Event loop blocked for 0.4 s | 0.395 s as the greatest delay |
| Cost of measuring ten times a second | 0.13 % of a processor |

Five calls don't divide evenly by two, so the last one runs alone. Twenty come closer to half.

**Not proven:** whether Azure Container Apps shows the limit in this file. Then the line says that the
limit is unknown, as the answer to Q4 wants.

The list of identities can't stand in `caller_voice_client.py`, because `evaluation_talk.py` would
import it in a circle. It stands beside the three other identities.

## Decisions

### The second call takes one place and a new identity

- **Decision**: the first call stays as it is. The second one takes one place, for Allegro's side, and
  uses `evaluation-voice-caller-2` for the caller's side.
- **Rationale**: a run with 1 sends exactly what it sends today, so it works with every version of the
  runtime (FR-011). Together it is four places, also beside a single try.
- **Alternatives**: two places for each call need a fourth ordinary identity, and a run with text
  conversations could then take all five places. An identity made from the run's number needs a rule
  instead of a fixed list in the runtime.

### More workers that call, instead of calls inside one worker

- **Decision**: a second worker makes calls.
- **Rationale**: each worker already handles waiting, a full runtime and endings for one item.
- **Alternatives**: one worker with two tasks inside needs its own way to wait, cancel and clean up.

### The chosen number is stored with the run

- **Decision**: one optional field. A run without it counts as 1.
- **Rationale**: Q2 wants the chosen number, and the page reads only the stored run.
- **Alternatives**: counting from the times of the calls shows the real overlap, but not the choice.

### The load from Python's own clock and two system files

- **Decision**: processor time of the process, the container's limit and the process's memory.
- **Rationale**: no new dependency. The app has one process.
- **Alternatives**: `psutil` is a new dependency for three numbers. The metrics of Azure show the
  processor and memory each minute, but not the event loop or the number of conversations. The older
  form of the limit's file isn't read, because its absence already means unknown.

### The number of conversations is the runtime's list of sessions

- **Decision**: the line counts the sessions that the runtime holds.
- **Rationale**: every conversation is in it, and both sides of a simulated call are (Q3). Judges
  aren't.
- **Alternatives**: reading the places from the state store costs a request every 30 seconds.
