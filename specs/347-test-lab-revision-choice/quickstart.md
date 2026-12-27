# Validation

Use the [prepared environments](../../docs/development-setup.md#frontend-and-browser-preparation)
from the repository root, with synthetic drafts, content and fake media only. `ci.py`
means `uv run --project code/tools --no-sync python code/tools/scripts/ci.py`.

1. `ci.py check` and `ci.py test` pass. The existing tests of the public endpoints,
   `GET /v2/runtime/configuration` and today's test page pass unchanged.
2. **Earlier revision**: publish two revisions that behave differently, in a host
   without drafts. A test on the earlier one shows the old behavior, by text and by
   voice. A session beside it uses the live one.
3. **Draft**: change an agent in a draft and test it. The change shows, and the live
   revision is unchanged. Change the draft again: the session keeps its copy and the
   Session tab says so.
4. **Refusals**: try N1 to N8 of the [plan](plan.md) against the servers directly,
   plus a changed fingerprint, an expired copy, a failed audit write, a draft with
   problems and an old runtime. No session starts, and nothing falls back.
5. **Cleanup**: end a session normally, by closing the page, and by stopping the
   server. The first two delete the copy; after the third it can't be read once 15
   minutes have passed (test clock).
6. **Access**: read what the server sends to a tester without the editor role: number
   and date of each revision, no draft, author, title or note. The only tool name is the
   one in the sentence of FR-016. Without such a tool there is no sentence.
7. **Look**: open `/test` in the v2 test host in dark and light, at 1440 px and
   320 px, and compare it with the image in #347. Save one screenshot per theme for
   the pull request.
8. **Off**: no environment, default or image selects v2 or a draft store, and today's
   test page sends no choice.
