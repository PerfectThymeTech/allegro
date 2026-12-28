# Implementation Plan: Console v2 - Simulated caller from a test session

**Branch**: `copilot/make-simulated-caller` | **Date**: 2026-12-28 | **Spec**: [#160](spec.md)

## Summary

A new button in Test Lab sends the conversation of the open page to the server. The server asks a
model for a caller that behaves like the person did, checks it and opens the existing form for a new
caller with it. The runtime gets one more path for this, beside the one for a caller's next message.

Rationale: whose session it is (#372), the protected way to the model (#156) and the form (#140)
exist already, so this adds no role, container, setting, model deployment, dependency, Terraform or
storage; [rejected alternatives](research.md).

## Technical Context

Python on both sides, hosted on Azure Container Apps: the FastAPI conversation runtime and the
Reflex management app. Tests use pytest and Playwright, checks Ruff and the type checker of
`ci.py check`. A saved caller goes to the existing Cosmos DB container of #119, as today.

Flow: **Make simulated caller** → the page sends its conversation → the server checks role, setting,
session and limits → it asks the runtime, and once more if the answer doesn't fit → the callers page
opens the form for a new caller, which ends the test → the editor checks and saves it. After an
error Test Lab says why and offers **Try again**; the test goes on.

Layout: the button stands in the header of Test Lab, directly after **Save to dataset**. The reason
why it is off, the waiting text or the error stands beside it and wraps below it in a narrow window.
The notice stands above the fields of the form.

Reading order: in Test Lab the button, then its reason, the waiting text, or the error with **Try
again**. In the form the notice, then the fields from top to bottom.

Accessible use: the reason of a disabled button is text that a screen reader gets too. Waiting and
errors are one polite status. **Try again** disappears after a click, so the focus goes to the button
beside it. When the form opens, the focus goes to the notice.

Diagram: `docs/architecture.md` gets a small Mermaid flow after "Trying a caller". It shows the page,
the checks on the server, the runtime, the check with the caller's format, and the open form that
only **Save** stores.

Diagram index: `docs/` has no separate index. The flow stands with the simulated callers in
`docs/architecture.md`; the Test Lab and Simulated callers parts of `docs/management-frontend.md` link
to it.

Impact: a click sends the conversation of an editor's own test to the model that already plays
simulated callers, at most twice, and at most ten clicks a minute. Runs, **Try it** and **Judge this
turn** send and get what they do today. No new Azure resource.

Rollout: merging activates nothing. The button needs the v2 shell (#297) and the evaluation setting
(#273), which are off everywhere. The runtime is deployed first. The independent security and privacy
reviews are due in #273, before the setting is first switched on.

Success and failure checks: within 30 seconds every click leads to an error with its cause or starts
to open the form. A new `evaluation.written_caller` log line of the runtime counts results and refusals by
code and duration, without any text.

Recovery: leave the evaluation setting off or revert the change. No data has to be repaired; a caller
that was saved is a normal one.

Checks: tests for what can go wrong on each side, and one keyboard journey in both themes. CI runs
`ci.py check` and `ci.py test`. See [validation](quickstart.md).

Evidence: {"track": "high-risk", "reason": "intentChanged, interaction, interface, security, privacy", "required": ["spec", "ledger", "scope", "expected outcome", "visual decision", "acceptance scenarios", "plan", "rationale", "checks", "research", "data model", "quickstart", "flow", "layout", "reading order", "accessible use", "contract", "compatibility", "impact", "rollout", "success and failure checks", "recovery", "diagram", "diagram index", "tasks", "current scope"]}

## Decisions left to the plan

- **Same way in as Judge this turn.** The page reads its messages with the existing `labTranscript`
  and sends them in an event with exact types, so the existing guard refuses a malformed one before
  Reflex can log its values. `OwnSessions` says whose session it is and which channel it has.
- **The runtime path loads no stored conversation**, like the judging of a last turn. Sign-in, permit,
  limits and place come from the code that both existing paths share. See the
  [contract](contracts/written-caller-endpoint.md).
- **Two checks.** The runtime checks the structure and the size of the answer. The management app
  checks it with the existing `Caller` model, after it has added the channel and the judges. Only an
  empty list of judges is tolerated there; **Save** checks everything.
- **30 seconds** cover waiting for a place, both attempts and the checks, until Test Lab opens the
  callers page. That page keeps its own limit for loading. Only an unusable answer is asked for again.
  Any other error is shown at once.
- **The open page has its own clock.** It starts with the click, because a lost connection can delay
  the server's answer. A ready caller waits in Test Lab's page state until the page confirms that this
  click still waits; only then does the server hand it over and open the form. When the page's clock
  runs out first, it shows the same error, and a late answer opens nothing.
- **Persona values.** The model gets the suggestions of the form as a list. They move from the form
  to `models/evaluation.py`, so there is one place for them. The `Persona` model allows any short
  text, so the model may write its own when none fits, for example for a French conversation.
- **The form takes the text once.** It waits in the callers page state on the server, with the key of
  the person. Opening the form takes it; **Keep editing**, another person or a lost role removes it.
  Waiting text triggers the question about unsaved changes, also when the address stays the same.
  `saved` is the empty new caller, as for a typed one, so the form counts as unsaved and the rest of
  the form works unchanged.
- **A reload empties the form, a connection loss doesn't.** The form remembers the page load that
  opened it, see [the way to the form](data-model.md#way-to-the-form).
- **A late answer changes nothing.** After a new session or after leaving Test Lab it is dropped.

## Risks

| Risk | Control |
| --- | --- |
| Someone uses another person's session | The server's own note decides; an unknown and a foreign session get the same refusal |
| A conversation holds orders for the model | It is one JSON document that is called data, with fixed instructions, a strict answer format and no tools; the editor reads the result before **Save** |
| Real personal details end up in a stored caller | The model is told to replace them, and the notice asks the editor to check. Only the editor's **Save** stores anything |
| Text in logs or the address | No new log field with text; the address is only `/callers?caller=new`; tests look for the text |
| Writing takes capacity from conversations | Same places as the next message of a caller, and the runtime's check for a free slot stays |
| The answer is cut off by the model's output limit | The instructions ask for short texts; a cut answer counts as unusable |
| #471 changes `composition.py` and `page_registry.py` too | Own modules, a few lines in shared files, merge `main` first |

## Constitution Check

Passes before and after design, without an exception.

- Hosting and storage stay as they are (I). The server decides about role, session and limits, and the
  model gets only the conversation and the list of values (II). Docs and the diagram change with the
  code (III).
- The runtime keeps the model call, the management app the form and its rules (IV). People's
  conversations keep their capacity (VI). No text is logged (VII). Tests come first (IX).
- Merged but switched off, with the independent reviews deferred to #273. The [ledger](gates.md) has
  the record that needs approval, and T003 and T004 have the checks that prove it (X). Approval precedes code (XI).
- No second scoring, reader, form or list of values (XVI). The journey meets WCAG 2.2 AA in both
  themes (XVII).
- No agent that talks to people changes. The new instructions get a manual Test Lab check with the
  real model (XVIII). It needs the setting, so it comes after the independent reviews, in a test
  environment with made-up conversations that #273 allows, and before other editors get the button.

## Project Structure

Paths are under `code/` unless they start with `docs/`.

- `backend/src/caller_runtime/domain/written_caller.py` (new): request, fixed instructions and answer
  format. `backend/src/caller_runtime/services/judging.py` and
  `backend/src/caller_runtime/api/judge.py`: one method and one path.
  `backend/src/caller_runtime/metrics.py` and `backend/src/caller_runtime/observability.py`: the
  path and the codes of the log line.
- `management/management_app/services/session_caller.py` (new): checks, limits, both attempts and the
  finished form content. `management/management_app/adapters/judge_client.py`: the request.
- `management/management_app/models/evaluation.py`,
  `management/management_app/components/caller_editor.py`: the moved suggestions, and the notice.
- `management/management_app/state/callers.py`: takes the written text once.
- `management/management_app/state/session_caller.py`,
  `management/management_app/components/session_caller.py`,
  `management/management_app/components/session_caller_js.py` (new): the button and its texts.
- `management/management_app/pages/test_lab.py`, `management/management_app/components/lab_audio_js.py`,
  `management/management_app/composition.py`, `management/management_app/page_registry.py`: a few lines
  that connect them.
- Tests: `backend/tests/unit/test_written_caller.py` (new),
  `backend/tests/contract/test_judge_endpoint.py`, `backend/tests/contract/test_route_inventory.py`,
  `management/tests/integration/test_session_caller.py` (new),
  `management/tests/browser/test_session_caller.py` (new), and the stand-in in
  `management/tests/editor_app.py`.
- `docs/architecture.md`, `docs/conversation-endpoints.md`, `docs/management-frontend.md`,
  `docs/configuration-guide.md`, `docs/security.md`, `docs/testing.md`.

## Other changes in flight

Merge `main` before the first code change and before the last push. **#471** is in review and changes
`composition.py` and `page_registry.py`; whichever is merged second takes both changes.
