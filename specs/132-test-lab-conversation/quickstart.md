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
synthetic `shell_v2` display for the candidate. Retain existing legacy tests.

| Check | Expected evidence |
| --- | --- |
| SC-001 · access and limits | Test both roles, each alone with the switch off/on, neither and revoked access. Check page, control, ticket, socket and availability decisions, no startup on reload, one manager across tabs and a refused sixth slot. Exercise each [bound](data-model.md) at and over its limit, including multibyte input and simulated ten-minute expiry. No sensitive markers in URLs, storage, Reflex, logs or reports. |
| SC-002 · Text | Start by keyboard, try empty and multiline messages, double-send while connecting, hand over, stream and format a reply. Expect one opener, one first submit, one announcement per completed row, no mic, unsafe markup or unauthorized attribution. Check bottom follow and scroll-back. |
| SC-002 · Voice | Test denied and late permission, device fallback, recording off/on/unavailable, local mutes, levels and duration. Feed text at 0 and 500 ms: silent at 1499, one combined announcement at 1500. Repeat with a gap of exactly 1000 ms and longer; expect two independent rows. Change speaker or end before expiry and advance past the old deadline: no duplicate. Verify status, blank fragments, stale callbacks and formatting cannot replay words. |
| SC-003 · replace and end | Try wrong-channel input and both replacement directions. Cancel, then confirm with delayed, missing and complete cleanup. Verify no overlap, fresh identities, clean thread, frozen read-only normal ending, reasons on timeout/failure, prompt track disposal and no retained view after exit, cached return or access loss. |
| Accessibility | Test keyboard only, tab and dialog focus/return, both themes and motion preferences at 320, 767, 768, 1180 and 1181 px. Inspect announcement mutations, not a claim of screen-reader speech. |

**Inactivity before merge:** compare base and candidate release registries,
exports, server routes, reviewed settings and every checked-in environment.
Include plain v2 without the test fixture, missing/invalid settings, upgrade
and rollback. Expect the old `/test` or unchanged safe rejection, no new
selection path, grants, media, writes, cloud resources or cost. Record
revision, fixture, owner, checks and redacted outcomes in the ledger or PR.
Block merge on a skipped required case, changed live effect or failed check.
See [plan](plan.md#constitution-check) for separate pre-release obligations.
