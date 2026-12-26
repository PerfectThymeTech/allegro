# Research: turn timing telemetry

## R1 Where to measure

- **Decision**: one collector per conversation in the runtime, fed by direct calls.
- **Rationale**: only the runtime sees agents, tools, handovers and both sides of the voice connection.
- **Alternatives**: deriving times from existing log entries (they lack "caller stops" and the phases); measuring in the browser (out of scope and not the same for every client).

## R2 How a client asks

- **Decision**: `"settings": {"turnTiming": true}`, in `authenticate` for voice and in each request for text. Absent or `false` means off.
- **Rationale**: both endpoints already reserve an optional `settings` object, so older clients stay valid. The signed start permit doesn't change.
- **Alternatives**: a permit field (#126, #142 and #347 change the permit); a header (browsers can't set one on a WebSocket); a new protocol version (a much larger change).

## R3 New console with an older runtime

- **Decision**: the older runtime refuses the setting with `settings_not_supported`, so the test doesn't start. The documentation says to deploy the runtime first. The console doesn't retry without timing.
- **Rationale**: a silent retry would hide a wrong deployment order and add a second start path. Only a console with v2 on is affected.
- **Alternatives**: silent fallback; a version check before each test.

## R4 Clock

- **Decision**: `asyncio.get_running_loop().time()` everywhere.
- **Rationale**: it is monotonic, the voice endpoint already uses it, and tests can move it. The wall clock used by `test.latency` can jump.
- **Alternatives**: `utc_now()`; a second monotonic clock, whose values couldn't be compared.

## R5 When the caller stopped

The issue proposed this mapping: the time of the first forwarded audio frame
plus `end_ms` of the last transcript, as `observed_speech` does it.

**Problem found while planning.** `observed_speech` only checks a generous
upper limit, with 10 s to spare. The comment above it in `api/voice.py`
records measurements from `int`: the voice service's transcript clock starts
about one second before the first frame. It ran up to 2.4 s ahead within 75 s
and 3.7 s after 294 s. Used as a time, the mapping would place "caller stops"
about one second or more too late. The caller would then often seem to stop
after the delegation, and the turn could only be reported as `estimated`, with
"end of turn" at zero. This follows from the recorded numbers; it wasn't
measured on real turns.

- **Decision (Q10: A), replaces the issue's mapping**: transcripts and delegations carry positions on the same voice-service timeline (`end_ms`, `offset_ms`). The start of that timeline on the runtime's clock is the smallest *arrival time − position* over all accepted caller transcripts and delegations so far. "Caller stops" is that start plus `end_ms`.
- **Rationale**: the smallest value comes from the message with the least delay. A delegation should arrive soon after its position, so it gives a close value (an assumption that #299 checks in `int` before v2 is switched on). The smallest value also follows a voice-service clock that runs fast. It needs no new data.
- **Never negative**: if "caller stops" would be after the end of `end_of_turn`, that phase is zero and the turn is `estimated`.
- **Alternatives**: the issue's mapping (simple, but late as described); the time the transcript arrives (up to about 3 s late).
- **Limit that stays**: before the first delegation, only transcripts set the start, so an undelegated first turn can show too short a wait. The documentation says so.

## R6 First audio of the answer

- **Decision**: the first audible frame received after the answer was handed over, with the existing `audible` threshold. If speech was already playing in the last 200 ms before that, the collector waits for 200 ms without audible audio first. If no such pause comes, it uses the first audible frame and marks the turn `estimated`.
- **Rationale**: otherwise the end of a wait remark would count as the answer (FR-008).
- **Alternatives**: the voice service's transcript of the answer (its timing relative to the audio isn't guaranteed); no pause rule.

## R7 Undelegated turns

- **Decision**: audible speech after caller words is kept as a possible answer. Words that arrive later but began before that speech still belong to the same turn (Q15). It becomes a turn when the caller speaks again, the goodbye begins or the test is stopped. A delegation without new caller words in between turns it into a remark, and it is dropped.
- **Rationale**: the voice service doesn't say whether it answers itself (Q2, Q3).
- **Alternatives**: a timeout, which would mislabel slow delegations.

## R8 Cost

- **Decision**: a short measurement in `tests/load/test_record_capacity.py`, reusing its turn, frame and percentile helpers. It runs the same turns with the collector and with one that does nothing.
- **Rationale**: SC-003 asks for the added work only, in the existing setup.
- **Alternatives**: a new load test or repeated capacity rounds, both ruled out by the answers.
