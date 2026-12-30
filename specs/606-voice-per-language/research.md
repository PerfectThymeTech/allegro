# Research: A fitting voice for each language

Read in the code on main at `7832551`, and in the open pull request #613.

## What exists

- The catalog has 22 voices, each with one language: 11 for English, 3 for German (Nuri, Juni,
  Flitz), 2 each for Portuguese, French and Japanese, and 1 each for Hindi and Korean. It has names
  such as "German" and no language codes.
- The runtime chooses the voice in one place, when a call starts: the voice of the permit, then
  that of the published settings, then that of the environment.
- No setting names a language. The shipped texts say "Start in English.", and the greeting request
  asks for a greeting "in English".
- Voice calls come only from Test Lab and simulated callers.

## Decisions

### R1: Store the name of the language

- **Decision**: the settings, the permit and the caller store the catalog's name, such as "German".
- **Rationale**: the catalog, the page and the instructions for the model all use this name.
- **Alternatives**: a code such as `de` needs a table for both directions in both applications.

### R2: Two optional settings, today's voice unchanged

- **Decision**: `expectedLanguage` and `languageVoices` join the conversation settings.
- **Rationale**: a version without them stays byte for byte the same (SC-001).
- **Alternatives**: one list with all voices would change every stored version and the old field.

### R3: The runtime falls back, management refuses

- **Decision**: on load, the runtime checks only the form of both fields. If a chosen voice is no
  longer in the catalog, the call uses the voice used otherwise. Management refuses a new missing
  voice and accepts one that was already published.
- **Rationale**: a voice that disappears must never make a version unloadable or block another
  change (FR-014, FR-015).
- **Alternatives**: the check that today's voice has would refuse the whole version.

### R4: Replace the start sentence when the call starts

- **Decision**: only the sentence "Start in English." changes, in texts that a release shipped, and
  only for another language.
- **Rationale**: no shipped or stored text changes, so the hashes of #594 stay valid. All four
  shipped voice instructions and all four shipped versions of the voice rules contain the sentence.
- **Alternatives**: a placeholder in the shipped texts changes their hashes and what editors see. An
  added line would contradict the sentence. A text per language needs translations and checks.

### R5: The language named at the start wins, and so does a picked voice

- **Decision**: the permit gets an optional language, for speech only.
- **Rationale**: the answer to Q1. A test that picks a voice keeps it, as today.
- **Alternatives**: management could compute the voice and send only that. Then the greeting
  wouldn't know the language, and the runtime and management could disagree.

### R6: A field of its own for simulated callers

- **Decision**: the caller gets an optional language from the same list (Q3).
- **Rationale**: "Language and accent" is free text such as "German with a Bavarian accent".
- **Alternatives**: reading the language out of that text would be a guess.

### R7: The voice in the conversation record

- **Decision**: an optional field, sent only to a client that asks for it, as with the latency.
- **Rationale**: the older console refuses unknown fields. The voice can't be computed later,
  because the catalog, the settings and the pick can change.
- **Alternatives**: computing it from the published version is wrong after a pick or a fallback.

### R8: A list with one select per language

- **Decision**: a select with the voices of the language and one play button for the chosen voice.
- **Rationale**: there are 1 to 11 voices per language. An editor can choose in the draft and
  listen before publishing, and the page stays short.
- **Alternatives**: more cards make the page twice as long. A dialog per language adds steps.

## Fit with #594 and #613

The result is in the [plan](plan.md#fit-with-other-issues). Checked in the code: #594 looks up the
hash of the whole voice text and then replaces words. #613 finds the language from the words of the
greeting itself, not from a setting.

## Open points

None.
