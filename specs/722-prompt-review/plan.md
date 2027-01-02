# Implementation Plan: AI review of a prompt with suggestions to apply

**Branch**: `copilot/feature-console-v2-ai-review-prompt` | **Date**: 2027-01-02 | **Spec**: [#722](spec.md)

## Summary

The Instructions tab gets **Review prompt**. The management app collects the texts that the agent
really gets, checks them for secrets and sends them in one request to the conversation runtime. The
runtime asks its existing text model and returns one sentence and up to eight suggestions. They live
only in the state of the open page. **Apply** and **Undo** are ordinary edits of the draft.

Rationale: the protected way to the model, its limits and its free places exist for the judges, and the
draft, the size limits and the secret check exist for the prompt editor. So this adds one path, one
service, one page state and one view, but no role, setting, container, model deployment, dependency,
Terraform or storage; [rejected alternatives](research.md).

## Size

@marvinbuss set a limit of **560 new lines** of product code in total, with the command for the fixed set.
The estimate is **554 lines**: 489 for the feature and 65 for the command (FR-022), which only a
maintainer uses. Tests, docs and the JSON file with the examples aren't counted.

| File (under `code/`) | New lines | What for |
| --- | ---: | --- |
| `backend/src/caller_runtime/domain/prompt_review.py` (new) | 95 | Request, fixed instructions, answer format, check of the answer |
| `backend/src/caller_runtime/services/judging.py` | 10 | One method beside `written_caller` |
| `backend/src/caller_runtime/api/judge.py` | 16 | The path |
| `backend/src/caller_runtime/adapters/foundry_judge.py` | 4 | A longer answer for this request only |
| `backend/src/caller_runtime/observability.py`, `backend/src/caller_runtime/metrics.py` | 4 | Name and codes of the log line |
| `management/management_app/adapters/judge_client.py` | 14 | The request to the runtime |
| `management/management_app/services/prompt_review.py` (new) | 88 | Texts of the agent with the handovers as the runtime offers them, secret check, limits, clock, cancel |
| `management/management_app/composition.py` | 6 | Connects the service |
| `management/management_app/state/prompt_review.py` (new) | 134 | Review of the page, find a passage, follow an applied text, apply, undo, dismiss |
| `management/management_app/pages/studio_inspector/prompt_review.py` (new) | 105 | Button, summary and cards |
| `management/management_app/pages/studio_inspector/instructions.py` | 10 | Places the review and tells it about edits and **Restore default** |
| `management/management_app/pages/studio.py` | 3 | Forgets the review when the page is left |
| **Feature** | **489** | |
| `management/management_app/services/prompt_review_check.py` (new) | 65 | Command for the fixed set |
| **Total** | **554** | |

The prompt field gets no marks for an applied text, as decided in Q14. The command and **Apply all** stay.

If a task shows that all new lines together would pass 560, the work stops and asks.

## Technical Context

Python on both sides, hosted on Azure Container Apps: the FastAPI conversation runtime and the
Reflex management app. Tests use pytest and Playwright, checks Ruff and the type checker of
`ci.py check`. Nothing is stored. The review must arrive within 30 seconds of the click.

Flow: **Review prompt** → the server checks role, setting, limits and every text for secrets → one
request to the runtime, which asks the model → the runtime drops suggestions without a real passage →
the cards appear → **Apply** changes the draft, and the card says **Applied** → **Undo** or **Dismiss** →
the editor saves as always. **Cancel** or an error ends the review, and the draft stays as it is.

Layout: below the prompt field, in the opened layer of the agent prompt: **Review prompt** and, while
it runs, **Cancel**. Below it the status, the summary with **Apply all**, and one card per suggestion
with the label **Important** or **Optional**, title, reason, old text, a field with the new text,
**Apply** and **Dismiss**. Everything stands in one column and wraps, also at 320 px.

Reading order: button, **Cancel**, status, summary, **Apply all**, then the cards from top to bottom.
On a card: label and title, reason, old text, new text, reason why it can't be applied, buttons.

Accessible use: every card is a list item with a heading. One polite live region announces the start, the
result, an error and each applied, undone or dismissed suggestion. The buttons name their
suggestion. The focus goes from **Apply** to **Undo** and back, after **Dismiss** to the next card or
the summary, after **Apply all** to the summary, and from a vanished **Cancel** to **Review prompt**.
That button stays focusable while a review runs, and a second click does nothing. The card says
**Applied** in words, so colour is never the only sign.

Diagram: `docs/architecture.md` gets a small Mermaid flow "Reviewing a prompt" after "Making a
simulated caller from a test". It shows the page, the checks on the server, the runtime with the
model, and the draft that only **Save draft** or **Publish** stores.

Diagram index: `docs/` has no separate index. The flow stands beside the other uses of the judge path in
`docs/architecture.md`, and the parts about the Instructions tab in `docs/management-frontend.md` and
`docs/configuration-guide.md` link to it.

Impact: a click sends the texts of one agent once to the model that already judges conversations, at
most ten times a minute per editor together with the other tries of the judges. Runs, **Try it** and
calls send and get what they do today. No new Azure resource.

Rollout: merging activates nothing. `int` runs the images whose tags are pinned in
`code/infra/environments/int/int.tfvars.json`, and this change doesn't touch them. The button first
appears when somebody changes these tags. The runtime is deployed before the management app. The
independent security and privacy review is due before that change, and the owner's reviews later; see
principle X below.

Success and failure checks: within 30 seconds every click ends with a review or a sentence that says
why not. The log line `evaluation.prompt_review` counts results and refusals by code and duration,
without any text. Before a release beyond `int`, a maintainer runs the fixed set (SC-001 to SC-003).

Recovery: revert this change, or go back to the older image tags. No data has to be repaired, because
nothing is stored; an applied suggestion is normal text of the draft.

Checks: tests for what can go wrong on each side, and keyboard journeys with the accessibility check in
both themes. CI runs `ci.py check` and `ci.py test`. See [validation](quickstart.md).

Evidence: {"track": "high-risk", "reason": "intentChanged, interaction, interface, security, privacy", "required": ["spec", "ledger", "scope", "expected outcome", "visual decision", "acceptance scenarios", "plan", "rationale", "checks", "research", "data model", "quickstart", "flow", "layout", "reading order", "accessible use", "contract", "compatibility", "impact", "rollout", "success and failure checks", "recovery", "diagram", "diagram index", "tasks", "current scope"]}

## Decisions left to the plan

- **Labeled texts.** The request has the prompt, the description and a list of label and text for
  everything around them, such as "Global prompt (voice)" or "Tools". The labels are the names that the
  editor sees. So one loop checks all texts for secrets and names the right one, and a suggestion can
  say where a contradicting text is.
- **The runtime checks passages.** It drops a suggestion whose passage isn't in the prompt or the
  description it was sent, and sorts important ones first. The page and the fixed set thus judge the
  same result. The management app checks what it already knows: secrets and the limit of the field.
- **One request, one clock.** 28 seconds on the server cover the wait for a place and the answer, so the
  result is on the page within 30. An unusable answer isn't asked for again (FR-005).
- **Cancel ends the request** of the management app and frees its place at once. The runtime finishes
  its own request to the model, for at most 30 seconds, as it does for the judges.
- **A passage must be found exactly once** in the current draft before it is applied. An applied text is
  followed by its place, not searched, so **Undo** never hits the same words elsewhere. When its place
  isn't clear after an edit, **Undo** goes off (Q11). A passage that reaches across a removed text no longer
  fits, and **Restore default** counts as an edit. The rules are in the
  [data model](data-model.md#finding-a-passage).
- **The handovers are the ones the runtime offers.** The service starts from the rows of the Handovers tab
  and adds what only the runtime knows: the further agents behind Routing and its fixed sentences. The
  examples that both apps share, and a test that compares the sentences, keep both sides equal.
- **The fixed set goes the same way as a click**: from the management app to the running runtime, one
  example at a time and at most ten a minute. So it shares the judges' places, and conversations go first.
- **The secret check sees the whole field** as it would be after the change, because a removed or
  inserted passage can join two harmless parts to a secret.
- **Apply uses the existing edit event** of the draft, so unsaved changes, checks and saving work
  unchanged.

## Risks

| Risk | Control |
| --- | --- |
| A prompt holds orders for the reviewer | One JSON document that is called data, fixed instructions, a strict answer format and no tools; examples with such an order in the fixed set |
| A suggestion puts a harmful text into an agent | The editor sees old and new text and decides; the same secret and size checks as for typing; nothing is saved by itself |
| A secret reaches the model | Every text is checked before sending; one hit stops the whole review (Q1) |
| Prompts or suggestions in logs | The log line has only a code and a duration; request and answer are hidden in error texts; tests search for the text (SC-005) |
| The model is too slow for 30 seconds | At most eight short suggestions and 4,096 tokens; the set measures the time in `int` before a release |
| Invented or weak suggestions | The fixed set with good prompts; the instructions allow an empty list |
| Reviews take capacity from conversations | The judges' places, and the runtime's check for a free slot |
| Two quick cancels keep both places of the runtime for some seconds | The page says that it is busy and to try again shortly |

## Constitution Check

Passes before and after design. Principle X needs a decision by a person, see below.

- Hosting and storage stay as they are (I). The server decides about role, setting, limits and secrets,
  and the model gets only the texts of one agent and the names and descriptions of the others (II).
  Docs and the diagram change with the code (III).
- The runtime keeps the model call, the management app the draft and its rules (IV). Conversations
  keep their capacity (VI). No text is logged (VII). Tests come first (IX).
- **X Specification**: Enhanced track, because prompts go to the model for a new purpose. Threats,
  failures, cost and recovery are in this plan. This plan asks for the *disabled increment exception*, as
  in [#659](../659-return-to-own-team/gates.md): the change is reversible, and it stays inactive
  everywhere, because the only environment, `int`, runs the image tags that it pins.
  - **Due before approval**: the security and privacy review of the design, or its explicit deferral by a
    person. The ledger then records the reason, the proof below, the deferred reviews, the owner of both
    (@marvinbuss) and the activation issue
    [#273](https://github.com/PerfectThymeTech/allegro/issues/273).
  - **Due before the merge**: T002 proves that the review is off and calls nothing without the judges' setting,
    and that an older runtime only makes it unavailable. An invalid setting stops the app at the start, as
    today. T005 proves that the pins, the infrastructure and the format of a saved configuration are
    unchanged, so an upgrade and a rollback need no step, and that no existing expectation of the tests for
    judges, **Try it** and the editor changed. The ledger gets the results. The merge sends nothing, writes
    nothing, grants nothing and costs nothing.
  - **Due before the first activation or any live use, whichever comes first**, so also before the fixed set runs in
    `int`: both deferred reviews of the finished design, recorded against the revision in #273. While
    one person uses `int` with made-up data, a review agent without a part in the design or the code may do them.
  - **Due before anybody else gets access, before real callers and before any other environment**: both
    reviews by the owner.
- A person approves before any code (XI).
- **XIV Separation of duties**: Copilot code review and the spec-conformance review are due before the
  merge. Nothing is due before approval.
- No second way to the model, secret check, size limit or draft (XVI).
- **XVII Accessible frontends**: WCAG 2.2 AA. Due before the merge: the keyboard journeys and the
  automated check in both themes and at 320 px.
- **XVIII Evaluated behavior**: no agent that talks to people changes. The reviewer has its own fixed set,
  which a maintainer runs in `int` before a release beyond `int`. Nothing is due before the merge
  except the check of the set itself.

## Project Structure

The product files are in the table under *Size*. Besides them:

- `code/management/management_app/review_examples.json` (new): the fixed set, in the image of the management app.
- Backend tests: `code/backend/tests/unit/test_prompt_review.py` (new),
  `code/backend/tests/unit/test_handover_rules.py`,
  `code/backend/tests/contract/test_judge_endpoint.py`,
  `code/backend/tests/contract/test_route_inventory.py`.
- Management tests: `code/management/tests/integration/test_prompt_review.py` (new),
  `code/management/tests/unit/test_prompt_suggestions.py` (new),
  `code/management/tests/unit/test_prompt_review_check.py` (new),
  `code/management/tests/browser/test_prompt_review.py` (new),
  `code/management/tests/integration/test_live_composition.py`, and the stand-in in
  `code/management/tests/editor_app.py`.
- Docs: `docs/architecture.md`, `docs/conversation-endpoints.md`, `docs/management-frontend.md`,
  `docs/configuration-guide.md`, `docs/security.md`, `docs/testing.md`, `docs/runbooks/evaluation.md`.

## Other changes in flight

Other open pull requests for the console can change `code/management/tests/editor_app.py` and the
shared docs too. Whichever is merged second keeps both changes.
