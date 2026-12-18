# Validation guide: Evaluation foundation

These are acceptance procedures **after implementation**, not tests claimed by
this planning PR. Follow [development setup](../../docs/development-setup.md)
for Python 3.15, uv, container tooling, PowerShell and pinned Terraform. From the
repository root use locked environments and the synthetic test configuration
(fake clock, private store doubles, test signing keys, no network or real data).

```bash
uv run --project code/tools --locked python code/tools/scripts/ci.py prepare
uv run --directory code/evaluation --locked python -m pytest tests/unit tests/contract tests/integration
uv run --project code/tools --no-sync python code/tools/scripts/ci.py quick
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

## Provisioning proof matrix

**Required before merge, not results.** Exercise every tracked environment
(currently `int`), each root and the standalone data-store module. Use
credential-free mock providers, overridden remote state, synthetic prior
state and fake directory clients only. No real backend, provider calls,
cloud credentials, live plan, publication or deployment. Compare the
candidate with the exact main baseline under identical inputs, record
both revisions and redacted differences in ledger history. Refresh the
comparison on base changes. A missing comparison fails; no ignored changes.

| Case | Offline check and expected result | Tasks |
| --- | --- | --- |
| `int` as checked in, no digest | Compare with the [baseline](research.md#mock-comparison-2026-12-17). Allow exactly seven additions: new private account, Blob service, empty container, endpoint with zone group, Cosmos control, records and audit. Manifest adds the endpoint only. No lifecycle rule, cleanup container, role definition/assignment, identity, key, compute, job, alert, data write or management change. | T062, T064 |
| VIII eligibility, isolated synthetic fixtures | Require isolated state, unchanged effective audience, least privilege, duration, explicit cost cap and empty-resource recovery. Test over-budget, inherited access, missing isolation, changed inputs, mixed actions, replacement, deletion and drift: none qualifies as routine. No policy bypass or live invocation in tests. | T062, T064 |
| Object omitted or null, standalone module, other unconfigured environment | Compare with main: only the five original Cosmos containers with unchanged TTLs and access; no evaluation resource, role, output, binding or fingerprint delta. | T062, T064 |
| Invalid or incomplete settings, binding without digest | Reject before mutation. No directory action. Check Python and Terraform together, including invalid digest and conflicting account names. | T062 |
| Upgrade and repeat | Require only the reviewed additive storage changes on first introduction; no drift or replacement on repeat. Include unrelated settings with and without #193. | T062, T064 |
| Existing storage-only, installed version, invalid state or pending erasure | Block a destructive/unknown transition before action. Preserve stores, grants, lifecycle, schedules, clocks, alerts, inventory and pending receipts. Simulate conflicting old/new workers, interruption and recovery; no lost work or renewed lifetime. Affected live deployments require prior review. | T062, T063, T056, T057 |
| Independently reviewed controls and digest fixture; binding off then on | In mocks verify restricted-only lifecycle on separate inventory, cleanup container, separate API and purge identities, private routing, same digest, five-minute schedule, alerts, no AI dependencies or CI grants. No intake if controls are absent, invalid or unverified. Check endpoint and secret appear in management only with binding. Compare effective authority with actual operations. | T063, T056 |
| Purge-only denials, API down | Deny broad replace, body/ratings mutation, stale ETags, mixed-container tags, arbitrary tags, uploads, earlier audit mutation and payload disclosure. Forced tag/replace failures and a failed whole-asset sweep leave durable work, emit failure, no healthy heartbeat. | T056, T057 |
| Recovery and expiry | Simulate authorized restricted-only work with mixed deadlines, shared references, drafts, copies and legacy entries. At day 89 no use or pin. By day 90 verify absence and no stale references, one audit outcome, correct projection after restart. Fail if the only evidence is an audit event. | T056–T058 |
| Data-path isolation | Resume all 2,000 cases in bounded pages; refuse stale/cross-owner access. Test absent, invalid, shared and restricted source trust. Exercise 99-source publication under the 100-operation limit with competing changes and exactly one visible version and audit. | T059–T061 |
| Integration and packaging | Prove no new registration, management binding, publication or deployment trigger, runtime/AI grant, provider access, telemetry disclosure or response to untrusted enablement. Preserve offline synthetic journeys and all required CI checks. Distribution alone under XV does not activate a workload. | T064 |

Run the applicable commands above with prepared dependencies. For native
checks require the pinned Terraform toolchain, mock providers and local
configuration scanner inputs. Never initialize against a live backend to
fill a gap. Use `run_pester.py` with the fake CLI; no real identity preview.
`ci.py quick` runs management contracts in a disposable project. Run
`uv run --project code/tools --no-sync python code/tools/scripts/ci.py e2e`
for the in-process journey. For actual operations use the [delivery gates](plan.md#deployment-and-operations-after-separate-review)
and [#273](https://github.com/PerfectThymeTech/allegro/issues/273). VIII
eligibility does not remove current protected workflow requirements. No
mock proves effective live authority or cost. Do not claim a deferral.

## Application verification

After reapproval and implementation, build and scan the service/purge
image via `uv run --project code/tools --locked python code/tools/scripts/test_images.py`.
Inspect its contents and startup: no provider module, synthetic qualification
target, transformation fixtures, worker, model settings or enablement path.
Verify dependencies, startup, readiness, purge and checks with no provider
binding, protected workflow, identity grant for inference or live evidence.
Run with outbound AI traffic forbidden; fail on any attempted call.

In an isolated commissioning fixture only, check Terraform and fake identity previews. Verify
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
