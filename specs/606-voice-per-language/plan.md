# Implementation Plan: A fitting voice for each language

**Branch**: `copilot/feature-fitting-voice-for-each-language` | **Date**: 2026-12-30 | **Spec**: [#606](spec.md)

## Summary

The published settings get two optional fields: the expected language and one voice per language.
When a call starts, the runtime takes the language that the start names, otherwise the setting,
otherwise English, and then the voice chosen for that language, otherwise today's voice. The
shipped texts and the greeting request name that language. Channels, Test Lab and simulated
callers offer the choice, and a voice conversation stores the voice that spoke.

Rationale: The choice is one lookup at the start of a call, in the only place that already chooses the voice, so every kind of call follows the same rule and nothing changes without a choice.

Checks: The tests named in the tasks, first seen to fail; the repository check after each task; Channels, Test Lab and the caller form in the browser with the accessibility check; Project checks for everything. The calls in int follow after the merge, as the quickstart describes.

Evidence: {"track":"standard","reason":"intentChanged, interaction, interface, data","required":["spec","ledger","scope","expected outcome","visual decision","acceptance scenarios","plan","rationale","checks","research","data model","quickstart","flow","layout","reading order","accessible use","contract","compatibility","integrity","transition","tasks","current scope"]}

## Technical Context

Python 3.15; FastAPI in `code/backend`, Reflex in `code/management`; pytest and Ruff. No new
dependency, permission, service, Terraform change, model request or log event. The settings stay
in the published version and the conversation record in the record store, as today.

## Design

The fields are in the [data model](data-model.md), what the applications exchange in the
[contract](contracts/voice-per-language.md), and the reasons in the [research](research.md).

### Runtime

**The rule (FR-006 to FR-008, FR-010, FR-014).** `composition.py` finds the language before
`controller.prepare()`, because the first instructions are written there, and the voice where it
is chosen today:

1. Language: the one in the permit, otherwise `expectedLanguage`, otherwise English.
2. Voice: the one in the permit, otherwise the one for the language if the catalog still has it,
   otherwise today's voice.

The rule is one small function in `domain/voices.py`. The voice is requested once, so it can't
change during a call. If the catalog no longer has the language, the call still greets in it.

**The start language (FR-009).** For a language other than English, "Start in English." becomes
"Start in German." when the call starts. The stored and shipped texts don't change.

- *Voice instructions*: `live_instructions` does this only for a text whose hash is in
  `SHIPPED_VOICE_HASHES`, next to the words for the model from #594. That code stays as it is.
- *Voice rules of the agents*: `compose_instructions` does the same, only for voice, if the rules
  are one of the four versions that a release shipped. Their hashes are a new list next to the
  first one.
- *Greeting request*: its "in English" becomes the language of the call, for every workflow. It is
  the runtime's own request and not a text of the workflow.
- The size check counts the sentence as if it said English, so a version at the limit still loads
  and answers.

Texts of an author and text conversations stay byte for byte the same.

**The record (FR-013).** The policy of the conversation keeps the chosen voice and gives it to the
record when it is created. Only the side that answers has it, never the voice of a simulated
caller itself. The published contract of the record gets version 1.3.0 with this field.

### Management

**Settings (FR-001, FR-002, FR-004, FR-014 to FR-016).** Both fields join the conversation
settings and get the next free schema version, written only if one of them is present. Validation
refuses a new voice that the catalog doesn't list for that language, and a new expected language
without a voice in the catalog. An entry that was already published stays valid. People who only
test don't receive the new fields, as with other voice settings. The comparison of versions names
both.

**Channels (FR-001 to FR-006, FR-015).** See the page below. All draft, publish and restore steps
are the ones that the page has.

**Test Lab (FR-011).** A language choice for voice tests stands next to the voice, with "Published
language" first. It only applies to the next test. The chip "Published voice" names the voice that
the rule gives, but not for people who only test: they don't receive the settings. An own pick wins. The rule is one shared function for Channels and Test Lab.

**Simulated callers (FR-012).** The caller gets an optional language, with "As in the workflow"
first. Its spoken calls name it in both permits, so that the caller's own voice still differs from
the one that answers. Its text conversations never do. The free text "Language and accent" still
says how the caller speaks.

**Conversation (FR-013).** The entry "Started" also names the voice, such as "voice · R12 · Nuri".
The name comes from the catalog in the runtime status, read when a conversation with a voice is
opened. A voice that the catalog no longer has shows its id, also if the catalog can't be read. Without a stored voice nothing is added.

### Page

Flow: Open Channels, find "Voices for single languages" below the voice cards, play and choose a voice for German, set "Expected language" to German, and publish. In Test Lab, choose a language for one voice test and start it. In a conversation, read the voice in the first entry.

Layout: The cards for the voice used otherwise stay first and unchanged. Then the select "Expected language". Then the list with one row per language: its name, a select with "Same as otherwise" and the voices of that language, and the play button for the chosen voice. A missing voice has a notice in its row. The parts of a row wrap below each other on a narrow screen.

Reading order: Voice used otherwise, expected language, then the languages in the order of the catalog. In a row: language, choice, play button, notice. That is also the order of the keyboard.

Accessible use: The existing select, button and notice components are used. Each control is named with its language, such as "Voice for German", and the play button with its voice. "Sample unavailable" and the notice are text that a screen reader reads, never only a color. Checked with the keyboard, at 320 px and with the existing WCAG test in light and dark.

The help text of "Expected language" says: the shipped texts greet in this language; if the
workflow has own voice texts, change the start language there too.

## Fit with other issues

**#594 (merged).** It recognizes shipped texts by their hash and replaces words for the model.
Because no shipped text changes, every hash stays valid, and both replacements run one after the
other on the same recognized text. A test covers the three older texts and the current one.

**#613 (open, for #604).** It fits. It chooses its words by the language of the greeting that was
written, so a German greeting gets the German words. Its greeting request says "in English unless
your instructions ask for another language"; together that becomes "in German unless …". For
languages without fixed words the model writes them, and only if it forgets them the application
adds the English words. That is the decision of #604 and doesn't change here.

Both change the same lines of the greeting, the composed instructions, the settings and the schema
version. Whoever merges second keeps both and takes the next free version. If #613 merges first, a
test checks a German greeting with its words (T010).

## Release and rollback

The runtime is deployed before management. An older runtime refuses the new schema version and
keeps its last one, and refuses a permit with a language.

To go back: remove the voices for single languages and the expected language, remove the language
of simulated callers, publish, then roll management back, then the runtime. An older runtime can't
show conversations that have a voice until they expire, like those with latency; the
[steps for records](../../docs/runbooks/conversation-records.md#roll-back-or-restore) apply.

## Constitution Check

Checked before and after the design; no violations.

- **II**: a language matches a strict pattern before it reaches a text for a model. Nothing that a
  caller said is newly stored or logged.
- **III**: each task changes the documents of its part in the same commit.
- **IX**: every task writes its tests first and sees them fail.
- **X, XI, XIII, XIV**: a person approves before any code, other agents review, and a person
  merges. No shared asset changes.
- **XVI**: one lookup and one replaced sentence. No table of texts, codes or translations.
- **XVII**: existing components, and checks with the keyboard, at 320 px and with the WCAG test.
- **XVIII**: the described calls in Test Lab in German and English, before the release.
- The other principles aren't affected.

## Project Structure

```text
code/backend/src/caller_runtime/
  domain/voices.py, conversation.py, configuration.py, visibility.py, records.py
  composition.py, api/records.py
  services/modality_defaults.py, greeting.py, conversation.py, conversation_agents.py
  services/conversation_policy.py, record_writer.py, record_queries.py
code/contracts/permit_vector.py                    # one permit for both applications
code/contracts/configuration.schema.json, conversation-records.openapi.json, README.md
code/management/management_app/
  models/configuration.py, test_session.py, evaluation.py
  services/configuration_validation.py, configuration_publication.py, revision_changes.py
  services/issue_wording.py, voice_choice.py (new: the shared rule)
  services/evaluation_talk.py, caller_calls.py, caller_tries.py, evaluation_runs.py
  services/caller_conversation.py, adapters/record_client.py
  api/configuration.py, api/test_sessions.py
  state/settings.py, test_session.py, callers.py, conversation_timeline.py, conversations.py
  composition.py, components/live_audio_js.py
  pages/channels.py, components/lab_voice.py, components/caller_editor.py
docs/configuration-guide.md, conversation-endpoints.md, management-frontend.md, architecture.md
docs/runbooks/configuration.md, conversation-records.md
```

Tests change next to these files; the tasks name them.
