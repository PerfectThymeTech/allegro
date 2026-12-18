# Evidence and decision

[Windows T026](https://github.com/PerfectThymeTech/allegro/blob/b5f5561b4a9eacc19aaba1220679d79a743551ba/specs/269-browser-test-profiling/research.md#t026-windows-verification-of-f1-2026-12-17)
reported 271 passes and one failure: the nested timeout was replaced by
`psutil.NoSuchProcess` chained from `ProcessLookupError`. This is prior
evidence, not a new reproduction or an explanation of the copy failure.

At [04be7209](https://github.com/PerfectThymeTech/allegro/blob/04be7209139035cbe09bc5db921cf7137f403905/code/tools/scripts/ci.py#L526-L547)
the fallback can race exit. An exception there skips the wait and reader
checks, although the outer job handle still closes. Treat only the two
missing-process signals at that call as an already completed stop. A second
poll still races; a blanket catch hides permission errors; an early return
can suppress the timeout. None is suitable.
