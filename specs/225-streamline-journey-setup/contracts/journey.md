# Foundation CI job contract

`e2e` remains **In-process end-to-end journey**, an unconditional Ubuntu
job with read-only contents, no persisted checkout credentials, unchanged
timeout, pinned checkout and uv, and no dependency on another job.
Its sole run step is the [locked command](../quickstart.md). No filters,
ignored errors, unlocked retries or new credentials.

`Project checks` must still run unconditionally and require five successes:
`native`, `images`, `terraform`, `e2e`, `candidate-history`. Non-success or
missing results fail. The other jobs retain full preparation where present.
`ci.py check` verifies all four project locks offline and retains #200
batching. Both regular and `--images` audits still invoke `check()` themselves
(`code/tools/scripts/audit_dependencies.py:437–449`). Windows validation,
history scans, deployment checks, release workflows and exceptions do not change.
