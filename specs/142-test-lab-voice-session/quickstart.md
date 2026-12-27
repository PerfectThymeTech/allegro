# Validation

Use the [prepared environments](../../docs/development-setup.md#frontend-and-browser-preparation)
from the repository root, with synthetic content and fake media only. `ci.py` means
`uv run --project code/tools --no-sync python code/tools/scripts/ci.py`.

1. `ci.py check` and `ci.py test` pass. The existing tests of the public
   conversation endpoints and of today's test page pass unchanged.
2. **Voice**: start a voice session with a picked voice. The fake voice service
   receives that voice. The next session without one gets the revision's, and the
   configuration is unchanged.
3. **Refusals**: an unknown voice, a voice with a text session, and a changed,
   reused or expired permit are refused before a voice connection opens.
4. **Restart**: cancel keeps the session and the voice. Confirm ends it, waits for
   cleanup and starts nothing until the microphone is pressed.
5. **Access**: as a tester without the editor role, read what the server sends to
   the page. It holds no agent name, revision voice or idle timeout. Picking the
   published voice by name looks the same as picking any other.
6. **Copy**: both ids are copied with the keyboard alone. With the clipboard
   refused, the page explains how to copy by hand.
7. **Look**: open `/test` in the v2 test host in dark and light, at 1440 px and
   320 px, and compare it with the images in #142, without the parts of other issues. Save one screenshot per
   theme for the pull request.
8. **Off**: no environment, default or image selects v2, and today's test page
   sends no voice.
