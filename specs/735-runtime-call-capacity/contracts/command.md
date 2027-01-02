# Contract: the command that measures the capacity

Run from the repository root in the prepared development environment:

```bash
uv run --directory code/backend --no-sync python -m tests.load.capacity
```

| Option | Default | Meaning |
| --- | --- | --- |
| `--calls N [N ...]` | `5 20 50 100` | Steps, each 1 to 100 calls |
| `--seconds S` | `120` | Measured time of each step, after its last call has started |
| `--output FILE` | `code/.local/capacity/<time>.json` | Where the result is saved; Git ignores this folder |
| `--compare FILE` | none | Earlier result, shown next to the new one |
| `--slower-model S`, `--slower-database S` | `0` | Extra seconds for each answer of that stand-in, to check the measurement itself |

**Table**, one row for each step:

| Column | Value |
| --- | --- |
| Calls | calls of the step, and how many of them were held to the end |
| Processor | processors that the runtime used on average; 0.5 is all it gets |
| Memory | highest use of the runtime in MB |
| Sound in, sound out | delay in ms: half, 90 %, 99 % |
| Added time | time the runtime adds to an answer in ms: half, 90 %, 99 % |
| Database | reads, writes and repeated writes per second |
| Lost calls | number by reason: refused, not started or ended too early |
| Result | `carried`, or each limit that was broken |

Below it stand one sentence with the highest number of calls that was carried and what broke first,
the computer with its limits, the version of the code and the times of the stand-ins.

**Limits for `carried`** (FR-008): no lost call; sound in and sound out at most 100 ms late for 99 %;
added time at most 500 ms for 90 %. A request without an answer counts as slower than 500 ms, and a
piece of sound that still waits at the end counts with its delay so far. The values of a step with
lost calls belong to fewer calls, so the table marks them. A step is `not reliable` instead if the callers or the stand-ins
were themselves more than 20 ms late (99 %). One copy carries the highest step that is carried
together with every smaller one.

**Exit code**: `0` when every step was measured, also if it wasn't carried or got worse; `1` when a
program didn't start or ended by itself; `2` for a wrong option or an unreadable file to compare.

The file is JSON with the fields of the [data model](../data-model.md). It holds no content of a call
and no identity.

**For the product**: `ConversationRuntime` gets the optional argument `max_calls`, 5 by default. No
setting of an environment reaches it.

Compatibility: The command and its file are new. The runtime behaves as before without the new argument, and no address, message, setting or stored record changes. A result file names its format, and the command refuses to compare a different one.
