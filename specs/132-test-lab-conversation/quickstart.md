# Test Lab fixture verification

Planned checks after implementation, not live evidence. Use the repository
root and [locked Python setup](../../docs/development-setup.md#locked-python-preparation)
with [prepared feeds](../../docs/development-setup.md#public-and-local-feeds).
Use only local synthetic identities, isolated runtime doubles, fake media
and controlled clocks. No cloud credentials, real calls or recording activation.

```sh
uv run --project code/tools --no-sync python code/tools/scripts/ci.py frontend
uv run --project code/tools --no-sync python code/tools/scripts/ci.py quick
uv run --project code/tools --no-sync python code/tools/scripts/ci.py check
uv run --project code/tools --no-sync python code/tools/scripts/ci.py test
```

Run sequentially. The [full runner](../../docs/testing.md#running-management-tests)
owns disposable builds and browsers; quick alone is insufficient. Use
`editor_host_factory` with local mode, the published fixture graph and
synthetic `shell_v2` display **and explicit fixture opt-in** for the candidate.
Keep the unmodified legacy and plain v2 hosts as negative controls.

| Check | Expected evidence |
| --- | --- |
| SC-001 · access and limits | Test both roles, each alone with the switch off/on, neither and revoked access. Check page, control, ticket, socket and availability decisions, no startup on reload, one manager across tabs and a refused sixth slot. Exercise each [bound](data-model.md) at and over its limit, including multibyte input and simulated ten-minute expiry. No sensitive markers in URLs, storage, Reflex, logs or reports. |
| SC-002 · Text | Start by keyboard, try empty and multiline messages, double-send while connecting, hand over, stream and format a reply. Expect one opener, one first submit, one announcement per completed row, no mic, unsafe markup or unauthorized attribution. Check bottom follow and scroll-back. |
| SC-002 · Voice | Test denied and late permission, device fallback, recording off/on/unavailable, local mutes, levels and duration. Feed text at 0 and 500 ms: silent at 1499, one combined announcement at 1500. Repeat with a gap of exactly 1000 ms and longer; expect two independent rows. Change speaker or end before expiry and advance past the old deadline: no duplicate. Verify status, blank fragments, stale callbacks and formatting cannot replay words. |
| SC-003 · replace and end | Try wrong-channel input and both replacement directions. Cancel, then confirm with delayed, missing and complete cleanup. Verify no overlap, fresh identities, clean thread, frozen read-only normal ending, reasons on timeout/failure, prompt track disposal and no retained view after exit, cached return or access loss. |
| Accessibility | Test keyboard only, tab and dialog focus/return, both themes and motion preferences at 320, 767, 768, 1180 and 1181 px. Inspect announcement mutations, not a claim of screen-reader speech. |

## Inactivity before merge

Run these tests and configuration comparisons locally, without a deployment.
Inventory **every** shipped registry, export and server entry point and every
environment at the current base and proposed head. Include `RELEASE`, `LEGACY`,
plain `V2`, defaults, each `code/infra/environments/` binding and any added
selector. Exercise `int` both as shipped and with a synthetic matched
[#295 v2 shell](https://github.com/PerfectThymeTech/allegro/issues/295),
even if that shell has not shipped. Do not enable it.

For each combination compare the working base → head upgrade → restored
base, keeping each frontend, server, settings and reviewed fingerprint
together. Repeat with absent, partial, invalid and valid settings and with
mismatched pairs or fingerprints. Compare like-for-like with the baseline:
same working console or same safe refusal, never a fallback to the fixture.

| Evidence | Required result at each step |
| --- | --- |
| Registry and browser tests | Same `/test` content, load hook, roles, redirect, idle behavior, Start, Stop, cleanup and departure notice. Neither shell selection nor client input exposes the candidate. Only the opted-in synthetic host shows it; removing the opt-in restores plain v2. |
| Package and configuration comparison | Inspect release wheel, image inputs, compiled assets and routes for candidate code or imports. Expect none. Compare environment files, image references, settings, fingerprint inputs and infrastructure: no new binding, grants, provisioning, writes, media, recording, data exposure, retention, telemetry or live cost. |
| Teardown and recovery | Dispose the fixture and verify no residual access, media, pending callbacks or data. Revert the fixture change and recheck sign-in, authorization and the prior Test page with the last matched pair. No migration or live rollback exercise. |

Record base/head revisions, matrix rows, checks, owner and redacted results
in the ledger or PR for [#299](https://github.com/PerfectThymeTech/allegro/issues/299).
Never attach real content. Repeat on base or packaging changes. Missing,
uncertain or failing proof blocks merge and triggers [reassessment](plan.md#constitution-check).
