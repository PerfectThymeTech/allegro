# Implementation Plan: Console v2 Test Lab page

**Branch**: `copilot/feature-console-v2-test-lab-conversation-page` | **Date**: 2026-12-26 | **Spec**: [#346](spec.md)

## Summary

Move the tested page and its audio script from the tests into the product, and
let `/test` return that page when `registry.v2` is true. Delete the test copies
and the switch that selected them, so the existing browser tests run against
the product page.

Rationale: the page was designed, built and tested in
[#132](../132-test-lab-conversation/plan.md), and already uses the product's
state and audio engine. Moving it keeps one tested copy;
[rejected alternatives](research.md).

## Technical Context

Existing Python 3.15 management app with Reflex, pytest and Playwright. No new
dependency, endpoint, setting, storage or hosting. The page registry already
chooses pages by console, as Overview and Agent Studio do.

Flow: open `/test` → idle → the first message starts text, or the microphone
button starts voice → **End** keeps a read-only thread → **New session** starts
fresh. The [diagram in the management guide](../../docs/management-frontend.md)
stays correct.

Layout: page header with **New session**; below it one card with the session bar,
thread and composer, and **Behind the scenes** to its right, or below it at
1180 px or less.

Reading order: header, session bar, thread, composer, **Behind the scenes**.

Accessible use: unchanged from #132, and checked by its tests: keyboard, focus
return, one announcement per finished turn, reduced motion and both themes.

Checks: the #132 browser and unit tests, pointed at the product page. New tests
cover only who gets which page: v2 against today's console, the roles, and an
absent or invalid console selection. Lint, types and tests run through `ci.py`;
see [validation](quickstart.md).

## Who may ask if recording is available

Any signed-in tester gets that yes or no, even one who may not open Test Lab, as
today ([Q4](spec.md#clarifications)). Only the test setup enforced the stricter
rule of #132 FR-001, so T001 corrects that one test and `api/test_sessions.py`
stays unchanged. #299 [still asks for the stricter check](https://github.com/PerfectThymeTech/allegro/issues/299#issuecomment-7907602708)
in its own reviewed change before activation; this plan neither makes nor
waives it.

## Constitution Check

**Before design.** Enhanced (X): the page keeps an ended conversation visible,
which #132 treated as a change to sensitive data handling. Two independent
reviews are therefore due before intent approval: privacy and security, and the
management page owner. @marvinbuss deferred them to
[#299](https://github.com/PerfectThymeTech/allegro/issues/299) for the test
fixture only. **For the product page nothing is deferred yet.** Either the
reviews happen first, or he defers them in his own answer with the approval.

**Disabled increment.** If he does, this is why the page stays inactive:

- With no selection the app uses today's console, and an invalid selection
  stops the start. No checked-in environment selects v2.
- Unlike the fixture, the page **ships in the package**. The proof is therefore
  that no environment selects it, not that it is missing.
- The page adds no grant, provisioning, write, cost or data flow.
- To undo it, revert the commits. Nothing is stored, so nothing is migrated.
  If v2 were ever selected, selecting today's console brings the old page back.

Both reviews must then be recorded in #299 against the resulting revision before
v2 is first switched on ([#297](https://github.com/PerfectThymeTech/allegro/issues/297))
or any affected live work, whichever comes first. Pull request reviews are never
deferred.

**Threats and failures.** The page can show nothing the server withholds: a
person without the roles gets no page, permit or session. The main risk is the
ended conversation, which stays readable until a new session, leaving the page
or losing access. Failed starts, lost connections and unconfirmed cleanup keep
#132's handling, and its tests cover them on the product page.

**After design.** No other exception. The server checks roles for the page,
permits and sockets as today (II), docs change with the code (III), tests come
first (IX), approval precedes code (XI), and #132's accessibility checks run
against the product page (XVII).

Evidence: {"track": "standard", "reason": "intentChanged, interaction", "required": ["spec", "ledger", "scope", "expected outcome", "visual decision", "acceptance scenarios", "plan", "rationale", "checks", "research", "data model", "quickstart", "flow", "layout", "reading order", "accessible use", "tasks", "current scope"]}

## Project Structure

Paths are under `code/management/` unless they start with `docs/` or `code/`.

- `tests/lab_page.py` → `management_app/pages/test_lab.py`, without the
  fixture's registry helpers.
- `tests/lab_audio_js.py` → `management_app/components/lab_audio_js.py`.
- `management_app/page_registry.py`: `_test` returns the new page for v2 and
  keeps `TestConsoleState.enter_view` for both.
- `tests/editor_app.py`, `code/tools/scripts/smoke.py` and
  `code/tools/tests/test_smoke.py`: remove the `test_lab` switch and its extra
  recording check, so selecting v2 is enough.
- Tests that import the moved files or expect the old page in v2:
  `tests/unit/test_frame_components.py`, `tests/unit/test_test_console.py`,
  `tests/contract/test_entrypoint.py`, `tests/browser/test_test_lab.py`,
  `tests/browser/test_test_console_formatting.py`, `tests/browser/test_frame.py`.
- `docs/management-frontend.md`, `docs/configuration-guide.md` and
  `docs/testing.md`: replace the text that calls the page a fixture. The
  existing diagram stays.

Unchanged: `pages/test_console.py`, `components/live_audio.py`,
`state/test_console.py` and `api/test_sessions.py`.
