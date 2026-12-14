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

**Before any deployment**, including provisioning the protected CI environment,
require the dated [FR-023 evidence](research.md#evidence-by-decision-point)
and recomputed workload and CI sizing using verified capacity. Check that
missing or insufficient evidence or sizing blocks deployment. Repeat for
Sol before any comparison deployment. Luna availability alone is insufficient.

Use only a reviewed non-production private environment, approved plan and
synthetic fixtures. Confirm service-only data access, DNS, role preview and
repeatability, real-off default, no shared keys/public access, expiry backstop,
recovery after restart and alert routing. Verify [evidence by stage](research.md#evidence-by-decision-point).
No live role grants, plan files, credentials or sample text in evidence.

Before T033 verify the separate prerequisite PR delivered an isolated
protected VNet runner and synthetic model environment. Reject unreviewed
revisions and changes after review. Verify the selected Global Standard
deployment and model version independently of the runtime. Check `int`
resource location (Sweden Central), regional stores and Language separately
from global processing. Measure demand, throttling, throughput and English
detection/PII capacity per [sizing](research.md#sizing-by-model). Verify
private identity access, disabled inference storage and Language logging
opt-out. Simulate an insufficient remaining lifetime: no provider request.
Keep real ingestion off pending provider and jurisdictional review and drills.

In trusted CI run the versioned English conversation set against the pinned
prompt, model and real checks. Include clean controls, each FR-031 category,
mixed passing/failing fields and instruction-like turns. Compare retained text
against planted identifiers independently of the detector. Require successful
inference, expected clean fields and **zero retained identifiers**; a missing,
skipped, all-dropped or regressed run fails. Apply the
[quality comparison](research.md#quality-comparison) to `gpt-6-luna`
(`2026-09-22`) first. Test that timeouts, throttling, malformed responses
and failed checks never invoke a second model. Only after a documented
quality deficit compare `gpt-6.2-sol` (`2026-11-17`) under identical conditions.
Record revision, pins, prompt, fixtures and check versions, case IDs,
per-field pass/fail, totals, baseline differences and run links in the PR
without content. Require a reviewed change, demonstrated correction and no
regression before switching. This is not the #126 engine or a substitute for
manual agent Test Lab checks.
