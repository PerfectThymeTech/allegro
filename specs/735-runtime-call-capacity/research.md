# Research: Find out how many calls one copy of the runtime can carry

## The trial

A scratch version of the command ran outside the repository, with the code of this branch plus the
parameter for the limit. Each step had 40 seconds of measurement (100 calls: 20 seconds), the runtime half a processor and
1 GB. Computer: AMD EPYC 9V74, 4 processors, 15 GB.

| Calls | Processor | Memory | Sound in late (half / 90 % / 99 %) | Sound out late | Added time | Reads, writes, repeated per second | Lost calls |
| --- | --- | --- | --- | --- | --- | --- | --- |
| 5 | 0.15 | 197 MB | 1 / 1 / 23 ms | 0 / 1 / 24 ms | 279 / 1,000 / 1,005 ms | 13 / 3 / 0 | 0 |
| 10 | 0.27 | 201 MB | 76 / 106 / 166 ms | 0 / 13 / 126 ms | 292 / 1,165 / 1,476 ms | 27 / 6 / 0.4 | 0 |
| 20 | 0.47 | 207 MB | 1,338 / 2,244 / 2,536 ms | 68 / 823 / 1,361 ms | 686 / 1,593 / 1,963 ms | 52 / 11 / 1.6 | 1 |
| 50 | 0.31 | 217 MB | 13,124 / 15,292 / 16,377 ms | 0 / 67 / 1,200 ms | no answer arrived | 32 / 6 / 0.3 | 40 |
| 100 | 0.35 | 238 MB | 186 / 676 / 758 ms | 0 / 28 / 157 ms | 1,081 / 1,279 / 1,305 ms | 38 / 8 / 0.7 | 88 |

Of the 40 lost calls at 50, 16 were refused (`runtime_unavailable`) and 24 ended early
(`model_unavailable`, `work_busy`). Ten calls were left, so the processor did less than at 20.
At 100, only 12 were left, and the sound was less late than at 20. So a step with lost calls must never
look better than a smaller one. Its 100 starts took 141 seconds.

These numbers show that the method works. They aren't the result: the steps were too short, and some
handovers fell outside of the measured time. What they suggest: **the processor runs out first, and
the callers notice it in the sound.** Callers and stand-ins were at most 2 ms late themselves.

## Decisions

**Three programs instead of one.**
Decision: runtime, stand-ins and callers each run as a program of their own on 127.0.0.1.
Rationale: only then do processor, memory and the limits belong to the runtime alone.
Alternatives considered: everything in one pytest process, as the other load tests do. It mixes the
load of the callers with the load of the runtime.

**The real client of the database.**
Decision: a small local web server speaks the part of the Cosmos DB protocol that the runtime uses,
and the real client talks to it.
Rationale: the client uses processor time, and the collisions of writes come from real versions.
Alternatives considered: the containers in memory from `tests/doubles.py`, which hide that cost; the
official emulator, which needs Docker, much memory and has other delays than `int`.

**Limits with `systemd-run`.**
Decision: limit the runtime with a temporary scope of the user.
Rationale: it's present on common Linux systems and CI computers, and needs neither root nor an image.
Alternatives considered: Docker with `--cpus 0.5`. It needs an image to be built first, and measures
its network too. Without limits, a computer would show far more calls than a copy in Azure can carry.

**The limit as an argument.**
Decision: `max_calls=5` in the constructor of the runtime and its two services. The command alone
raises the bound of the stored record (`TestAuthority.slots`, at most five) in its own process.
Rationale: no setting can reach an argument, so every environment stays at five.
Alternatives considered: a setting, which an environment could change; a higher bound in the stored
record, which would weaken a check of the product for a test.

**One handover inside the measured time.**
Decision: requests run from the start, and the first one after the measurement begins asks for the
handover.
Rationale: after a handover the answer waits until the voice has been silent for one second
(`SPEAKING_SECONDS`), on purpose. In the trial, 17 answers with several handovers moved the 90 %
value to 1,000 ms at only five calls. With one in twelve it stays out of the 90 % value.
Alternatives considered: not counting this pause at all. The caller waits for it, so it stays visible
in the 99 % value.

## Times of the stand-ins

| What | Time | Source |
| --- | --- | --- |
| Read of the database | 20 ms | note from @marvinbuss in [the answer to Q1](spec.md#clarifications), not a measurement |
| Write | 30 ms, one in a hundred 140 ms | `int`, 30 December to 2 January, in the [spec](spec.md#clarifications) |
| Answer of an agent | 1.6 s | [#674](https://github.com/PerfectThymeTech/allegro/issues/674) |
| Answer with a handover | 2.9 s, one in ten 4.1 s | `docs/capacity.md`: 2.89 s and 4.11 s |
| Greeting | 1.0 s for the text, so sound after 2.4 s | `docs/capacity.md`: 2.4 s |
| First words of the voice | 1.4 s | [#587](https://github.com/PerfectThymeTech/allegro/issues/587) |

## What the trial taught about the runtime

- Four places hold the five: `admission.py` twice, `cleanup.py` and the stored record. Other bounds,
  such as ten calls that are still starting, don't matter when calls start one after the other.
- Two more places hold a five but refuse no call. `adapters/gpt_live.py` counts the connections of one
  adapter, and each call has an adapter of its own. `observability.py` only limits how many calls with
  a pending end it watches for a late alert.
- Calls that started every 0.2 seconds were refused or lost their greeting. One after the other, a
  start took about 1.1 seconds.
- The sound of the caller has to wait for the runtime's permission (`audio.credit`, at most 250 ms
  ahead). At ten calls half of the pieces were already 76 ms late, although the runtime used only
  about half of its share of the processor. The likely reason is short peaks: the share is enforced in
  slices of 0.1 seconds. This isn't proven, and the full measurement has to show it.
- The command has to send `X-Forwarded-Proto: https`, because the address for calls refuses anything
  else, and the allowed difference of clocks has to be one second, as in `int`.
