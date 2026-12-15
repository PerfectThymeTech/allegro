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
uv run --project code/tools --locked python code/tools/scripts/ci.py test
uv run --project code/tools --locked python code/tools/scripts/ci.py e2e
uv run --project code/tools --locked python code/tools/scripts/verify_docs.py
```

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
   seek with slices of the offset response. Check 50 peaks/s per track,
   clipped last bin, invalid intervals and `416`. Verify no storage headers
   or download. Compare owner, other tester, editor, wrong environment and
   missing cases for all verbs. Check audit including each denial, no content
   in observability or audit, and no bytes released when audit is unavailable.
4. **US6.** Delete one, then a synthetic run spanning multiple listing pages.
   Check foreign runs untouched, wrong owner indistinguishable from missing,
   one run audit, and later ranges denied. Advance to just before and exactly
   30 days. Delay the lifecycle scanner, exercise the sweep and prove no
   remaining blobs by day 31. Inspect mocked deployment for `int` only,
   least privilege, regional networking, zero soft delete and safe disable.

## Authorized `int` qualification — pending

Only after protected [deployment](../../docs/runbooks/terraform-delivery.md),
verify reviewed images, configuration, quota for five simultaneous sessions,
private endpoint, effective permissions, alert delivery and real expiry
evidence. Use five distinct authorized test actors, explicit requests, fixed
synthetic input, identical revision, model, network and devices. No production
calls. Abort on privacy failure, extra slot losses or missing audit.

- SC-003: from initiating each uncached playback to first audible sample on
  the client, test all track choices at non-silent start, middle/interruption
  and late offsets. Each must be ≤2 s. Report the maximum and sample count.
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
