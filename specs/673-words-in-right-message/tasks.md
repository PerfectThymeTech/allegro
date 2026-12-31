# Tasks: Every word stands in the message in which it is heard

**Input**: [spec](spec.md) and [plan](plan.md)

Run the commands from the repository root. Record observed results in the ledger, not here. Each
check comes from [quickstart.md](quickstart.md).

## Phase 1: User Story 1 - Read an answer as it was heard (P1)

**Goal**: Early words wait for their sound. This alone repairs the calls of the issue.

**Independent test**: The regression of T001.

- [X] T001 [US1] Reproduce `specs/363-voice-callers/spec.md#FR-009` with `code/management/tests/unit/test_voice_conversation_words.py::test_words_of_the_next_sentence_start_the_next_message`; expected failure: "Invoice thirty," stands in the message before, because it arrives while that message is open; fix task T002
  A new file with one call through the stand-in for the runtime. The agent says "I'll check." and, after a pause of 1.2 seconds, "Invoice thirty, forty is due.", whose words arrive 0.4 seconds early. It runs with the same agent and with a change of the agent in between (FR-007, SC-001). It sends `transcript.delta` with times itself, so it doesn't need the changed stand-in.
  Check: `uv run --directory code/management --no-sync python -m pytest -q tests/unit/test_voice_conversation_words.py` fails for both because of that text.
- [X] T002 [US1] Fix `specs/363-voice-callers/spec.md#FR-009` in `code/management/management_app/services/voice_conversation.py`; rerun `code/management/tests/unit/test_voice_conversation_words.py::test_words_of_the_next_sentence_start_the_next_message`
  First let `words` in `code/management/tests/voice_double.py` and `played` in `code/management/tests/unit/test_voice_conversation.py` give words a time; no expected result changes. Add `code/management/tests/unit/test_voice_conversation_phrases.py` with a table for `Speaker`: words 0.2, 0.4 and 0.8 seconds early, with one agent and with a change that is announced before or after them; words after their sound; three sentences far ahead; a pause of 0.4 seconds inside a sentence, in the words and only in the sound; a jump of the clock forward and back inside a sentence; a long text in pieces with the same times; words that are never heard before a later sentence (FR-004). One case is a caller who speaks twice (FR-003), and one checks `Stretch.words` (FR-005). Then build parts 1 to 3 and the first point of part 4 of the plan, in that file and in `code/management/management_app/adapters/caller_voice_client.py`, with `Message.text` and `Stretch.words` of `data-model.md`. Say in `docs/architecture.md` how words are assigned, instead of "without times" (FR-008). Don't change the test of T001.
  Check: the T001 command passes, and so does `uv run --directory code/management --no-sync python -m pytest -q tests/unit/test_voice_conversation_words.py tests/unit/test_voice_conversation_phrases.py tests/unit/test_voice_conversation.py tests/unit/test_voice_conversation_pauses.py tests/unit/test_agent_sound.py tests/integration/test_voice_calls.py tests/integration/test_speech_judge.py tests/integration/test_caller_tries.py tests/contract/test_caller_audio.py tests/unit/test_caller_background.py tests/integration/test_evaluation_runs.py tests/integration/test_quality_runs.py`. `uv run --project code/tools --locked python code/tools/scripts/ci.py check` passes before the push.

## Phase 2: User Story 2 - See the agent that said it (P1)

**Goal**: A new agent's words start a message of their own, also without a pause.

**Independent test**: The table of T003.

- [X] T003 [US2] Start a new message at the new agent's first word when there is no pause of 0.3 seconds, in `code/management/management_app/services/voice_conversation.py` (FR-002, FR-005)
  First add a table to `code/management/tests/unit/test_voice_conversation_phrases.py`: the new agent goes on after 0.1 seconds, at once, and with a gap that only the times of the words show; "Okay. Let me check that." of the first agent stays whole although the change was announced early; without a complete sentence before them the words stay with the first agent (Q5); a second sentence of the first agent after a pause stands under the new agent (Q6). Each case checks the agent, the words and the times. Then build the rest of part 4 of the plan, and add it to `docs/architecture.md` (FR-008).
  Check: the commands of T002 pass; the new cases for a change without a pause fail without the change.

## Phase 3: User Story 3 - Interruptions and unheard words (P2)

**Goal**: A phrase whose sound never started appears nowhere.

**Independent test**: An interrupted call whose next phrase has already arrived.

- [X] T004 [US3] After an interruption, forget the phrases that still wait for their sound, in `code/management/management_app/services/voice_conversation.py` (FR-004)
  First add tests to `code/management/tests/unit/test_voice_conversation_phrases.py`, with a table and one call through the stand-in: the caller interrupts an answer whose next phrase has already arrived, so that phrase appears neither in this message nor later nor under another agent, and the caller isn't told it afterwards (Q7); the phrase that broke off stays whole; phrases that arrive after the sound stopped are kept, and so is one that waits when the caller speaks only after the message. Then build part 5 of the plan, with `Message.text` of `data-model.md`. Adapt the spec, the plan, this list and both sentences about interrupted parts in `docs/architecture.md` in the same step: "the words can be a few off" stays true, and "clearly more words than were heard" becomes the rest of one phrase (FR-008).
  Check: the commands of T002 pass; the new cases in which a phrase is forgotten fail without the change.

## Dependencies and execution order

T002 follows T001, and both commits are pushed together. T003 and T004 follow T002 one after the
other, because they change the same file. Project checks must be green before merge (SC-003). No task
touches stored conversations (FR-006). SC-002 is checked by a person after the merge.
