# Implementation Plan: Console v2 - Judge a turn in Test Lab

**Branch**: `copilot/feature-judge-turns-in-test-lab` | **Date**: 2026-12-27 | **Spec**: [#372](spec.md)

## Summary

A new section below the trace of a turn asks the fitting judges and shows their results. It scores
with the service, request, permit and places of **Try it** (#139). The runtime learns one thing: a
request may bring the timing of the turn in place of a stored trace.

Rationale: scoring, its limits and its messages exist since #139, so this adds no role, container,
setting, model deployment, dependency, Terraform or storage;
[rejected alternatives](research.md).

## Technical Context

Python on both sides, hosted on Azure Container Apps: the FastAPI conversation runtime and the
Reflex management app. Tests use pytest and Playwright, checks Ruff and the type checker of
`ci.py check`. Judges come from the existing Cosmos DB container of #119. Nothing new is stored.

Flow: select a turn → **Judge this turn** → the page sends the conversation up to the turn and its
timing → the server checks role, setting, session and limits → it asks up to ten judges, two at a
time → each row shows its result as it arrives → the summary counts them. **Retry** repeats one row.

Layout: one section with a heading, the summary at its right, the button and one row per judge. It
stands between the trace and **Replay as text** and **Compare with…**. In a narrow panel the
sentence wraps below the name of the judge.

Reading order: heading, summary, button with its reason when it is off, then per judge the result in
words with an icon, the name, the sentence and, after an error, **Retry**.

Accessible use: results are words, never only a color or icon. A disabled button names its reason in
text that a screen reader gets too. **Retry** names its judge. Start and end of judging are one polite
status, not one per row. The focus stays where it is.

Diagram: the Mermaid flow "Judging" in `docs/architecture.md` gains the way of a Test Lab turn: page,
checks on the server, the same judge endpoint, and a result that is shown and never stored.

Diagram index: `docs/` has no separate index. The flow keeps its place under "Judging" in
`docs/architecture.md`; the Test Lab part of `docs/management-frontend.md` links to it.

Impact: a click sends the conversation of an editor's own test to the judges' model, at most ten
calls, or twenty if every first answer is unusable, and at most ten clicks a minute. Runs and **Try
it** send and get what they do today. No new Azure resource.

Rollout: merging activates nothing. The section needs the v2 shell (#297) and the evaluation setting
(#273), which are off everywhere. The runtime is deployed first. The independent security and
privacy reviews are due in #273, before the setting is first switched on.

Success and failure checks: every asked judge ends with a result or an error with its cause. The
existing `evaluation.judge` log line of the runtime counts results and refusals without any text.

Recovery: leave the evaluation setting off or revert the change. No data has to be repaired.

Checks: tests for what can go wrong on each side, and one keyboard journey in both themes. CI runs
`ci.py check` and `ci.py test`. See [validation](quickstart.md).

Evidence: {"track": "high-risk", "reason": "intentChanged, interaction, interface, security, privacy", "required": ["spec", "ledger", "scope", "expected outcome", "visual decision", "acceptance scenarios", "plan", "rationale", "checks", "research", "data model", "quickstart", "flow", "layout", "reading order", "accessible use", "contract", "compatibility", "impact", "rollout", "success and failure checks", "recovery", "diagram", "diagram index", "tasks", "current scope"]}

## Decisions left to the plan

- **Which judges.** The server asks each judge whether it can block a release, fits the channel and
  needs a case. The code that chooses names no type of judge.
- **The runtime loads nothing for such a request**, so stored conversations of people stay out of
  reach. The [contract](contracts/judge-endpoint.md) has the one new field.
- **Two fixed sentences live in the runtime** with the other fixed instructions: judge only the last
  answer, and what the tools returned is missing.
- **The server remembers whose session it is.** It notes the session ID, the person and the channel
  when a test is ready, in memory only ([rules](data-model.md#ownsession)). After a restart of the
  app, only a new session can be judged.
- **Agents and tools come from the revision that Test Lab already read** for the running test. A
  test of an own draft uses a copy that can't be read later.
- **Text leaves the browser only after a click**, in an event with exact types, so the existing
  guard refuses a malformed one before Reflex can log its values. The page state doesn't keep the
  text; **Retry** sends it again.
- **Results belong to a session and a turn number.** A result that arrives after a new session
  started is dropped.
- **One click is counted once**, before the first judge is asked. Each judge gets 65 seconds from its
  own start, as in **Try it**.

## Risks

| Risk | Control |
| --- | --- |
| Someone judges another person's session | The server's own note decides; an unknown and a foreign session get the same refusal |
| A conversation holds orders for the judge | Same instructions, data document and strict answer format as #139, no tools |
| Text or reasons in logs | No new log field; tests look for the text after a result, an error and a malformed event |
| Judging takes capacity from conversations | Same two places as **Try it**, and the runtime's check for a free slot stays |
| Runs or **Try it** change | The new field is optional and they never send it; their tests stay as they are |
| #451 and #461 change the same places | Own modules, small edits to shared files, merge `main` first |

## Constitution Check

Passes before and after design, without an exception.

- Hosting and storage stay as they are (I). The server decides about role, session and limits, and
  each judge gets only what it reads (II). Docs and the diagram change with the code (III).
- The runtime keeps the model call and the management app the choice of judges (IV). People's
  conversations keep their capacity (VI). No text is logged (VII). Tests come first (IX).
- Merged but switched off, with the independent reviews deferred to #273; the [ledger](gates.md) has
  the record that needs approval (X). Approval precedes code (XI).
- No second scoring, endpoint or stored value (XVI). The journey meets WCAG 2.2 AA in both themes
  (XVII).

## Project Structure

Paths are under `code/` unless they start with `docs/`.

- `backend/src/caller_runtime/domain/judging.py`, `backend/src/caller_runtime/services/judging.py`:
  the optional field and the two fixed sentences.
- `management/management_app/services/turn_judging.py` (new): which judges, own sessions and the
  request of a turn. Places, tries, attempts and time stay in `management_app/services/judging.py`.
- `management/management_app/adapters/text_relay.py`,
  `management/management_app/adapters/test_session_client.py`: note a session that is ready.
- `management/management_app/state/turn_judging.py`,
  `management/management_app/components/turn_judging.py` (new): results by turn, and the section.
- `management/management_app/components/turn_judging_js.py` (new): reads the turns after a click.
- `management/management_app/components/lab_turns_js.py`: the timing fix.
- `management/management_app/state/test_session.py`, `management/management_app/pages/test_lab.py`,
  `management/management_app/components/lab_audio_js.py`, `management/management_app/composition.py`:
  small edits that keep the assigned tools and connect the modules.
- Tests: `backend/tests/unit/test_judging.py`, `backend/tests/contract/test_judge_endpoint.py`,
  `management/tests/integration/test_turn_judging.py` (new),
  `management/tests/browser/test_turn_judging.py` (new), `management/tests/browser/test_test_lab.py`.
- `docs/architecture.md`, `docs/conversation-endpoints.md`, `docs/management-frontend.md`,
  `docs/configuration-guide.md`, `docs/security.md`, `docs/testing.md`.

## Other changes in flight

Merge `main` before the first code change and before the last push.

- **#451** (#158, save test cases) connects its own module to the same page and reads the turns after
  a click. If it is in `main` first, read them the same way.
- **#461** changes which judges can block a release. Because the server asks the judge, it needs no
  change here.
