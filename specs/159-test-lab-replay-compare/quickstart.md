# Validation

Use the [prepared environments](../../docs/development-setup.md#frontend-and-browser-preparation)
from the repository root, with synthetic drafts, content and fake media only. `ci.py`
means `uv run --project code/tools --no-sync python code/tools/scripts/ci.py`.

1. `ci.py check` and `ci.py test` pass. The existing tests of Test Lab and today's test
   page pass unchanged.
2. **Compare**: hold a text test with two turns on live, then **Compare with…** another
   version that uses another tool. Each turn appears once, and only the turn with the
   other tool is marked.
3. **Voice**: end a voice test and choose **Replay as text**. The understood words are
   sent, on the same version. While the voice session is open, both buttons are off.
4. **Stop**: stop while an answer is on its way. Finished turns stay, that turn
   says that it was stopped, and the rest say "Not replayed". A new test can start once
   the end is confirmed.
5. **Failures**: let one turn fail, then let the runtime be full at the start and in the
   middle. The rows stay in place, and a refused start leaves the session as it was.
6. **Draft**: change the draft after a voice test on it. **Replay as text** is off and
   says so. As another person, no request can reach that draft.
7. **Back**: go back to an open text session and write another message. Then let the
   session end behind a comparison: it is read-only and says why.
8. **Look**: open `/test` in the v2 test host in dark and light, at 1440 px and 320 px,
   and compare it with the image in #159. Save one screenshot per theme for the pull
   request.
9. **Off**: no environment, default or image selects v2.
