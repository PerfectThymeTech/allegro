# Verify test voice recordings

This guide applies **after implementation**. It grants no permission to
deploy or record. Use the prepared tools, browsers, Terraform and Docker
from [development setup](../../docs/development-setup.md). Run from the
repository root. Local mode exposes health/status only: use the test hosts
with fake clocks, generated PCM, synthetic identities, simulated Azure
adapters and no external network. Do not supply real voices or credentials.

```sh
uv run --project code/tools --locked python code/tools/scripts/ci.py prepare
uv run --project code/tools --locked python code/tools/scripts/ci.py check
uv run --project code/tools --locked python code/tools/scripts/ci.py frontend
uv run --project code/tools --locked python code/tools/scripts/ci.py test
uv run --project code/tools --locked python code/tools/scripts/ci.py e2e
uv run --project code/tools --locked python code/tools/scripts/verify_docs.py
```

## Disabled increment: FR-002 and SC-001

After explicit approval and **before merge**, record the exact reviewed
`main` base and candidate SHA. Run against a clean checkout without printing
settings. The comparison must detect the old bound draft, then all checks
must pass on the restored inputs:

```sh
git diff --exit-code --quiet origin/main -- code/infra/environments
uv run --project code/tools --locked python code/tools/scripts/validate_environment.py
python -I -S code/tools/scripts/check_publication.py check --require-complete
```

In the unbound mocked plan expect no recording account, service, container,
policy, private endpoint, DNS attachment, grants, diagnostics, recording alerts
or recording settings in either app. Compare image references and reviewed
fingerprint to the unchanged inputs. Check every configured environment stays
off. A bound-but-disabled fixture must retain cleanup and playback; it is
not the upgrade baseline. Invalid bindings must fail validation without
provisioning or capture. Compare the settings, resource counts, effective
role definitions and assignments in the mocks, not just the flag.

With the prior unbound settings and synthetic identities, start both apps,
complete an ordinary voice call and refuse an explicit recording request
without failing the call. Expect unavailable status (including an older
runtime without the field), no recording controls, workers, storage calls,
recording routes, sweeps or pending-run queries. Check the prior management
fingerprint still matches. Invalid settings must fail closed. Run enabled
scenarios below only with synthetic bindings; retain opt-in and non-test
refusals. Record evidence in ledger history, never raw environment values.

| Case | Evidence required from tests and comparisons |
| --- | --- |
| Defaults and omitted binding | Start from the prior unbound inputs. Verify ordinary speech, mute, stop and text; no disclosure, stored audio, new recording permissions, background audit queries, recording writes or extra billable probes. |
| Invalid inputs | Reject missing account/environment, malformed flag and non-`int` enablement before rollout. Verify no recording client or resource is created and the unchanged baseline still serves calls. Do not silently accept malformed configuration. |
| Upgrade | Exercise legacy status and permits with the new unbound apps, including a recording request. Confirm no media exchange with storage, additional model requests, recording-specific network calls, privacy or cost delta. Compare synthetic call and dependency counters with the baseline. |
| Rollback | In the same synthetic environment restore the prior application pair and unchanged inputs, in reverse upgrade order. Check status compatibility, admission, audio and cleanup again. No new state, migration, grant or data recovery may be needed. |

Inspect the effective merge-triggered workflows and record release-owner
evidence that no unauthorized publication or other affected operation can
run. [Publish Images](../../.github/workflows/images.yml) currently triggers
on `main` pushes. Without verified prevention, the first-operation review
and authorization requirements apply **before merge**. A failed run is not
prevention. If any check fails or isolation is uncertain, stop; no deferral
by assumption. Record CI and independent code/spec reviews on the final head.

## Targeted checks

```sh
uv run --directory code/backend --locked pytest tests/contract/test_voice_endpoint.py tests/load/test_recording_capacity.py
uv run --directory code/management --locked pytest tests/contract/test_recordings.py tests/browser/test_test_page.py tests/browser/test_theme.py
uv run --project code/tools --locked python code/tools/scripts/verify_terraform.py check
```

