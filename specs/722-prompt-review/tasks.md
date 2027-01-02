# Tasks: AI review of a prompt with suggestions to apply

After approval, run T001 → T002 → T003 → T004 → T005. Each is one commit that leaves every check
green. Write the tests of a task first. Run
`uv run --project code/tools --locked python code/tools/scripts/ci.py prepare` once before T001, and
`uv run --project code/tools --locked python code/tools/scripts/ci.py frontend` once before T003. After
each task, `uv run --project code/tools --locked python code/tools/scripts/ci.py check` passes too.
Compare the new lines with the table in the [plan](plan.md#size) after each task, and stop and ask if
all new lines together would pass 750. No setup or shared groundwork is needed.

## Phase 1: US1 - See what to improve in a prompt, and why (P1)

Independent test: open an agent whose prompt has a known fault, choose **Review prompt** and read the
suggestions.

- [X] T001 [US1] Let the runtime review a prompt, per the
  [contract](contracts/prompt-review-endpoint.md), with `ReviewRequest.prompt`,
  `ReviewRequest.description` and `ReviewRequest.context` of
  [data-model.md](data-model.md#reviewrequest), `Review.summary` and `Review.suggestions` of
  [data-model.md](data-model.md#review), and `Suggestion.important`, `Suggestion.title`,
  `Suggestion.reason`, `Suggestion.field`, `Suggestion.passage` and `Suggestion.newText` of
  [data-model.md](data-model.md#suggestion) (FR-005, FR-007, FR-008, FR-010, FR-011, FR-019, FR-020). The new
  `code/backend/src/caller_runtime/domain/prompt_review.py` holds the request, the fixed instructions, the answer
  format and the check of the answer. `code/backend/src/caller_runtime/services/judging.py` and
  `code/backend/src/caller_runtime/api/judge.py` get one method and one path that share sign-in, permit, limits
  and places with the written caller. `code/backend/src/caller_runtime/adapters/foundry_judge.py` takes an
  optional limit for the answer, 4,096 tokens here. Add the path to
  `code/backend/src/caller_runtime/metrics.py` and the codes of `evaluation.prompt_review` to
  `code/backend/src/caller_runtime/observability.py`. Cover in the new
  `code/backend/tests/unit/test_prompt_review.py`: an order in the prompt, which reaches the model only
  inside the document while the instructions stay the same; no suggestion; nine suggestions; optional ones
  before important ones; a passage that isn't there; a suggestion that changes nothing; an empty passage for an empty and for a
  filled description; suggestions of which none is left; a missing field, an extra field and too much
  text; a full place; exactly one request to the model; and the same limit for the answers of judges as
  before. In `code/backend/tests/contract/test_judge_endpoint.py`: a missing, used and foreign permit, no
  access to stored conversations, and no text in logs after a result and a refusal. Add the path to
  `code/backend/tests/contract/test_route_inventory.py`. Describe it in `docs/conversation-endpoints.md`.
  Check: `uv run --directory code/backend --no-sync python -m pytest -q tests/unit/test_prompt_review.py
  tests/unit/test_written_caller.py tests/contract/test_judge_endpoint.py
  tests/contract/test_route_inventory.py` passes; the new cases fail before the change.
- [X] T002 [US1] Let the management app ask for a review, with the texts of `ReviewRequest.context` as
  [data-model.md](data-model.md#reviewrequest) lists them (FR-002, FR-004 to FR-006, FR-009, FR-012, FR-013,
  FR-019). The new `code/management/management_app/services/prompt_review.py` checks role and setting, builds the
  labeled texts from the draft, checks each for secrets before anything is sent, counts the try,
  takes a place of the judges, asks once within 28 seconds including the wait, and can cancel the running request
  of a page. `code/management/management_app/adapters/judge_client.py` sends the request and
  `code/management/management_app/composition.py` connects the service. Cover in the new
  `code/management/tests/integration/test_prompt_review.py`, with a stand-in for the runtime: the exact
  texts for an agent with tools, handovers and additions, for one without, and for a pre-defined agent;
  a tool that is off; for every example in `code/contracts/handover_vectors.py`, a handover list that names exactly the
  offered agents and communities; each row of the handover table in
  [data-model.md](data-model.md#reviewrequest) with its texts, for an ordinary agent and for Routing; the longest allowed
  description of another agent, which is sent whole; unsaved changes of the draft; a secret in each kind of text, which sends nothing and names the label but
  not the secret; a tester and no evaluation setting, which call no runtime; the tries shared with the judges; a full
  place; too slow while waiting and while answering; each refusal of the contract, with the real body and through the
  real client, and an older runtime that answers 404, each with one request; cancel, which frees the place; and no text in logs or audit records
  after a result, an error and a cancel (SC-005). Use events and a test clock, not real waits. Follow
  the new wiring in `code/management/tests/integration/test_live_composition.py`. Add to
  `code/backend/tests/unit/test_handover_rules.py` a check that the three fixed texts in the new service equal the ones of the
  runtime; it reads them from the source file without loading the management app. Describe the rules in
  `docs/security.md`.
  Check: `uv run --directory code/management --no-sync python -m pytest -q
  tests/integration/test_prompt_review.py tests/integration/test_session_caller.py
  tests/integration/test_live_composition.py` and
  `uv run --directory code/backend --no-sync python -m pytest -q tests/unit/test_handover_rules.py` pass; the new
  cases fail before the change.
- [X] T003 [US1] Show the review in the Instructions tab, as the spec's visual decision says (FR-001 to
  FR-004, FR-010, FR-011, FR-013, FR-018, FR-019). The new `code/management/management_app/state/prompt_review.py`
  holds the review with its agent, its draft and the number of the click, per
  [States of a review](data-model.md#states-of-a-review). The new
  `code/management/management_app/pages/studio_inspector/prompt_review.py` shows the button with its reason
  when it is off, **Cancel**, the status, the summary and the cards, and
  `code/management/management_app/pages/studio_inspector/instructions.py` places it below the prompt field.
  `code/management/management_app/pages/studio.py` ends and forgets the review when the page is left. Cover in
  the new `code/management/tests/unit/test_prompt_suggestions.py`: a second click while a review runs; an answer
  after a cancel, after a newer click, after the draft was loaded again, for a deleted agent and for a
  lost role; another agent and back; saving, which keeps the review; leaving, which ends it; and an
  empty prompt. Extend the stand-in in `code/management/tests/editor_app.py`, and add to the new
  `code/management/tests/browser/test_prompt_review.py` a keyboard journey in both themes and at 320 px with
  the accessibility check: review, go on typing meanwhile, cancel, review again, read the cards, and an
  error; with the announcements and the focus after **Cancel**. Add the flow "Reviewing a prompt" to
  `docs/architecture.md`, and describe the tab in `docs/management-frontend.md` and
  `docs/configuration-guide.md` with a link to the flow.
  Check: `uv run --directory code/management --no-sync python -m pytest -q
  tests/unit/test_prompt_suggestions.py tests/unit/test_studio_prompt_stack.py
  tests/browser/test_prompt_review.py tests/browser/test_studio_inspector.py` passes, the new cases fail
  before the change, and `uv run --project code/tools --locked python code/tools/scripts/verify_docs.py`
  accepts the diagram.

## Phase 2: US2 - Take over a suggestion and undo it (P1)

Independent test: with a fixed review on the page, apply, change, undo and dismiss suggestions and compare the
draft after each step.

- [X] T004 [US2] Apply, undo and dismiss suggestions (FR-012, FR-014 to FR-018), per
  [Finding a passage](data-model.md#finding-a-passage) and with `Suggestion.newText`,
  `Suggestion.state` and `Suggestion.before` of
  [data-model.md](data-model.md#suggestion). `code/management/management_app/state/prompt_review.py` finds the
  passage or the applied text in the current draft, says why a suggestion can't be applied or undone, and changes the draft
  only through the existing edit event. `code/management/management_app/pages/studio_inspector/prompt_review.py` gets the field for
  the new text, **Apply**, the word **Applied** with the old and the new text, **Undo**, **Dismiss**, **Apply all** and the
  sentence that points to Test Lab and Quality. Extend
  `code/management/tests/unit/test_prompt_suggestions.py` with one table for a passage that is there once,
  twice, twice with overlapping hits, or changed, for both fields; an empty description; a new text that is
  empty, already in the text, over the limit, at the limit or holds a secret, and one that is harmless alone but
  joins two parts of the field to a secret, each on arrival, after an edit on the card and during **Apply all**; apply and undo, which give the exact text from before (SC-004), also for an empty new text; **Undo** after typing
  elsewhere, which keeps that typing; **Undo** off, with its sentence and nothing changed, when the applied text
  was changed, when it is there twice, and after a removal when the field changed; **Undo** on again when the
  text is back; **Restore default**; no change of the new text once it is applied; **Apply all** with overlapping
  passages and one that no longer fits;
  **Dismiss**; and a draft that is unsaved afterwards, with nothing saved or published. Extend
  `code/management/tests/browser/test_prompt_review.py` with a keyboard journey in both themes and at 320 px
  with the accessibility check: change a new text, apply, undo, dismiss, apply all; and the focus
  and the announcement after each. Describe it in `docs/management-frontend.md` and `docs/configuration-guide.md`.
  Check: `uv run --directory code/management --no-sync python -m pytest -q
  tests/unit/test_prompt_suggestions.py tests/unit/test_studio_prompt_stack.py
  tests/browser/test_prompt_review.py tests/browser/test_studio_inspector.py` passes; the new cases fail
  before the change.

## Phase 3: US3 - See at once when a prompt is fine (P1)

Independent test: review the five good prompts of the fixed set.

- [X] T005 [US3] Add the fixed set (FR-007, FR-010, FR-021, FR-022), with `Example.name`, `Example.group`,
  `Example.prompt`, `Example.description`, `Example.setup` and `Example.expected` of [data-model.md](data-model.md#example).
  The new `code/management/tests/prompt_review_examples.json` has ten prompts with one fault each, which cover the
  seven groups of FR-007, one of them with the order to call everything fine, and five good ones. The new
  `code/management/tests/unit/test_prompt_review_examples.py` checks the rules for the set itself: the numbers, the
  groups, unique names, no empty expectation, the limits of the fields, and no secret that the console recognizes.
  Extend `code/management/tests/browser/test_prompt_review.py` with a review without suggestions: only the summary, no
  **Apply all** and no empty list. Describe the set in `docs/testing.md`, and in `docs/runbooks/evaluation.md` how a
  maintainer checks it by hand on the **Instructions** tab in `int`, counts both goals, notes the longest time
  (SC-003) and writes them into the release record. A review that fails counts as missed, also for a good prompt.
  Check: `uv run --directory code/management --no-sync python -m pytest -q tests/unit/test_prompt_review_examples.py
  tests/browser/test_prompt_review.py` passes, and the new cases fail before the change. For the proof that the merge
  activates nothing, `git diff --exit-code origin/main...HEAD -- code/infra code/contracts/configuration.schema.json`
  shows nothing, and the diff of the existing tests for judges, **Try it** and the editor only adds cases. Record both
  results with `gates.py log`.

## Order and delivery

- T001 → T002 → T003 → T004. T005 needs T002 and, for its page test, T003. They share files, so
  none runs in parallel.
- US1 alone already helps: the editor reads the suggestions and changes the text by hand. US2 adds
  the clicks, US3 the proof of quality.
- SC-001 to SC-003 are measured by a maintainer in `int` before a release beyond `int`, not in a task.

## Phase 4: Convergence

- [X] T006 Add one case to `code/e2e/tests/test_live_journey.py` that runs a review through both real apps, from the
  service of the management app to the one request to the model and back, and name it in `docs/testing.md`, per
  US1/AC1 (partial). Check: `uv run --directory code/e2e --locked python -m pytest -q -k prompt_is_reviewed` passes,
  and the other cases of the file still pass. Record both results with `gates.py log`.

## Phase 5: Convergence

- [X] T007 Announce an error of a review in the one polite live region that announces everything else, in
  `code/management/management_app/pages/studio_inspector/prompt_review.py`, without a new product line in total, per
  plan: accessible use (partial). Check: `uv run --directory code/management --no-sync python -m pytest -q
  tests/browser/test_prompt_review.py` passes, and its error case fails before the change. Record both results with
  `gates.py log`.
