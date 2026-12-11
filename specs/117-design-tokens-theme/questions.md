---
feature: 117-design-tokens-theme
gate: analyze
round: 1
status: answered
---

# Open questions: analyze round 1

The agent paused because these decisions need a human. Answer them from any
device (GitHub web, GitHub Mobile, VS Code, Copilot CLI, or the Copilot app):

- **On the pull request**, add one comment that starts with `@copilot`, for
  example: `@copilot Q1: A, Q2: A, Q3: B, Q4: A, Q5: accept: low risk, Q6: A`.
- **In a live agent session**, answer in chat when the agent asks.

`yes` or `recommended` accepts the recommended option. You can also answer in
your own words in five words or fewer for short-answer questions. Write
`defer Qn: <reason>` to defer a low-impact clarify question, or
`accept Qn: <reason>` to accept a LOW or MEDIUM analyze finding as a known risk.

Analyze pass 1 found six findings: one CRITICAL, one HIGH, three MEDIUM and
one LOW. Every FR has at least one task, and the constrained fields in
`data-model.md` are cited by their implementing tasks.

**Answers** (@marvinbuss, PR comment 7622620063): Q1: A, Q2: A, Q3: A, Q4: A, Q5: A, Q6: A.
Applied to `spec.md` (Clarifications, Edge Cases, SC-006, Assumptions), `tasks.md` (T007, T013, T017, T019, T024, T028, T029, new T033, dependencies) and the `plan.md` test table.

## Q1: Tests for primary buttons and control borders come after the code

**Question:** How should we write the tests for primary actions using the `--btn` gradient (FR-022) and for control borders using `--control-line` (FR-016) before the restyle tasks implement them? (C1, CRITICAL)

Why it matters: Principle XII says tests MUST be written before or with the
implementation and MUST fail without it. T019 to T023 (Phase 5) restyle the
buttons and controls, but the only browser check for the gradient is T028 in
Phase 7, which passes the moment it is written. Nothing checks that controls
use `--control-line` instead of the decorative `--line`. A constitution
conflict can't be accepted as a risk.

**Recommended:** Option A: one new test task in Phase 5, before the restyle,
keeps the test-first order. It checks both criteria in a real browser and in
both themes, which is how a user sees them.

| Option | Description |
| --- | --- |
| A | Add T033 [US3] to the Phase 5 tests, before T019. It adds failing browser tests to `tests/browser/test_theme.py` for both themes. The sign-in link and `.caller-button-primary` have the `--btn` gradient and white text. The computed border colour of an input, a select and a textarea on the Community and Agent and Settings pages equals the resolved `--control-line`. Move the FR-022 bullet out of T028. T019 to T023 make T033 pass. |
| B | Move all of T028 into the Phase 5 tests before T019, relabel it [US3], and extend it with the `--control-line` border check. US5 keeps only T029. |
| Short | Your own resolution (10 words or fewer) |

## Q2: The focus ring test can't pass when Phase 4 ends

**Question:** How should we make T013's focus-ring tests pass at the end of Phase 4, when today's 3 px focus rule in `frame.py` still overrides the new global ring? (I1, HIGH)

Why it matters: T017 says T012 and T013 pass. But `FRAME_CSS` in
`components/frame.py` (lines 196–197) keeps
`.caller-frame :focus-visible, .caller-login a:focus-visible { outline: 3px … }`
until T019 removes it in Phase 5. That selector outranks the zero-specificity
`:where(:focus-visible)` ring, so the sign-in link and Menu button tests stay
red, and the Phase 4 session ends with failing tests.

**Recommended:** Option A: it is a two-line removal that belongs with the
focus ring itself, so each phase still ends green.

| Option | Description |
| --- | --- |
| A | T017 also deletes the 3 px focus rule from `FRAME_CSS` in `components/frame.py`. The "remove the 3 px focus rules" bullet comes out of T019. |
| B | Move the sign-in link and Menu button focus bullets out of T013 into a new US3 test task. They then pass after T019. |
| Short | Your own resolution (10 words or fewer) |

## Q3: Existing browser suites in both themes

