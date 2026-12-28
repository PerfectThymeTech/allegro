# Quickstart: check the background noise

Everything runs locally with a stand-in for the runtime. No Azure access is needed.

```bash
cd code/management
uv run --locked pytest tests/unit/test_caller_background.py tests/unit/test_voice_conversation.py \
  tests/integration/test_voice_calls.py tests/contract/test_caller_audio.py tests/browser/test_callers.py
cd ../backend
uv run --locked pytest tests/unit/test_conversation.py -k refreshes_idle
cd ../..
uv run --project code/tools --locked python code/tools/scripts/ci.py check
```

| Expect | Proves |
| --- | --- |
| The noise has its level within 1 dB over one repetition, while the caller speaks and while it is silent | FR-001, FR-002, SC-001 |
| Over three repetitions no step at the seam is larger than the steps inside | FR-003, SC-002 |
| "Quiet" and "Street, loud" send the caller's voice byte for byte | FR-004, FR-007, SC-003 |
| The same call with and without noise has the same parts, times, turns, interruptions and ending | FR-006, SC-004 |
| During the last words Allegro gets only the noise, and a listener hears both | FR-005 |
| A noisy call ends like a quiet one when the runtime ends it for silence, and at the limit of minutes | FR-011, SC-006 |
| In the runtime, only written words of the caller restart the clock for silence, not sound (existing test) | FR-011 |
| A fresh run of the script gives the three files in the repository | FR-008 |
| Known test sound is in no log, trace or audit record | FR-009, SC-005 |
| The field's line of help is visible and read with the field | FR-007 |

## After the merge, in `int`

A person starts one call for each of the three backgrounds and switches **Listen in** on.

1. Does it sound like a train, a street and an office, without words or a click?
2. Is the train light, and are the street and the office clear but quiet enough to understand every word?

If a sound doesn't fit, open a bug. If only the level is wrong, change the number in
`services/caller_background.py`.

## Undo

Deploy the management image from before. Every call is quiet again, and no data needs a change.
