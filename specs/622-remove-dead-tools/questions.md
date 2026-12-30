---
feature: 622-remove-dead-tools
gate: clarify
round: 1
status: answered
presentation_id: P622-1
---

# Open questions: clarify round 1

Presentation ID: **P622-1**

**Answered** with Q1: A, Q2: A, Q3: A and Q4: A in a
[comment on pull request #636](https://github.com/PerfectThymeTech/allegro/pull/636#issuecomment-8228192841),
see the [clarifications](spec.md#clarifications). The list below stays as it was published.

Nothing is deleted yet. Answer on the pull request with one comment that starts with `@copilot`.
To accept all four recommendations:

`@copilot P622-1 Q1: yes, Q2: yes, Q3: yes, Q4: yes`

You can also name a letter, for example `Q2: B`. Questions you leave out stay open. These answers
don't approve the implementation; that is a separate question after the plan.

## Ready

## Q1: Links in finished specs

**Question:** How should the docs check treat links in finished specs that point to a file or section we delete?

Why it matters: Five links in spec 113 and one in spec 192 point to things this issue deletes. The docs check then fails, and a pull request may not edit another feature's directory. Without a decision, CI can't become green.

**Recommended:** Option A. Finished specs are history, so they may name things that no longer exist. This also helps with the next deletion.

| Option | Description |
| --- | --- |
| A | In `specs/`, the docs check no longer fails when a link to something outside `specs/` has lost its target. Links between specs and all links in `docs/` stay strict. A test covers this. The price: a mistyped link from a new spec to a guide or to code is no longer found. |
| B | You allow this pull request to edit the six links in specs 113 and 192. The constitution forbids that, and `SDD gates` rejects it, so you would have to change both first. |
| C | The linked files and headings stay as short stubs. The search then still finds the names, against the issue. |

Depends on: none. Covers: FR-006 in the [spec](spec.md).

## Q2: Leftovers of the removed tools

**Question:** Should we also delete `verify_release.py` and the recording in `check_environment.py` that only `rollout_report.py` reads?

Why it matters: The issue names neither. `verify_release.py` always reports the release as blocked, and otherwise runs only tests that CI runs anyway. Six of the nine tests in `test_release.py` belong to it, so deleting that file, as the issue asks, would leave the script without tests.

**Recommended:** Option A. Both are dead for the same reason as the tools in the issue. What `check_environment.py` checks and prints stays the same.

| Option | Description |
| --- | --- |
| A | Delete both, with their tests. |
| B | Delete `verify_release.py` with its tests. The recording and its tests stay. |
| C | Keep both. Only the three tests of `release_checks.py` and `release.yml` go; the rest of `test_release.py` stays. |

Depends on: none. Covers: FR-005 in the [spec](spec.md).

## Q3: Text about the device test

**Question:** Should the text in `docs/development-setup.md` about the later test with real devices and the real model go, too?

Why it matters: About 200 lines explain `verify_multimodal.py` and how to fill its private file `code/.local/multimodal-qualification.toml`. In between are limits for a test that hasn't run yet, for example five participants and 100 USD.

**Recommended:** Option A. The tool that reads the file is gone, and the main limits also stand in spec 002, where the test is still an open task.

| Option | Description |
| --- | --- |
| A | Delete all of it, from *Device and Endurance Scope Validation* to the end of *Concrete Azure Deployment Metadata Probe*. You can then delete your private file. |
| B | Delete it, but keep a short list of the limits and of what to review before the test. |

Depends on: none. Covers: FR-004 in the [spec](spec.md).

## Q4: Sign out before the pulls

**Question:** Should the rollback guide say to sign out of `ghcr.io` before the two `docker pull` lines?

Why it matters: Azure pulls the images without a sign-in. If you are signed in to `ghcr.io`, a private image also works for you, and the failure shows only during the rollback. The removed section avoided this with an empty Docker configuration.

**Recommended:** Option A. One short line keeps the check meaningful.

| Option | Description |
| --- | --- |
| A | One line `docker logout ghcr.io`, then the two pulls. You sign in again afterwards if you need to. |
| B | Only the two pulls. They show that the images exist, not that they are public. |

Depends on: none. Covers: FR-003 in the [spec](spec.md).
