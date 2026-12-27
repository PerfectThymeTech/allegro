# Validation

Use the [prepared environments](../../docs/development-setup.md#frontend-and-browser-preparation)
from the repository root, with synthetic content and fake media only. `ci.py` means
`uv run --project code/tools --no-sync python code/tools/scripts/ci.py`.

1. `ci.py check` and `ci.py test` pass. The tests of the legacy test page pass
   unchanged.
2. **Chips**: a text and a voice turn with a refused handover and a failed tool show
   both in words and in order. A voice turn of exactly 2.0 s isn't marked; one of
   2.001 s is.
3. **Matching**: with two text messages waiting, each gets its own timing. A caller
   who interrupts gets a new message, and the turn before says "Interrupted". An event
   of an earlier session changes nothing.
4. **No timing**: a failed turn, and an event whose numbers don't fit, show no chips.
   The tab says "Timing isn't available for this turn." and the conversation goes on.
5. **Tab**: a text turn, a voice turn with agents, one without, and an interrupted one
   show what US2 lists. Compare every number with the event.
6. **Selection**: with the keyboard alone, select an earlier turn, let a new one
   arrive, and go back with **Show last turn**.
7. **Access**: as a tester without the editor role, read what the server sends to the
   page. It holds no agent or tool name.
8. **Clearing**: clear the conversation and start a new session. The page holds no
   timing and the tab says what it will show.
9. **Look**: open `/test` in the v2 test host in dark and light, at 1440 px and
   320 px, and compare it with the images in #141, without the parts out of scope.
   Save one screenshot per theme for the pull request.
10. **Off**: no environment, default or image selects v2.
