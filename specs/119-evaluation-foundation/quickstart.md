# Validation guide: Evaluation foundation

These are acceptance procedures **after implementation**, not tests claimed by
this planning PR. Follow [development setup](../../docs/development-setup.md)
for Python 3.15, uv, container tooling, PowerShell and pinned Terraform. From the
repository root use locked environments and the synthetic test configuration
(fake clock, private store doubles, test signing keys, no network or real data).

```bash
uv run --project code/tools --locked python code/tools/scripts/ci.py prepare
uv run --directory code/evaluation --locked python -m pytest tests/unit tests/contract tests/integration
uv run --directory code/management --locked python -m pytest tests/contract -k evaluation
uv run --project code/tools --locked python code/tools/scripts/ci.py check
uv run --project code/tools --locked python code/tools/scripts/ci.py test
uv run --project code/tools --locked python code/tools/scripts/verify_docs.py
uv run --project code/tools --locked python code/tools/scripts/verify_terraform.py check
uv run --project code/tools --locked python code/tools/scripts/run_pester.py
```

Require collected tests and passing results on both sides of [the contract](contracts/evaluation.md).
Use the management adapter against the in-process service with distinct test
principals. Assert persisted state and audit outcomes, not just response codes.

1. **US3, US1:** publish a judge at 80%, pin it to a caller, save `v2` and
   `v3`, retrieve `v1` unchanged. Verify two competing saves yield one winner,
   one `409`. Retry the winner, attempt an in-place edit, exceed byte limits
   with multibyte characters and try 79% and 101%. No extra versions or echoes.
2. **US2:** create an empty dataset. Sign out and resume its private draft,
   add a text case and `POST /drafts/{draftId}/cases` with the draft ETag,
   fresh origin and idempotency key. Replay it: expect one ID and the same
   returned ETag. A new key with stale ETag gets `409`. Use the returned
   ID and ETag to stage a synthetic 24 kHz mono WAV. Try saving without
   a complete transcript, correct it and publish once. Carry the case forward,
   delete the first referencing version, compare audio bytes and check only
   one committed object exists. Delete the last reference; expect no original
   and a count-bearing tombstone. Repeat with a crash between staging and commit.
   For both text turns and transcripts, exercise draft writes and publication
   with a full 64 KiB conversation and multibyte names/results at 255/256
   and 4,095/4,096 UTF-8 bytes. Verify exact round trips at all three maxima.
   Independently add one ASCII byte to each maximum, also with other fields
   below their limits. Expect `422 limit_exceeded`, the correct path, no
   echo or truncation, and unchanged draft, ETag and version count.
3. **US5:** use only invented inputs. With no provider configuration, try
   all roles and combined grants, including stale enablement configuration.
   Reject real and recorded sources, relabelling, draft writes, staging,
   promotion, replay, historical access, pins, copies and ratings. Check
   that no payload is stored, fetched or sent out. Reject invalid reference
   IDs and mismatched origin proofs. Confirm authorized non-personal copies
   survive source deletion without resetting their timestamps.
   Seed restricted-state fixtures directly into test storage (not an API
   bypass), including a shared version, copy, draft and legacy result.
   Confirm content denial before and after expiry, filtered counts, editor
   deletion by ID and owner discard. With primary maintenance stalled, move
   from just before day 89 to the cutoff; check the original deadline,
   structured-only internal projections and non-pinnability across versions.
   Inject a failed delete. Verify immediate alert and independent purge by
   day 90 in the object inventory, not just hidden reads. Restart; verify
   no resurrection, generated fields, provider calls or duplicate audit.
4. **US4, US6:** correct a rating, verify both records and reject a wrong
   scale. A tester can rate but not edit. Page through 101 callers and compare
   counts before/after filtering. Read complete instructions and rubrics;
   attempt cross-owner draft access and unprivileged real playback. Check
   one correlated audit event per action, including refusals, and scan all
   output sinks for sentinel content.

## Application verification

After reapproval and implementation, build and scan the service/purge
image via `uv run --project code/tools --locked python code/tools/scripts/test_images.py`.
Inspect its contents and startup: no provider module, synthetic qualification
target, transformation fixtures, worker, model settings or enablement path.
Verify dependencies, startup, readiness, purge and checks with no provider
binding, protected workflow, identity grant for inference or live evidence.
Run with outbound AI traffic forbidden; fail on any attempted call.

Check Terraform and identity previews without changing resources. Verify
private DNS and endpoints, regional Cosmos/Blob configuration, no keys,
scoped app/purge identities, no CI data roles, lifecycle tags, monitored
alerts and repeatable directory setup. Validate application plans with
`evaluation_services` absent. Ordinary reviewed deployment and recovery
checks remain required under separate authorization. This guide grants none.

## Protected verification

Transferred to [#252](https://github.com/PerfectThymeTech/allegro/issues/252)
with the [original protocol](https://github.com/PerfectThymeTech/allegro/blob/c9164011956250c31f67825916481eeb94354298/specs/119-evaluation-foundation/quickstart.md#protected-verification).
T033 has not passed. These application checks do not qualify any model.
There is no protected execution, model evidence or #192/#193 prerequisite
for #119, including application deployment and merge.
