# Research: Pronunciation list and speaking style of the brand

## 1. Does Azure offer a voice of its own for a brand? (FR-019)

**Answer: not for GPT-Live, as far as its documentation shows on 2 January 2027.**

- The [Azure guide for GPT-Live](https://learn.microsoft.com/en-us/azure/foundry/openai/how-to/gpt-live)
  (updated 18 December 2026) knows only named voices in `audio.output.voice`. It mentions no custom voice.
  The voice can't change after the start of a call.
- Azure has custom voices in another product, the Voice Live API (type `azure-custom`). Using it
  would replace the voice part of Allegro, not add a setting.
- OpenAI offers [custom voices](https://developers.openai.com/api/docs/guides/custom-voices) on its own
  platform, for GPT-Live 1.1 only with English accents, as the issue says.

We read the documentation and didn't ask Microsoft or try an undocumented option.

## 2. How does the voice learn the names?

**Decision**: One line for each name in the instructions of the voice: `- "Allegro": "a-LEG-roh"`.

**Rationale**: OpenAI's [guide for prompts](https://developers.openai.com/api/docs/guides/live-prompting)
recommends such lines in simple letters. The model has no separate field for a pronunciation.

**Alternatives considered**:

- Phonetic signs (IPA): editors would have to learn them, and the guide uses simple letters.
- Replacing names in the answers of the agents: changes transcripts, and misses what the voice says itself.
- Adding the list to the prompt of each agent: the speaking voice never gets those prompts.

Whether the voice follows each line can only be heard. The recordings in `int` show it (SC-001).

## 3. Where in the instructions?

**Decision**: After the fixed rules of Allegro and before the list of what the agents can do. The style
comes first, then the names. A sentence says that the style decides only the tone.

**Rationale**: `live_instructions()` in `code/backend/src/caller_runtime/composition.py` already builds this
text once for each call. It covers the greeting, the answers and a handover, because the voice stays the
same for the whole call. Text conversations and simulated callers don't use it.

**Alternatives considered**: A later message to the model (`session.instructions.append`) would come after
the greeting. A part of the text field of the editor would change what the editor wrote (FR-008).

## 4. How much room is there? (FR-011, FR-012)

Allegro sends at most 16 KiB (16,384 bytes) of instructions. The model itself would take 16,384 tokens.

| Part | Bytes |
| --- | ---: |
| Today's voice text | 2,393 |
| Fixed rules of Allegro, with today's introduction as an AI | 795 |
| List of what the agents can do, at most | 4,098 |
| 50 full entries in Latin letters with a full style, and the sentences around them | 6,100 |
| **Together** | **13,386** |

**Decision** (Q3): The page reserves the full list of the agents, 1,400 bytes for the fixed rules (an
editor's own introduction can be longer) and 700 for the sentences. What is left after the voice text and
the style is the room for entries. An entry counts with 112 bytes, which is a full one in Latin letters, or
with its real size if that is larger.

**Rationale**: The number doesn't jump while someone types, and "one more" is always refused exactly. In the
draft: a full Latin list with a full style fits, 33 full Japanese entries fit, and with a voice text of
9,000 bytes and a full style 7 entries fit.

**Alternatives considered**: Counting real bytes only lets the number change with every letter. Shortening
the list of the agents breaks FR-012.

If neither is set, nothing is checked, so no version that can be saved today is refused. A voice text near
its own limit of 12 KiB already shortens the list of the agents today. It leaves room for no entry.

## 5. Where are they stored?

**Decision**: Two optional fields in `conversationSettings` of a version, with version 2.8.0 of the contract.

**Rationale**: Draft, changes, publishing, going back and the check for secrets already work on these fields.
#723 takes 2.7.0. The export of #720 writes `conversationSettings` as a whole, and a test will prove it.

**Alternatives considered**: A document of its own would need its own rights, history and rollback.

## 6. Who checks an entry?

**Decision**: Only the server, when a draft is saved or published. The page shows the server's sentence under
the setting and stops **Add a word** at the limit.

**Rationale**: One place for the rules. The same rules in the page would need more code and could differ.

**Alternatives considered**: Marking the one refused row. The sentence names it instead ("Entry 4 of the
pronunciation list"), which a screen reader reads as well.
