# Implementation Plan: Allegro says once at the start that it is an AI

**Branch**: `copilot/feature-allegro-ai-introduction` | **Date**: 2026-12-30 | **Spec**: [#604](spec.md)

## Summary

The request that writes the greeting today also asks for the half sentence, and to mark it. The
application checks the text without a model, removes the marks and adds the half sentence if it
is missing. The first answer of a conversation without a greeting works the same way. One fixed
line for every agent and one for the voice keep later answers honest and without a repetition.
Editors can choose the words in Channels.

Rationale: The model finds the right place and language, and a check in the application makes sure that it is there, so it needs no second request and no editor's text can remove it.

Checks: The table of texts in three languages, the voice and text conversations with and without a greeting, the setting in both applications, Channels in the browser, the existing greeting tests, the repository check and Project checks pass. The calls in `int` follow after the merge.

Evidence: {"track":"standard","reason":"intentChanged, interaction, interface, data","required":["spec","ledger","scope","expected outcome","visual decision","acceptance scenarios","plan","rationale","checks","research","data model","quickstart","flow","layout","reading order","accessible use","contract","compatibility","integrity","transition","diagram","diagram index","tasks","current scope"]}

## Technical Context

Python 3.15; FastAPI in `code/backend`, Reflex in `code/management`; pytest. No new dependency,
permission, service, Terraform change or model request.

## Design

```mermaid
flowchart TD
    Start["Conversation starts"] --> Who{"Greeting in time?"}
    Who -- yes --> Greeting["Greeting request, asks for the marked half sentence"]
    Who -- no --> First["First answer, asks for the marked half sentence"]
    Greeting --> Check{"Does the text say it?<br/>local check"}
    First --> Check
    Check -- yes --> Clean["Remove the marks"]
    Check -- no --> Add["Add the default or own words"]
    Add --> Clean
    Clean --> Out["Text or voice"] --> Said["Said: never asked for again"]
```

Diagram: the flow above shows how a conversation says it once, with and without a greeting.

Diagram index: plan.md, Design, "How a conversation says once that it is an AI".

**`domain/ai_introduction.py` in the backend: the one place (FR-001 to FR-004, FR-007).** It has
the default words, the texts for the model, the two fixed lines, the word check, and two
functions. One completes a whole greeting. The other takes a first answer in pieces.

- **Check**: a marked half sentence counts if the word check finds it, or if the text is
  neither English nor German. A text without marks counts if the word check finds it. So an own
  greeting that says it stays unchanged.
- **Adding to a greeting**: before the end of the first sentence, for example "Hello and
  welcome, I'm your digital assistant! How can I help you today?". If this sentence is a
  question, the words come before it. A point after a word of up to three letters, as in "St.
  Mary's", doesn't end a sentence, and a space before "!" is taken into account.
- **Own words in other languages**: the patterns use word stems, so "váš digitální asistent"
  counts, too. For the rest, the error message suggests "chatbot" or "AI" with a word for
  assistant.
- **Language**: a short list of frequent words tells English and German apart. All other texts
  count as unclear.

**Greeting (`services/conversation.py`, `services/greeting.py`).** `greeting_text` adds the
request for the half sentence to today's input and completes the result. It asks for English
"unless your instructions ask for another language". The fixed text greeting goes through the
same function. Its time limits stay.

**First answer (`services/conversation.py`).** While a conversation hasn't said it, the
instructions of a step also ask for it. The start of the answer is held until the half sentence
or the first sentence is complete, at most 200 characters. Then the text streams as today. The
first thing that a caller hears from an agent says it, also when it is a question. Only the
application's own fixed line for an unclear request, a wait remark or a goodbye doesn't count.
In text, words that an agent writes before a tool call or a handover are already visible, so
they say it and count as said. In voice, only the complete answer counts, because earlier words
never reach the voice. The history gets the text that went out, without marks.

**Said or not.** Text reads it from the stored history. A call keeps it in memory: said when
sound of a greeting was sent, when a first answer reached the voice, or when the transcript of
the voice says it. A skipped greeting isn't said. See the [data model](data-model.md).

**Honest answers (FR-005, FR-006).** `compose_instructions` adds the fixed line after the
platform rules, next to the lines that it adds today. `live_instructions` adds the line for the
voice, because the voice can answer such a question itself. Neither counts towards the limits
of an editor's texts. `VOICE_INSTRUCTIONS` and the other default texts stay unchanged.

**The setting (FR-007, FR-008, FR-010).** `aiIntroduction` in the published settings, with
schema `2.4.0` only if it is set. Management checks own words with the same word check, and a
contract test keeps the check, the words and the fixed lines the same in both applications. The
[contract](contracts/ai-introduction.md) has the values, texts and errors.

**Channels (FR-006, FR-009).** A section *Introduction*, for voice and text together:

Flow: Open Channels → *Introduction* → read or change the words → review and publish. **Restore default** returns to the default words.

Layout: One card in the style of the existing sections, with one short text field, the label *Default* or *Changed*, the default words in English and German, and two sentences: it can't be switched off, and the rule for honest answers is always added.

Reading order: heading, explanation, label and field, state, default words, **Restore default**, error message.

Accessible use: The field has a visible label, its help and error text are linked to it, the state is text and not only color, all of it works by keyboard, and nothing overflows at 320 px.

The older settings page shows the same field, because both pages share one state. The Studio
view of all instructions shows the fixed line with the platform rules.

**Documentation (FR-011).** The configuration guide gets a section with the rule, why it can't
be switched off, which words count, and that this isn't legal advice. The greeting and the first
answer change in `docs/conversation-endpoints.md`, the schema in `docs/architecture.md` and
`code/contracts/README.md`, and the way back in `docs/runbooks/configuration.md`.

**Tests.** One table for the words and the check, with English, German and Czech, which has no
prepared words. Voice and text conversations run through the real endpoints with a simulated
model that says it, leaves it out or marks it. Simulated calls and Test Lab use the same
endpoints, so they need no code of their own. The existing greeting tests get the new texts.

The [research](research.md) has the trials and the rejected alternatives.

## Work in parallel

- `main` is merged again before the first code task.
- **#594** rewrites `live_instructions` and the voice texts. Here, that function gets one line.
- **#608** will speak the first sentence earlier. The function for the first answer already takes
  pieces, so it stays usable.
- If one of them merges first, this branch takes over its version and adds its line there.

## Known limits

- **What people hear**: the voice says application text in its own words. Tests prove what it is
  given, and the calls in `int` show what people hear.
- **Caller speaks first**: the voice can answer something small itself before an agent does. It
  is told to say it then, and the transcript shows whether it did. If its words aren't
  recognized, the first answer says it again.
- **Other languages**: if the model leaves it out in a third language, the default words are
  added in English, or the own words as they are.
- **Said twice in one greeting**: the request asks for once. If the model still says it twice,
  the application doesn't remove one.
- **Word check**: a company called "Robot" counts as saying it. A rare description of a machine
  doesn't count, so the half sentence is added to it.
- **Failed first answer**: if an answer breaks off after its first words, the next one can say
  it again.
- **First answer**: the first words of a text answer wait until the first sentence is complete.

## Constitution Check

Checked before and after the design; no violations.

- **II**: no new data and no new right. The own words are a setting like the others.
- **III**: the documents change in the same commits as the behavior.
- **VI**: no request, wait or storage access is added to a call. The held text is limited.
- **IX**: each behavior gets its failing test first.
- **X**: Standard. It changes no trust, permission or sensitive data, and can be undone.
- **XI, XIII, XIV**: approval comes before any code. No shared asset of the harness changes.
- **XVI**: one module, one setting, and the request that exists today.
- **XVII**: the section reuses the checked parts of Channels and gets a browser test.
- **XVIII**: the round of 10 calls in `int` is the recorded manual check. It comes after the
  merge and before the release.
- The other principles aren't affected.

## Project Structure

```text
code/backend/src/caller_runtime/
  domain/ai_introduction.py          new: words, check, lines
  domain/configuration.py            setting, schema 2.4.0, fixed line
  domain/visibility.py               schema 2.4.0
  services/greeting.py               language of the greeting
  services/conversation.py           greeting, first answer, said or not
  composition.py                     one line for the voice
code/management/management_app/
  services/ai_introduction.py        new: same words, check and line
  services/default_prompts.py        fixed line in the Studio view
  services/configuration_*.py        check of own words, schema 2.4.0
  models/configuration.py, api/configuration.py
  state/settings.py, pages/channels.py, pages/settings.py
code/contracts/                      schema and README
docs/                                the five documents above
```

## Rollback

Deploy the runtime before or together with management. To go back, remove the own words in
Channels, publish, and roll back both apps. Without own words, no version has schema `2.4.0`, so
no order of steps is needed.
