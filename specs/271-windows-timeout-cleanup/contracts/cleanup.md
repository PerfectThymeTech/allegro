# Owned command cleanup

The [supervisor](../../../code/tools/scripts/ci.py) accepts an owned
command, working directory, environment and optional privacy marker. It
yields the child and output collector. On exit, stop the owned tree, reap
the child and finish the reader within their existing bounds (five seconds
each). Close an unstarted reader's stream instead. Close any Windows job
handle even on failure.

A missing target at fallback kill alone is not a cleanup failure. Preserve
the caller's exception if cleanup succeeds. Job failures, denied termination,
wait failure, incomplete output and private-marker detection still fail.
Never emit raw child output or target unrelated processes.
