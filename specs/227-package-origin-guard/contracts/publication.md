# Proposed publication interfaces

Commands are relative to the repository root, using the prepared tools
interpreter. No new web API. Preserve `check_publication.py`'s default
`check`, `inventory`, `frontend` and `relocate` interfaces. No automatic
invocation of a lock-rewriting command against tracked files.

## Git boundaries

| Interface | Required behavior |
| --- | --- |
| `publication_hooks.py install` | Resolve Git's effective hooks directory, including workspace-local redirection. Install only guard checks, idempotently, preserving existing hooks, arguments, exit status and pre-push input. Reject an unsafe, shared or unwritable destination instead of modifying global settings. |
| `check_publication.py index` | Immediately before commit, inspect the active staged snapshot with the existing private-origin policy. Include binary content and paths absent from disk. No worktree fallback. |
| `check_publication.py outbound` | Before push, read Git's update records on stdin, not just HEAD. Check every newly reachable commit for all updates. Never print or persist the remote URL. |
| `check_publication.py candidate` | Read event object IDs from CI environment. On PRs verify both parents of the tested merge, inspect commits reachable from head but not base, then verify the full candidate with the existing guard. Require both checks to succeed. |
| `check_publication.py check` | Existing worktree, index and all locally reachable history. For repository-wide reporting require a separate full checkout of all branches and tags before running it. A local or shallow run alone is not publication evidence. |

Preserve any prior pre-push listener by replaying the same bounded input to
each listener. Run the guard against the final index after earlier commit
hooks. Verify installation in the active cloud hook chain, retaining the
commit-message hook. If redirection changes or installation cannot be
verified, stop checkpointing, report the fixed setup error and re-install.

Use argument arrays, validated full object IDs, NUL-safe paths and captured
Git output. For an existing branch exclude only history proved reachable
from the destination's advertised old tip. For a new branch use verified
destination-known ancestors; when none can be trusted inspect the entire
new tip history. Do not infer publication from other remotes or stale refs.
Handle multi-ref updates, roots, tags peeled to commits, non-fast-forwards
and merge-only additions. Reject malformed updates and unsupported objects.
Check completeness before excluding ancestors; shallow boundaries, missing
objects, missing required event IDs and unresolved ancestry never pass.

Merge groups use the event base and tested group head; main checks the
exact tested SHA and full history. On dispatch require one open PR matching
the dispatched head, resolve its base and test merge, and verify both merge
parents. Ambiguous, stale or unavailable results fail, never fall back to
a tip-only check. The separate repository report has its own result.

## Failure contract

Zero means all required checks for this mode ran and passed. A nonzero exit
blocks the operation. Emit fixed codes and fixed actions only, except for
safe relative paths or a verified commit SHA. Suppress unsafe names, raw
settings, URLs, matching lines, command traces and child stderr, including
in test failures. Never cache a pass across invocations.

| Condition | Diagnostic and next action |
| --- | --- |
| Staged match | `publication_index_contains_private_origin` — correct and re-stage the path. |
| Committed match | `publication_history_contains_private_origin` — show the introducing SHA for outbound/PR ranges and link `docs/security.md#package-origin-recovery`. |
| Missing history | `publication_history_incomplete` — fetch the missing base/head or unshallow the checkout, then rerun. Give the applicable fixed Git command. |
| Invalid input, unavailable Git or timeout | `publication_input_invalid` or `publication_git_check_unavailable` — correct the input or restore Git and retry. |
| Hook chain unavailable | `publication_hooks_unavailable` — repeat the documented installation before publishing. |
| Concurrent lock edit | `frontend_lock_conflict` — keep the contributor's bytes, stop and rerun against the new inputs. |
