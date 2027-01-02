# Data model: Find out how many calls one copy of the runtime can carry

Nothing stored by the product changes. The command writes one file for each run.

**Result**

| Field | Content |
| --- | --- |
| `format` | `1` |
| `time`, `commit` | when it ran; the version of the code, with a mark if files were changed |
| `computer` | name of the processor, number of processors, memory, system |
| `limits` | processors and MB of the runtime, or `null` if it ran without limits |
| `stand_ins` | the times of the stand-ins, each with its source: measured in `int` or a note |
| `seconds` | measured time of each step |
| `steps` | list of steps |

**Step**

| Field | Content |
| --- | --- |
| `calls`, `held`, `handovers` | calls of the step; calls that were held to the end; handovers of all its calls |
| `processors`, `memory_mb` | of the runtime only |
| `sound_in_ms`, `sound_out_ms`, `added_ms` | half, 90 % and 99 %; `null` without a value, or if that share falls on requests without an answer |
| `answers`, `unanswered` | answers that arrived; requests without an answer |
| `reads`, `writes`, `repeated_writes` | per second |
| `lost` | number of calls for each reason |
| `reliable` | whether callers and stand-ins kept up |
| `broken` | limits that the step broke; empty if it's carried |

The computer's network name isn't stored. Two results come from different computers if `computer` or
`limits` differ; then the comparison warns.
