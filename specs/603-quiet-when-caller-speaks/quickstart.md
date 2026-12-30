# Quickstart: check the lower volume

Everything runs locally with a made-up microphone and voice. No Azure access is needed. In a new
environment, first run `<ci> prepare` and `<ci> frontend`, where `<ci>` is
`uv run --project code/tools --locked python code/tools/scripts/ci.py`.

```bash
uv run --directory code/management --no-sync python -m pytest -q \
  tests/browser/test_lab_quieter_voice.py tests/browser/test_lab_voice_status.py \
  tests/browser/test_test_lab.py tests/browser/test_test_lab_replay.py \
  tests/browser/test_test_page.py tests/unit/test_test_console.py
uv run --project code/tools --locked python code/tools/scripts/ci.py check
```

| Expect | Proves |
| --- | --- |
| The volume is on its way to 0.2 at most 0.2 s after the made-up signal starts, without a message from the server | FR-001, FR-002, SC-001 |
| After a short sound it goes back to 1 when 0.6 s are over, and every packet is played once and in order | FR-004, FR-005, SC-002 |
| A sound of 10 s: up after 5 s, and not down again before a pause of 0.6 s | FR-004, Q5 |
| The voice goes silent after the caller spoke: the next answer starts at 1 | FR-003, Q6, SC-003 |
| A handover while the volume is lower: the next agent starts at 1 | FR-003, FR-009 |
| The real browser functions change the volume without a jump, also when it turns around | FR-001, FR-004, SC-002 |
| An echo of 0.06, one knock, a muted microphone and a caller who already spoke: always 1 | FR-006, FR-008, SC-004 |
| With **Mute sound** on, nothing is heard. Turned off again, Allegro is heard as usual | FR-007, SC-004 |
| Nothing else is sent, stored or written to the console | FR-010 |
| The tests of the voice status, Test Lab and the previous test page pass with their expectations | FR-009, SC-005 |

## With real loudspeakers

After the next deployment to `int`, with the loudspeaker of the laptop at normal volume:

1. Ask something with a long answer and stay quiet. Allegro stays at full volume.
2. Say "mm-hm". Allegro gets quieter for a moment and comes back.
3. Interrupt with a sentence. Allegro gets quieter at once and then stops.

If Allegro gets quieter in step 1, raise `LAB_QUIET_CALLER_LEVEL`. If nothing happens in step 2 or 3,
lower it. This test doesn't block the merge.
