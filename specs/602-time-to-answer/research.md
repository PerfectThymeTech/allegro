# Research: time to the answer

## R1 Where the time comes from

- **Decision**: From `totalMs` and `handovers` of the runtime's `turn.timing` event. The console asks for it on the side of the agents.
- **Rationale**: The person asked to use the times that exist. The runtime knows which audio is a remark and which is the answer, and leaves out greetings, progress and failure lines (`services/turn_timing.py`).
- **Alternatives considered**: Measure in the console from audio and transcripts: a second measurement with another definition, and the console can't tell a remark from an answer. Read the `test.turn` logs: they are kept for operations, may be missing, and aren't tied to a stored run.

## R2 The time to the first sound

- **Decision**: One new field `firstSoundMs` in the same event.
- **Rationale**: Both times then start at the same moment, so the first sound is never later than the answer (FR-002). It is the only missing field.
- **Alternatives considered**: Use the wait that the console calculates from its stored audio times: it has another start, so an answer could look earlier than the first sound. Send every remark with its time: more than anybody needs.

## R3 Compatibility of the new field

- **Decision**: The console accepts the field as optional and is deployed before the runtime.
- **Rationale**: The console's model refuses unknown fields. An older console would drop the event in Test Lab and lose the time breakdown, but no call. With an older runtime, the console shows the answer and "Not measured" for the first sound.
- **Alternatives considered**: A new setting that asks for the field: an older runtime refuses unknown settings, so calls would fail. Accept unknown fields in general: gives up a check that finds wrong versions.

## R4 The last answer of a call

- **Decision**: After `stop`, the console reads for at most 1 s.
- **Rationale**: The runtime reports an answer without a delegation only when the caller speaks again or the call stops, because a delegation could still follow. Without this read, the last answer of every such call would be missing.
- **Alternatives considered**: Change when the runtime reports: changes Test Lab and the definition. Accept the gap: values would leave out one turn of nearly every call.

## R5 Where the times are stored

- **Decision**: With the conversation in the document of the run, written once with its end. No value means that the run is older.
- **Rationale**: The values need no second read, the times expire with the run, and an earlier run is recognized safely (FR-008). At most 20 calls with 50 turns, about 100 KB of a limit of 2 MB.
- **Alternatives considered**: In the messages: one answer can have several messages, and calculating would read all of them. An own container: new infrastructure for a few numbers.

## R6 Values

- **Decision**: Nearest rank, at least 10 answers in a group, calculated once when the run is scored.
- **Rationale**: The same rule as for the response time, always a measured time. The minimum is the person's answer Q2.
- **Alternatives considered**: Interpolated values: a time that nobody waited. Calculate on each view: an older run could change with the code.

## R7 The limits

- **Decision**: One record with a version in the container of the evaluation content. The run copies it at its start.
- **Rationale**: The same store, access, conflict check and audit as for judges, without new infrastructure. The copy keeps a finished result fixed (FR-015).
- **Alternatives considered**: A fourth kind of content with versions, archive and list: much more than four numbers need. A field in the settings of a release: a release would then change what it is measured by. Environment variables: editors can't change them. Limits as a judge: judges score one conversation, these limits score a run.

## R8 The verdict

- **Decision**: In `run_summary`, together with the judges.
- **Rationale**: Every page, the gate and the notifications read this verdict, so none can disagree.
- **Alternatives considered**: An own check in the gate: the page could say "passed" while the release is refused.

## R9 Two answers to one turn of the caller

- **Decision**: Each event of the runtime with a time counts as an answer in the values. The conversation shows the slowest. For the count of turns without a time, a turn with at least one time has a time.
- **Rationale**: The caller waited for both.
- **Alternatives considered**: Only the first: hides the second wait. Add them up: not a time that the caller waited in one piece.

## R10 Stack

- **Decision**: Python, FastAPI, Reflex, Cosmos and Container Apps, as they are. No new dependency.
- **Rationale**: The constitution fixes them, and the feature needs nothing else.
- **Alternatives considered**: A metrics service for the values: not tied to a run, and a gate must not depend on it.
