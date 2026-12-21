# Implementation Plan: Test Lab conversation

**Branch**: `copilot/feature-console-v2-test-lab-conversation` | **Date**: 2026-12-21 | [Spec](spec.md) · [#132](https://github.com/PerfectThymeTech/allegro/issues/132)

## Summary

Deliver `/test` only in a disposable local fixture, **not in a shipped build**.
The separate qualification and activation issue [#299](https://github.com/PerfectThymeTech/allegro/issues/299)
is a child of #132 and stays open after this increment.
The management page owner owns the three journeys in [SC-001–003](spec.md#measurable-outcomes).
This is the first Test Lab increment of [#176](https://github.com/PerfectThymeTech/allegro/issues/176)
(2026-12-15 revision, wave 2). Reuse the shell (#127), controls (#123),
display components (#124) and audio visuals (#128). Leave the follow-ups in
[scope exclusions](spec.md#assumptions) separate. #121 is not required.

## Technical Context

Python 3.15, Reflex 0.11, existing FastAPI console relay, Chromium fixtures
with pytest, Playwright and the existing engine tests. No new dependencies,
API, store, infrastructure or model behavior. Each start uses the currently
published revision. The browser owns the [volatile view](data-model.md);
the [contract](contracts/test-lab.md) describes user and event boundaries.
In this diagram all identities, media and conversations are synthetic;
the existing relay talks only to the local runtime double.

```mermaid
flowchart LR
    P[Authorized candidate page] --> B[LiveAudio in browser]
    B -->|begin and control metadata only| S[TestConsoleState]
    B <-->|existing ticket and socket| M[Management relay]
    M <-->|one channel| R[Existing runtime]
    B -->|validated events| T[Local thread and announcements]
```

Keep [existing bounds](../../docs/configuration-guide.md#speech-device-and-buffer-behavior)
and [recovery](../../docs/runbooks/scaling.md#voice-session-behavior): one
active test per manager, five slots, ten minutes, 10 s admission and close
budgets, 250 ms capture and 500 ms playback buffers. No reconnect, retry
loop or additional model attempt. No new telephony or availability target:
this is the existing test tool, not a production call path.

## Constitution Check

**Enhanced (II, X, XI).** Keeping an ended transcript visible changes
sensitive data handling, even without persistence. Independent domain
reviews remain due before intent approval unless a human explicitly
defers both with approval of this exact fixture-only design. **No review
is deferred now.**

**Disabled increment proposal.** Only the reversible synthetic fixture is
eligible: [the test host and candidate are excluded from delivery](research.md#fixture-isolation).
No shipped registry, shared engine or environment changes. Removing the
fixture needs no migration. The [inactivity checks](quickstart.md#inactivity-before-merge)
are mandatory before merge, not evidence already obtained. If isolation or
rollback is uncertain, retain pre-approval reviews. If evidence changes,
stop affected work until reviews, proof and renewed approval cover it.

If explicitly deferred, the Test Lab page owner must link both independent
decisions in [#299](https://github.com/PerfectThymeTech/allegro/issues/299)
against the **resulting revision**, with reviewers, redacted evidence and
blocker resolutions, before first activation or any affected live operation,
whichever comes first (including planning, provisioning, deployment or
qualification). Reassess changes to that revision.

- **Privacy/security owner:** review post-End visibility, purge on replacement,
  departure, cached navigation or revocation, tester-only disclosure, consent,
  media disposal, jurisdiction and absence of new retention, logs or exports.
- **Management page owner independent of implementation:** review authorization
  on every entry point, stale callbacks, cleanup receipts, failure recovery,
  safe replacement and the isolation and rollback comparisons.

**After design:** No exception needed for planning. Preserve the existing
Azure, role, relay, storage and monitoring boundaries (I–VIII, XV–XVI).
Use only synthetic data. Never log or export content, credentials or peaks.
Reuse existing correlated admission, relay and cleanup outcomes. No additional
live writes, permissions, provisioned capacity or cost; fixture cost is local
browser execution. Test new behavior first (IX); independent code and spec
reviews, required CI, security scans and publication controls still apply
before merge (XIII–XV). No model, tool or routing changes (XVIII).

| Risk | Control and recovery |
| --- | --- |
| Sensitive remnants or wrong agent | Enforce server roles on every call, render only authorized names or a neutral label, clear the old view on replacement, loss of access or departure, including cached navigation. |
| Duplicate or stale work | Serialize admission and stop, fence timers/media by session, fail closed on overflow or ambiguous cleanup. Show existing recovery guidance; never infer release from time. |
| Untrusted content or inaccessible feedback | Use the existing safe DOM builder and separate announcements from streaming updates. Test hostile content, keyboard, layout and motion in both themes. |
| Accidental activation | Replace only the fixture registry's `test` binding, not `RELEASE`, `LEGACY` or production `V2`. Prove isolation with [comparisons](quickstart.md) before merge. Stop if another change invalidates that proof. |

Rollback: remove the fixture binding and revert the candidate change; verify
the previous `/test` and matched export/server pair. No migration. The
page needs a separately reviewed binding and separate human authorization
for any live checks and for the exact release, environment and audience. #295
does not activate this page. Before exposure the page owner verifies real
devices, actual screen-reader output, WCAG 2.2 AA and visual fit (XVII);
privacy and operations owners verify consent, jurisdiction, access, service
limits, monitoring and recovery for the target. No live action in this PR.

## Project Structure

Under `code/management/`, following the [research](research.md):

- `tests/editor_app.py`: only for an explicit local fixture opt-in from
  `code/tools/scripts/smoke.py`, copy `V2` and replace the `test` binding
  with `tests/lab_page.py` content and `TestConsoleState.enter_view` for
  both export and serving. Preserve role, route, alias, frame and notices.
- `tests/lab_page.py` and `tests/lab_audio_js.py`: extend `LiveAudio` in
  the fixture only. Reuse the unchanged engine, budget and worklet with
  a per-mount presentation adapter. Preserve validation, transport,
  `ConsoleSnapshot` and cleanup. No global patches or production imports
  of tests. If shared changes are needed, stop and reassess before editing.
- `tests/{unit,contract,browser}/`: compare legacy, plain v2 and synthetic
  Test Lab. Update `docs/configuration-guide.md`, `docs/management-frontend.md`
  and `docs/testing.md` with the feature, not as activation instructions.
