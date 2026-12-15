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
3. **US5:** real classification is denied by default. In isolated doubles only,
   enable it with synthetic identifiers. Exercise reader, administrator, editor,
   tester and combined roles. Reject recorded calls marked synthetic or none.
   Test pinned copies and trusted references, including mismatched content,
   timestamp or classification. Reject unknown scenario codes and invalid
   agent/community IDs on save and draft promotion. Copy across datasets,
   delete the source and stop inference and the primary retention loop.
   Immediately before day 89 confirm the reported expiry. At day 89 verify
   expiry, loss of access and pin refusal. Inject a failed delete, check
   immediate escalation, then verify independent scheduled purge by day 90
   from original storage. Restart the service: no resurrection or duplicate audit.
   Inspect Blob inventory, draft cleanup, all pinned projections and per-field
   decisions. No surviving original or newly pinnable expired version. Disable
   the setting and verify even admin reads fail but purging continues.
4. **US4, US6:** correct a rating, verify both records and reject a wrong
   scale. A tester can rate but not edit. Page through 101 callers and compare
   counts before/after filtering. Read complete instructions and rubrics;
   attempt cross-owner draft access and unprivileged real playback. Check
   one correlated audit event per action, including refusals, and scan all
   output sinks for sentinel content.

## Protected verification

**Blocked until available.** Offline tests and image checks need no Azure
access. Publication, deployment and live runs each need separate authorization.
Before T033, the #183 maintainer must link the merged #193 and shared workflow
changes and actual protected deployment, connectivity and smoke results.
Use normal review and workflow records, not a separate certification.

1. Before provisioning, require independent review of the actual controller,
   pinned promotion, exposure and permissions. At protected `int` plan and
   apply validate [FR-023 inputs](research.md#evidence-by-decision-point)
   and recompute [joint sizing](research.md#sizing-by-model). Reject missing,
   stale, changed or insufficient inputs, unrelated changes and mismatched
   plans. Apply only the reviewed private saved plan; never log plan or state.
   Repeat for Sol before any comparison deployment.
2. Start with admission closed. Verify owner-reviewed resource limits, priced
   exposure, alerts and escalation before enabling. Check Sweden Central
   resources, regional storage and Language separately from global inference.
   Verify private DNS, managed identity and public access denial for both
   providers, inference storage disabled and Language logging opt-out.
   Use #192's private synthetic smoke and probes for the pin, English detection,
   PII, throttling and throughput. Simulate insufficient remaining lifetime:
   no provider request. Never probe from the hosted runner.

### Live T033 — required before T046 and merge

Use the standard hosted workflow on trusted main. Check independent review
of the exact #183 head before build, publication and launch, including after
approval waits. Build the fixed synthetic target without Azure credentials.
Verify provenance and scans in the separate publisher; require protected
promotion and `int-evaluation` review of the SHA, digest and model binding.
Reject stale approvals, overrides, replay and competing claims. Only the
private job may run the suite, with its own identity and no application data.

Run the versioned English conversation set against the pinned
prompt, model and real checks. Include clean controls, each FR-031 category,
mixed passing/failing fields and instruction-like turns. Compare retained text
against planted identifiers independently of the detector. Require successful
inference, expected clean fields and **zero retained identifiers**; a missing,
skipped, all-dropped or regressed run fails. Apply the
[quality comparison](research.md#quality-comparison) to `gpt-6-luna`
(`2026-09-22`) first. Test that timeouts, throttling, malformed responses
and failed checks never invoke a second model. Only after a documented
quality deficit compare `gpt-6.2-sol` (`2026-11-17`) under identical conditions.
Verify one authenticated claim and signed, complete result against the exact
ARM execution, release and expected checks. A start, clean exit or smoke
success is insufficient. Keep detailed comparisons and diagnostics in Sweden
Central without sample content. Report only status, commit SHA, image digest,
model version, opaque execution reference and aggregate run counts on GitHub.
Require a reviewed change, demonstrated correction and no
regression before switching. This is not the #126 engine or a substitute for
manual agent Test Lab checks.

Verify one execution across revisions, zero retries and refusal before model
request 501. From original dispatch, include approval and startup in the
30-minute deadline. Even on runner loss, cancel and durably revoke by expiry;
reject delayed starts, new sends and late success. Stop the named execution
as soon as identifiable. A stop acknowledgement is not termination: block
reuse until terminal state, end time and expected exits agree and no launch
or remote work remains pending. Do not assume provider cancellation.

### Application checks after T046

Verify the shared provider mapping and distinct application identity, no CI
store access, role preview and repeatability, real-off default, no storage keys
or public access, expiry backstop, restart recovery and alert routing. Keep
real ingestion off pending provider and jurisdictional review and deletion
drills. Never include live role grants, credentials or sample text in reports.