**Question:** How should SC-006 ("the existing browser tests … pass in both themes") be verified, given that T029 runs those suites only once and each suite opens its own `browser.new_context(...)` without a colour scheme? (I2, MEDIUM)

Why it matters: Playwright defaults to light, so as planned the dark theme is
never exercised by the existing suites. Running them in dark means editing
every suite's `new_context` call, which goes beyond the colour-only test
changes that SC-006 allows.

**Recommended:** Option A: theme classes change only CSS variables, never the
DOM. A structural comparison per view proves "unchanged in both themes"
without editing seven suites or doubling the browser run time.

| Option | Description |
| --- | --- |
| A | Narrow SC-006: the existing suites pass unchanged in the default theme. Extend T028: for each User Story 5 view, the set of `data-testid` values, landmarks and visible text is identical in light and dark. |
| B | Add a `--color-scheme` pytest option and a shared context fixture that the seven suites use. CI runs the browser suites in both themes, which doubles their run time and edits each suite's setup. |
| C | Accept as a known risk (MEDIUM). |
| Short | Your own resolution (10 words or fewer) |

## Q4: Browsers that block site storage

**Question:** How should we handle the edge case "Browser storage unavailable (blocked or private mode) … nothing fails" (spec.md line 192), which this feature can't deliver for blocked storage? (U1, MEDIUM)

Why it matters: when a browser blocks site storage, reading it throws. Reflex
reads `sessionStorage` without a guard to get its connection token
(`reflex_base/.templates/web/utils/state.js`, line 152), and so does its theme
provider for `localStorage` (`react-theme.js`). So the console already fails
to start in that setting, whatever the theme. Private windows are fine:
storage works there and is cleared when the window closes. No task tests
either case.

**Recommended:** Option A: it states what the console can actually do,
keeps Reflex's own code (Principle V, research R1) and tests the private-window
case that users really hit.

| Option | Description |
| --- | --- |
| A | Narrow the edge case in `spec.md`. A private window keeps the choice for that window and follows the OS in a new one. Storage that the browser blocks outright is out of scope, because Reflex itself needs it (record this under Assumptions). Add a T007 bullet: a fresh browser context with no stored value follows the OS. |
| B | Keep the edge case. Add tasks that replace Reflex's theme provider and token storage with guarded custom code (larger change, against research R1). |
| C | Accept as a known risk (MEDIUM). |
| Short | Your own resolution (10 words or fewer) |

## Q5: Theme switch during a test call or with a dialog open

**Question:** Should a browser test cover the edge case "theme switch during a running test call or an open dialog: the call and the dialog continue" (spec.md line 207), which no task tests today? (G1, MEDIUM)

Why it matters: the switch runs on the client only, so the risk is low. But
the spec lists the case, and without a test a later change could reset the
Test page or close a dialog on a switch. The profile dialog is modal, so only
an OS preference change can switch the theme while it is open.

**Recommended:** Option A: the browser host already runs a text test session
(`test_console_published_text_uses_owned_runtime_without_microphone`), so the
test is cheap.

| Option | Description |
| --- | --- |
| A | Add to T013: with the profile dialog open and `theme` set to `system`, changing the emulated OS preference keeps the dialog open and recolours it. On the Test page, with a text test session running, clicking the theme button keeps the session, its transcript and its status. |
| B | Test only the dialog case, and drop the test call from the edge case. |
| C | Accept as a known risk (MEDIUM). |
| Short | Your own resolution (10 words or fewer) |

## Q6: Stale task references in tasks.md

**Question:** Should we fix two wrong cross-references in `tasks.md`? (I3, LOW)

Why it matters: the Phase 2 purpose (line 32) says `COLORS`, `FONT_FAMILY` and
`FOCUS_RING` stay "until T026", but T024 removes them. The dependency note
(line 234) says T013 tests focus on the theme button and so needs T008, but
that focus check is in T007. Wrong references can send the implementer to the
wrong task.

**Recommended:** Option A: two one-line corrections with no change in scope.

| Option | Description |
| --- | --- |
| A | Change "until T026" to "until T024". Rewrite the US2 dependency note: US2 depends on Phase 2 only, and T007 covers focus on the theme button. |
| C | Accept as a known risk (LOW). |
| Short | Your own resolution (10 words or fewer) |
