# Implementation Plan: Console v2 Channels voice samples

**Branch**: `copilot/add-play-button-to-voice-cards` | **Date**: 2026-12-26 | **Spec**: [#152](spec.md)

## Summary

Add one small audio button to the voice cards, one route that serves the clips
to editors, and one script that creates them. The clips are files inside the
management app, so nothing else has to know about them. This pull request adds
no clip. See [decisions](research.md), [state and files](data-model.md),
[route](contracts/voice-samples.md) and [checks](quickstart.md).

Rationale: Standard track. Editors get a new control and the browser gets a new read-only route, but no stored data, role, provider or setting changes. Files in the app are the smallest way to serve 22 fixed clips.

Evidence: {"track": "standard", "reason": "intentChanged, interaction, interface", "required": ["spec", "ledger", "scope", "expected outcome", "visual decision", "acceptance scenarios", "plan", "rationale", "checks", "research", "data model", "quickstart", "flow", "layout", "reading order", "accessible use", "contract", "compatibility", "tasks", "current scope"]}

## Technical Context

Python 3.15, FastAPI and Reflex as today. No new dependency, storage, job,
setting, Terraform or runtime endpoint. The browser plays the clips with its own
audio support. The script runs in the runtime's Python environment and uses the
runtime's voice catalog and voice connection. Tests use pytest and the
Playwright browser host; lint and types use Ruff and mypy through `ci.py check`.
No test calls a model.

`main` is merged before the first code change and again before the last push,
because #360 and #361 also edit the Channels page.

## Constitution Check

Before and after design: pass, no exception.

- **I, II**: the script signs in to the existing Azure voice deployment with an
  Azure identity, not a key. The server checks the editor role on every sample
  request and refuses an unknown name before it can become a file path.
- **III**: the user guide, the script steps and the test overview change with
  the code.
- **V**: the button follows the existing pattern for small browser components
  in Reflex. File reads don't block the event loop.
- **IX**: every task starts with its tests. The model is replaced by a stand-in.
- **XVI**: one route, one component, one script and one folder, each needed by a
  requirement.
- **XVII**: keyboard, names, states and contrast are checked in both themes.
- **XVIII**: no prompt, tool or routing of Allegro changes. The script's own
  instruction never reaches a conversation.

## Interaction design

Flow: Press play on a card; the button becomes Stop and the sample plays once. Press Stop, or let it end, and the button is Play again. Starting another sample stops the first one. Filtering the card away, opening another section or leaving the page stops it too. If a sample can't be played, the card says "Sample unavailable" and its button can be pressed again.

Layout: As in the image of #152. A 34 px round button at the left, then the name with any "Default" chip, the description below it and "Sample unavailable" under that, then the check mark of the chosen voice at the right.

Reading order: Play button, voice choice with name and description, "Sample unavailable", then the next card. The order is the same at every width.

Accessible use: The button sits beside the voice choice, never inside it. The clickable area of the choice covers the rest of the card. The button's name says its action and voice, for example "Play sample of Quartz" and "Stop sample of Quartz". Tab reaches the button and the voice choice separately; arrow keys still move between voices. The focus ring shows which of the two has focus. A failed sample is announced politely and focus stays on the button. A missing sample is plain text, and its disabled button isn't a Tab stop.

Checks: Contract tests for the route, unit tests for the clip list, script tests with a stand-in for the voice connection, and one keyboard browser journey in both themes. The existing Channels, Settings and release tests stay green. `ci.py check` and `ci.py test` run in CI.

## Sample sentences

One per language in the catalog. The wording avoids forms that depend on the
speaker's gender, because every voice of a language says the same sentence.

| Language | Sentence |
|---|---|
| English | Hello, and thank you for calling; how can I help you today? |
| German | Hallo und vielen Dank für Ihren Anruf; wie kann ich Ihnen heute helfen? |
| French | Bonjour et merci de votre appel ; comment puis-je vous aider aujourd'hui ? |
| Portuguese (Brazil) | Olá, agradecemos a sua ligação; como posso ajudar você hoje? |
| Hindi | नमस्ते, कॉल करने के लिए धन्यवाद; आज आपकी क्या मदद की जा सकती है? |
| Japanese | こんにちは、お電話ありがとうございます。本日はどのようなご用件でしょうか？ |
| Korean | 안녕하세요, 전화해 주셔서 감사합니다. 오늘 무엇을 도와드릴까요? |

Nobody who speaks these languages has checked the translations yet. The person
who listens to the clips in the follow-up issue should.

## Risks

- **The voice model may not read the sentence exactly.** It holds a conversation
  rather than reading text. No real clip has been created yet, so this shows only
  when the script first runs. A person listens to every clip and can create a
  single voice again.
- **The `int` deployment is reachable only from its own network.** The script
  then has to run inside the runtime container, with the owner's approval, and
  the clips have to be copied out. The follow-up issue covers this.

## Project Structure

- `code/management/management_app/api/voice_samples.py` (new): the clip list and the route.
- `code/management/management_app/voice_samples/`: the folder for the clips, added by the follow-up issue.
- `code/management/management_app/composition.py`: mounts the route for v2 only.
- `code/management/management_app/components/voice_sample.py` (new): the play and stop button.
- `code/management/management_app/state/settings.py`, `code/management/management_app/pages/channels.py`: which voices have a clip, and the card.
- `code/tools/scripts/create_voice_samples.py` (new): the script.
- `code/management/tests/contract/test_voice_samples_api.py` (new),
  `code/management/tests/integration/test_management_composition.py`,
  `code/management/tests/unit/test_settings_state.py`,
  `code/management/tests/browser/test_channels_page.py`,
  `code/management/tests/editor_app.py`,
  `code/backend/tests/unit/test_create_voice_samples.py` (new).
- `docs/management-frontend.md`, `docs/configuration-guide.md`, `docs/testing.md`.