1. **US2, US1.** Exercise the [permit matrix](contracts/admission.md) through
   both apps. Check zero recorder calls for opt-out, disabled, stale or
   non-test paths. In both themes tab to the off switch above Start/mute;
   verify disclosure before the microphone prompt, visible focus and wrapping
   at 320 CSS px. Opt in once, check disabled switch and backend decision,
   stop, restart and verify off. Repeat with denied permission and another tab.
2. **US1, US7.** Send two distinguishable synthetic tones with a known silent
   gap, muted output and an interruption across a handoff. Compare decoded
   samples to accepted/sent frames and `ready` offsets. No dropped-generation
   output, transcripts or second recording. Repeat with slow and failed
   storage, short calls, disconnect, a reduced size cap and 600 s fake time.
   Expect bounded queues, playable prefix where present, failure evidence
   and unchanged call outcome and slot release across five actors.
3. **US3–US5.** Use the returned ID with the [management API](contracts/management.md).
   Play caller, assistant and mixed; compare a header range and an unaligned
   seek with slices of the offset response. Exercise the SC-003 client checks
   below with synthetic audible starts and a silent gap longer than 2 s.
   Confirm a prompt response with delayed rendering fails the check.
   Check 50 peaks/s per track,
   clipped last bin, invalid intervals and `416`. Verify no storage headers
   or download. Compare owner, other tester, editor, wrong environment and
   missing cases for all verbs. Check audit including each denial, no content
   in observability or audit, and no bytes released when audit is unavailable.
4. **US6.** Compare an owner's individual delete before upload, during capture
   and during finalization to a missing object's audited `404`. After stopping
   and finalizing, delete complete, failed and incomplete objects; check later
   ranges are denied. Drain a synthetic run spanning multiple pages. Force
   timeouts in verification and deletion, including a lost delete response.
   Check empty `202`, restart management, then repeat the same owner request.
   Verify no early deletes, durable progress, one owner audit with no double
   counting, and empty `204` only after verified erasure. A different owner
   gets the audited missing response and cannot advance the operation.
   Check foreign runs untouched. Advance to just before and exactly
   30 days. Delay the lifecycle scanner, exercise the sweep and prove no
   remaining blobs by day 31. Inspect a synthetic bound `int` plan for
   least privilege, regional networking, zero soft delete and safe disable.

## Authorized `int` qualification — deferred to #267

[#267](https://github.com/PerfectThymeTech/allegro/issues/267) owns all
steps below. Before the first activation or affected live operation,
whichever comes first, resolve and record all three independent domain
reviews against the resulting revision. These steps grant no authority. Require
clearance of #196, an independently reviewed green source, separate
publication approval, verified paired immutable digests, scans and anonymous
pulls, then review the new binding, fingerprint and rollback. Do not reuse
the prior pair. Obtain explicit permission for each operational step.

Only after protected [deployment](../../docs/runbooks/terraform-delivery.md),
verify reviewed images, configuration, quota for five simultaneous sessions,
private endpoint, effective permissions, alert delivery and real expiry
evidence. Use five distinct authorized test actors, explicit requests, fixed
synthetic input, identical revision, model, network and devices. No production
calls. Abort on privacy failure, extra slot losses or missing audit.

- SC-003: test each track choice at early, middle/interruption and late valid
  offsets, with both silent and audible starts. Use one client clock from
  uncached playback initiation to the first recording sample rendered by the
  player (including zero), not network response, buffering or device idle
  silence. Require ≤2 s for every start. For an audible start also require
  audible output within 2 s of the **same** initiation. For a silent start
  check the following tone arrives at its expected offset relative to the
  first rendered sample; never skip the gap. Report counts, failures and
  maxima separately for rendering and audible output.
- SC-004: alternate ten batches per condition at five occupied slots with
  recording off/on. Measure from `ready` to first audible greeting using the
  same client clock. Compare nearest-rank p95 (absolute relative difference
  ≤10%) and missing/expected audio frames per direction (absolute difference
  ≤0.1 percentage points), excluding intentional silence and cancellations.
  Report failures and timeouts, not just successful sessions.
- Record safe aggregate counts, methodology, environment, revision, dates,
  cost inputs and outcomes in [capacity](../../docs/capacity.md). Keep live
  results pending until evidenced; local doubles do not count. Delete test
  recordings after measurement and verify audit and not-found. Disable new
  capture on failure while preserving reads, erasure and cleanup.
