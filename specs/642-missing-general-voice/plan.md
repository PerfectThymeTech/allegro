# Implementation Plan: Settings stay usable when the chosen voice is no longer offered

**Branch**: `copilot/fix-settings-voice-bug` | **Date**: 2026-12-30 | **Spec**: [#642](spec.md)

## Summary

The runtime stops refusing a published version because of its general voice, and chooses the default
voice at the start of a call instead. The console accepts a voice that is already published or
already in the saved draft, so the settings and the draft open. Channels names the missing voice.
Publishing any other voice that isn't offered stays refused.

Rationale: Feature 606 already treats the voices of single languages this way. The general voice joins the same two rules, in the same two places, so there is one behavior and no new mechanism.

Checks: The runtime test comes first and was seen to fail in a copy of the code. Then the tests named in the tasks, each first seen to fail; the repository check after each task; Channels in the browser with the accessibility check; Project checks for everything.

Evidence: {"track":"standard","reason":"intentChanged, interaction, interface","required":["spec","ledger","scope","expected outcome","requirement link","visual decision","acceptance scenarios","plan","rationale","checks","research","data model","quickstart","flow","layout","reading order","accessible use","contract","compatibility","tasks","reproducer and linked fix","failed reproduction","passing regression","current scope"]}

## Technical Context

Python 3.15; FastAPI in `code/backend`, Reflex in `code/management`; pytest and Ruff. No new
dependency, field, schema version, permission, Terraform change, model request or log event.

## Design

The rules are in the [data model](data-model.md), what the applications accept in the
[contract](contracts/missing-voice.md), and the reasons in the [research](research.md).

### Runtime (FR-007 to FR-009), first

- `domain/configuration.py`: remove the check of `voice` against the voice list. The check of its
  form stays, so `Not A Voice` is still refused.
- `domain/voices.py`, `call_voice`: the voice picked for the call, then the voice of the language if
  it is offered, then the general voice if it is offered, then the default voice.

A missing voice is never sent to the voice model. For text, removing the check is all it takes.

### Console: what is accepted (FR-001, FR-003, FR-004, FR-010)

`ConfigurationValidator.validate` accepts a general voice that is offered or is the one in the
published version, as it already does for the voices of single languages. A new optional
argument `saved` names a second document whose voices and expected language are accepted: the draft
as it is stored.

| Who checks | Passes `saved` | Result for a missing voice that only the draft has |
| --- | --- | --- |
| Opening a draft, saving it, testing it | yes | works; a voice that is new in the change is refused |
| Request for review, publishing | no | refused |

A test on an earlier version accepts that version's general voice, as it does its languages.

### Console: where the voice is named (FR-002, FR-005, FR-012)

- **Channels**: the notice below, for the published settings and for a draft. The notices of the
  languages name the default voice when the general one is missing too. While the list can't be read,
  no voice is called missing.
- **Studio**: the bar with the service status names the default voice.
- **Test Lab**: "Published voice" and the facts of a version name the default voice. The rule stays
  in `services/voice_choice.py`, the counterpart of `call_voice`.

### Console: the voice list after a restart

Each successful read of the runtime status gives the list to the check, not only `/v1/status`. This
is one wrapper around the read in `composition.py`. The draft no longer waits for it, because of
`saved`; see the [research](research.md) for why Channels doesn't read the status first.

### Page

Flow: Open Channels, read which voice is missing and what calls use instead, choose another card, publish. The notice disappears with the choice.

Layout: One notice directly above the voice cards, across their full width, in the look of the notice for a language. No card is chosen. The rest of the page doesn't change. In the read-only view the notice stands in the same place, below the name of the voice.

Reading order: Heading of the card and the name of the voice, the notice, then the voice cards. That is also the order for a screen reader.

Accessible use: The notice is the existing component with an icon and text, so it doesn't depend on color. The cards stay one radio group that is reachable by keyboard without a chosen card. Checked with the keyboard, at 320 px and with the existing WCAG test in light and dark.

The text: "The voice quartz is no longer offered. Calls that would use it start with Marin instead.
Choose another voice."

## Release and rollback

Nothing stored changes, so there is no migration. The voice list comes from the runtime. This fix
must therefore be in both applications before, or in the same release as, the first removal of a
voice. In that release the runtime is updated first, as always: calls go on, and the settings open
as soon as the console is updated too. Going back to a release that still has the voice restores it.

## Constitution Check

Checked before and after the design; no violations.

- **II**: the form of a voice is still checked, a new one is still compared with the list, and
  nothing is newly logged.
- **III**: each task changes its documents in the same commit.
- **IX**: every behavior has a test that is first seen to fail; the runtime comes first.
- **X, XI, XIII, XIV**: a person approves before any code, other agents review, and a person merges.
  No shared asset changes.
- **XVI**: one check removed, one argument and one notice added.
- **XVII**: existing components, and checks with the keyboard, at 320 px and with the WCAG test.
- **XVIII**: no instruction, prompt or model changes, so no evaluation is needed.
- The other principles aren't affected.

## Project Structure

```text
code/backend/src/caller_runtime/domain/
  configuration.py, voices.py
code/management/management_app/
  services/configuration_validation.py, drafts.py, test_revisions.py, voice_choice.py
  adapters/draft_repository.py
  state/settings.py, test_revision.py, test_session.py
  pages/channels.py, components/studio_standard.py
  composition.py
code/contracts/README.md
docs/configuration-guide.md, conversation-endpoints.md, management-frontend.md
```

Tests change next to these files; the tasks name them.
