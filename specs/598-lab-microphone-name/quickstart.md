# Quickstart: check the microphone button

Everything runs locally with a made-up microphone. In a new environment, first run `<ci> prepare` and
`<ci> frontend`, where `<ci>` is `uv run --project code/tools --locked python code/tools/scripts/ci.py`.

```bash
uv run --directory code/management --no-sync python -m pytest -q \
  tests/browser/test_test_lab.py tests/browser/test_lab_voice_bars.py \
  tests/browser/test_lab_voice_status.py tests/unit/test_frame_components.py tests/unit/test_theme_css.py
uv run --project code/tools --locked python code/tools/scripts/ci.py check
```

| Expect | Proves |
| --- | --- |
| The button, the small control and Space each change the name to the other action | FR-001, SC-001 |
| The button never has `aria-pressed` or the name "Listening" | FR-002, SC-002 |
| The small control is "pressed" while the microphone is off, and not while it is on | FR-003 |
| In forced colors, the button has its outline while the microphone is on, and none while it is off | FR-004 |
| While it is off, the button has the light color | FR-004 |
| After a muted test the button says "Start voice", and in the next test "Mute the microphone" | FR-001, edge cases |
| In every state of the status, muted or not, the name follows only the microphone, and Axe finds nothing | FR-001, SC-003 |

By hand, with a screen reader: start a voice test, move to the button, press it, and read it again.
