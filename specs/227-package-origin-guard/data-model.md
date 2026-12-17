# Publication state and ownership

All state below is specific to a run. There is no new database or reusable
security verdict.

| Input | Identity and validation | Lifetime and outcome |
| --- | --- | --- |
| Staged snapshot | Active Git index, including an alternate commit index; stage-zero mode, path and object ID, not worktree bytes | Read an immutable tree; reject conflicts, unreadable entries or a changed snapshot. Never stage, reset or restore files. |
| Push update | Destination, local and remote ref names and full object IDs supplied by Git | Validate each update; one failure rejects the entire push. A deleted ref publishes nothing. |
| History | Commit IDs, parent IDs, tree and blob IDs reachable from selected tips | Prove ancestry first, inspect parent before child, retain only the first introducing SHA for diagnostics. Discard per-run deduplication on exit. |
| Candidate | Immutable base, PR head and tested merge SHA from the event | Verify checkout identity and parents; the PR range excludes base-reachable commits. Check the candidate tree and full ancestry independently. |
| Repository scan | All available branches and tags in a separate complete checkout | Report its own failure; no feedback into the PR verdict. |
| Generation | Unique run directory, initial relative lock filenames and byte digests, child process ownership | Copy → run → stop owned children → compare original lock directory → discard owned output. A concurrent addition, deletion or byte change is preserved and reported. |

## Workspace boundaries

Create a short unique directory under ignored `code/.local/` per invocation.
Copy current management source, tests, configuration, assets and reviewed
locks with the sibling contracts, tool scripts and backend fixture inputs in
their original relative layout. Include relevant untracked working changes,
not ignored settings, environments, caches or other runs. Reject links or
reparse points that would share writable inputs or escape the workspace.

Resolve environment and prepared interpreter paths at the original root.
Use the matching prepared environment for each child, but run from the copied
project with imports and web output rooted there. Pass the backend fixture
its prepared executable explicitly rather than copying a virtual environment.
Nested hosts use the owned copy, never the contributor's lock directory.
Keep package configuration process-local. Never copy generated lock data
back, including on failure. On forced termination, any leftover work remains
ignored and is never reused; do not sweep other runs' directories.
