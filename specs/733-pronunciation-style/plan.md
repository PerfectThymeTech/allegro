# Implementation Plan: Pronunciation list and speaking style of the brand

**Branch**: `copilot/feature-console-v2-pronunciation-list` | **Date**: 2027-01-02 | **Spec**: [#733](spec.md)

## Summary

Two optional settings join the others of Channels in a version: a list of names and a short text about the
style. When a call starts, the runtime adds them to the instructions of the voice, for the language of the
call. The console checks both when a draft is saved, and shows how many names still fit.

The plan needs **410 new lines** of product code. This is a count, not an estimate (see *Size*).

Rationale: The instructions of the voice are built in one place, once for each call. Adding both there covers the greeting, the answers and handovers, and leaves prompts, transcripts and text conversations alone. Settings of a version already have a draft, a list of changes, publishing, going back and a check for secrets. A store of its own or a second way to send instructions would need more code and bring no benefit.

Checks: Each part starts with a failing test. Tests of the runtime compare the instructions byte by byte, with and without the settings, and prove that a full list fits. Tests of the console cover every refusal, the list of changes and the version of the contract. Browser tests cover both cards by keyboard, at 320 px, in both themes and with axe. The quick check `ci.py check` runs after each task, and `Project checks` runs everything in CI.

Evidence: {"track":"standard","reason":"intentChanged, interaction, interface, data","required":["spec","ledger","scope","expected outcome","visual decision","acceptance scenarios","plan","rationale","checks","research","data model","quickstart","flow","layout","reading order","accessible use","contract","compatibility","integrity","transition","tasks","current scope"]}

## Technical Context

Python 3.15 in `code/management` (Reflex) and `code/backend` (FastAPI), on Azure Container Apps, with versions
in Cosmos DB as today. pytest, Playwright and the linters of `ci.py check`. No new dependency, service, store,
setting of an environment or permission.

## Design

**In a call** ([contract](contracts/configuration.md)). `live_instructions()` adds the text of the new function
`brand_block()` after the fixed rules and before the list of what the agents can do. An entry for the language
of the call wins over one without a language. Without both settings, the function returns an empty text, so the
instructions stay the same.

**The rules stay in force.** The style stands after the rules of the voice, and a fixed sentence next to it says
that it decides only the tone. Permissions don't depend on this text: the program checks each tool call, as
today. Whether the voice still waits when it is interrupted is part of the recordings in `int`.

**What is stored** ([data model](data-model.md)). Two optional fields, in version 2.8.0 of the contract. #723
takes 2.7.0, so its pull request #725 must be in `main` before the first task. Then we merge `main`.

**Room** (Q3, [research](research.md)). The console knows the limit of 16 KiB, keeps the full room for the other
parts and calculates what is left. A test in the runtime compares these reserved numbers with the real texts,
so a longer text can't break calls unnoticed.

**Checks in one place.** The server checks all rules, and the page shows its sentence under the setting. The
sentence names the entry, for example "Entry 4 of the pronunciation list".

**List of changes.** One line for each entry, for example `"Allegro": "a-LEG-roh" (German)`.

## The page

Flow: The editor opens **Channels**, section **Voice**, and chooses **Add a word**. The new row opens with the cursor in **Word**. The editor writes the word and how it is said, and chooses a language if needed. Under **Speaking style** they write a sentence or choose an example and change it. They publish as today. If something is refused, nothing is saved, and one sentence stands under the setting. At the limit, **Add a word** is disabled and the page says "50 of 50 words".

Layout: Two cards below the choice of the voice and above **Languages**. The first has the table, then **Add a word** with the number of words and the mark **Changed**, then the explanation. In a card narrower than 560 px, language and **Remove** stand below the two texts. This also happens in a window 1280 px wide, where the table has 346 px. The second card has one text field, the number of characters and the three examples as buttons. The explanation on the right, *How a voice turn is built*, gets the line **Speaking style and pronunciation**.

Reading order: Pronunciation: heading, table row by row (word, how it is said, language, Remove), **Add a word**, number of words, explanation, sentence for a refusal. Speaking style: heading, label with its mark, field, explanation, number of characters, examples. Then **Languages** as today.

Accessible use: Each field of a row has its own name, such as "How to say Allegro", and so has each button, such as "Remove Allegro". **Add a word** moves the focus into the new row, and **Remove** moves it back to **Add a word**. A screen reader hears the new number of words. The fields are linked to the sentence for a refusal. People who can only read see both cards without being able to change them.

## Size: new lines of product code

I wrote the whole feature as a draft outside this pull request and let Git count its new lines. The count
includes blank lines and comments. The linters and the type check pass, and both cards ran in a browser. Tests,
documents and the generated schema file aren't counted. 12 existing lines go.

| File | New lines | For |
| --- | ---: | --- |
| **Voice runtime**, `code/backend/src/caller_runtime/` | **49** | |
| `services/brand_voice.py` (new) | 35 | the text for one call |
| `domain/configuration.py` | 10 | accept 2.8.0 |
| `composition.py` | 3 | add the text to the instructions |
| `domain/visibility.py` | 1 | accept 2.8.0 when someone tests in the browser |
| **Console: data and rules**, `code/management/management_app/` | **129** | |
| `services/brand_voice.py` (new) | 55 | limits, examples, room, repeated words |
| `models/configuration.py` | 34 | both fields, version 2.8.0 |
| `services/configuration_validation.py` | 13 | refusals |
| `services/issue_wording.py` | 10 | their sentences |
| `services/revision_changes.py` | 6 | one line for each entry in the list of changes |
| `api/configuration.py` | 6 | hide both from people who only test |
| `services/configuration_publication.py` | 5 | write 2.8.0 only if one is used |
| **Console: page**, `code/management/management_app/` | **232** | |
| `pages/channels.py` | 138 | both cards |
| `state/settings.py` | 94 | rows, number of words, saving, refusals, focus |
| **Together** | **410** | |

**How sure is this?** Other plans of today counted too few lines for the states of the page. Here these states
are in the count: empty, read-only, full, refused, changed, narrow, focus after adding and removing, and a
language that left the catalog. In the browser I tried adding, removing, refused texts, an example, 320 px and
axe, but not the full or the read-only list. That showed two mistakes that reading didn't: the focus missed the
new row, and language and **Remove** were out of sight at 1280 px. Both are fixed in the count. Merging #723 and
the reviews can still add lines. I expect **410 to 430**. If it grows beyond 430, I stop and ask.

**What could be left out**, with about the lines it saves:

| Part | Saves | Then |
| --- | ---: | --- |
| Refusing the same word twice | 16 | one of the two would count, without a hint |
| A language that left the catalog stays visible in its row | 6 | the row would show "All" although the entry still has its old language |
| One line for each entry in the list of changes | 5 | the whole list would show as technical text |
| "34 of 300 characters" under the style | 5 | the limit would show only after saving |

All four together would bring it to about 378. I recommend keeping them: each one prevents a question or a
mistake. The first and the third are also rules of the spec (FR-002 and FR-014).

## Constitution Check

Checked before and after the design, without a violation.

- **I, IV, VIII**: no new service or resource.
- **II, threats**: an editor's text that tries to change the rules of the voice (only editors can write it, a fixed
  sentence limits it to the tone, permissions don't depend on it, and no line breaks are allowed). A secret in a
  text (the check that exists, for both settings; the sentence never repeats it). Callers' data: none is read or
  stored. No review beyond the normal ones is due.
- **III**: guide, runbook, endpoints, page document and contract change in the same pull request.
- **V, XVI**: cards, fields, draft and checks that exist. One small new module in each application.
- **VI, capacity and cost**: at most about 6 KB more instructions, once for each call, without a new request. The
  limits and targets for calls stay, and no start can fail because of the length (FR-012).
- **VII**: no new log. The texts appear in none.
- **IX**: every part starts with a failing test, with the limits and the refusals.
- **X, XI, XIII, XIV**: a person approves before any code, separate agents review, and a person merges.
- **XV**: no new dependency or credential.
- **XVII**: axe, keyboard, focus and 320 px are tested in the browser, for WCAG 2.2 AA.
- **XVIII**: the voice gets new instructions, but only after an editor fills a setting. The recordings in `int`
  (FR-018, [quickstart](quickstart.md)) are due before a release beyond `int`. They follow the merge.

**After the merge**: the runtime is deployed before the console. To go back to an older runtime, an editor first
publishes a version without both settings. Emptying both settings turns the feature off.

## Project Structure

```text
specs/733-pronunciation-style/  # spec, plan, research, data-model, quickstart, contracts, tasks, gates
code/contracts/                 # configuration.schema.json (generated), README.md
code/backend/                   # the files of the table, tests/unit, tests/integration
code/management/                # the files of the table, tests/unit, tests/integration, tests/browser
docs/                           # architecture.md, configuration-guide.md, conversation-endpoints.md,
                                # management-frontend.md, runbooks/configuration.md
```

**Structure Decision**: the layout that exists, with one new module in each application.
