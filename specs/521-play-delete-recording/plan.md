# Implementation Plan: Play and delete a recorded session in Test Lab

**Branch**: `copilot/feature-console-v2-play-delete` | **Date**: 2026-12-28 | **Spec**: [#521](spec.md)

## Summary

The Session tab of Test Lab gets a "Recording" part. It plays and deletes the
recording of the session that just ended and the last ten of this tester in this
browser. It uses the existing addresses under `/v1/recordings`. The runtime loses the
right to replace a recording. See [decisions](research.md), [data](data-model.md) and
[how to verify](quickstart.md).

Rationale: Storing, playing, deleting and all access checks exist on the server. What is missing is a part of the page, so this change adds one browser component to Test Lab and no route, setting, state on the server or dependency.

Checks: One new browser test walks through not ready, ready, incomplete, deleted, somebody else's and a reload, and fails without the change. The Terraform test asserts the narrower role. The existing tests of Test Lab, of the old Test page and of the recordings API stay green. `ci.py check` covers format, lint and types, and Project checks run the complete suites in CI. See [quickstart](quickstart.md).

Evidence: {"track":"high-risk","reason":"intentChanged, interaction, data, access, security, privacy, destructive, irreversible","required":["spec","ledger","scope","expected outcome","visual decision","acceptance scenarios","plan","rationale","checks","research","data model","quickstart","flow","layout","reading order","accessible use","integrity","transition","impact","rollout","success and failure checks","recovery","tasks","current scope"]}

## Technical Context

Python 3.15 and Reflex in `code/management`, with a small React component as in
`components/datasets_audio.py`; pytest and Playwright; Terraform in
`code/infra/terraform/app_environment`. No new dependency, route, setting or log event.

## Constitution Check before design

No violation. Every request keeps its server check (II), the runtime loses a right it
doesn't need (II, VIII), failing tests come first (IX), and the documentation changes
with the code (III). Shared assets and other features' directories stay unedited (XIII).

## Design

Flow: The tester ends a recorded session. The page asks the server for up to one minute whether the recording is there, then shows the player or one sentence. Opening the Session tab also asks for the earlier recordings, one after the other. **Delete** opens a question. After it is confirmed, the recording leaves the server first and then the page and the browser's memory.

Layout: The part stands at the top of the Session tab, above the facts of the session. Each recording has one line with its length and dates, the player over the full width below it, and **Delete** after that. The parts stack at every width, so 320 px needs no second layout.

Reading order: The recording of the ended session, then "Earlier recordings", newest first, then the facts of the session.

Accessible use: The player is the browser's own audio control, so the keyboard and screen readers work without extra code. Its name holds the date and time of the recording. A status line announces waiting, ready, not found and deleted without moving the focus. It stands outside the two tabs, only for screen readers, because a hidden tab announces nothing. The question is a native dialog: Escape and **Cancel** return the focus to **Delete**, and after deleting it goes to the heading of the part, or to the tab if the part is gone.

Paths are below `code/management/management_app/` unless they start with `code/` or `docs/`.

1. **Right of the runtime (FR-012)**, `code/infra/terraform/app_environment/recordings.tf`:
   the runtime role keeps only `add/action`. The runtime makes two calls: it creates
   the append blob together with its metadata, only if none exists, and it appends
   blocks. Finishing is one more append, not a metadata update, so the reason to keep
   `write` doesn't apply ([R1](research.md#r1-right-of-the-runtime)).
2. **What the page says (FR-008)**, `components/live_audio_js.py` and `lab_audio_js.py`:
   the shared engine asks a small method for the text of an accepted recording. Its
   default is today's sentence, so the old Test page doesn't change. Test Lab says
   "Recording is on". After the end the line shows the notice about recording again, as
   today, so the tester reads it before the next session asks for the microphone.
3. **The new part**, `components/lab_recordings.py`: one component with its browser
   code and a small store in the page's module, like the session store in
   `components/frame.py`. The engine tells the store when a recording starts with its
   ID, when the session ends and when a new one starts. The new part isn't inside the
   engine, so it survives when a hidden browser tab ends the session and clears the conversation.
4. **Ask (FR-002, FR-003, FR-007)**: `GET …/peaks?track=caller&fromMs=0&toMs=10`
   answers with the length and the state, without loading audio.
   - After the end: 2, 5, 10, 20, 30, 45 and 60 seconds later, until there is an answer.
     A 404 at 60 seconds gives "The recording couldn't be found. It may still show up
     after a reload."
   - Opening the tab: one request after the other for the remembered recordings that
     aren't shown yet. A 404 shows nothing.
   - Length 0: "The recording couldn't be stored." for the ended session, nothing for an
     earlier one. Any state except `complete`: the player and "This recording is incomplete."
   - 429, a server error or no connection: "The recording can't be loaded right now." and
     **Try again**. For earlier ones, this is one line for all of them.
   - Every other answer counts like a 404, also one that isn't JSON. An environment without
     storage for recordings doesn't have the addresses, and nothing shows there. If only the
     choice is off, the addresses still answer for recordings that exist (FR-009).
5. **Play (FR-001, FR-014)**: an `audio` element with controls, `preload="none"` and
   no download entry, on `GET …/audio`. The length stands next to it as text, because the
   element knows it only after the start. Starting one pauses the others, and a
   starting session pauses all. If playing fails, the page asks again as in step 4.
6. **Delete (FR-005)**: after **Delete recording** in the question, the page loads the
   session for a fresh CSRF value and checks that it is still the same tester with test
   access. Then it sends `DELETE`. A 204 removes the entry, and so does a 404, because the
   recording was shown before. Everything else keeps it and says "The recording wasn't
   deleted. Try again."
7. **Remember (FR-006)**: see the [data model](data-model.md).

An accepted recording also adds entries to the short-lived audit: each question to the
server is one, and an early one says "not found". That is today's behavior of the
API; the schedule and asking only in the open tab keep the number small.

`docs/security.md`, `docs/management-frontend.md`, `docs/configuration-guide.md` and
`docs/runbooks/recordings.md` describe the page, the browser's memory and the narrower right (FR-016).

## Risk

Impact: Testers in an environment with recordings see the new part. Recording is off everywhere today, so nobody sees it yet. Deleting can't be undone, which the question says. Playing gives nobody a new right, because the server checks owner, environment and age for every request, as before.

Rollout: The page ships with the next image and stays empty until #267 switches recording on. The role changes with the next reviewed Terraform apply. Both can go first, because the runtime doesn't record until then. No migration and no flag.

Success and failure checks: The tests in the quickstart prove the page. The narrower right follows from Microsoft's documentation and isn't tried against real storage, because recording is off. The runbook therefore gets one check before recording is switched on: with the runtime's identity, creating and appending succeed and replacing is refused. If creating is refused, recording stays off, and calls work as before.

Recovery: Revert the pull request. The page loses the part, stored recordings still expire after 30 days, and the entries in the browser stay unused. If the check in the runbook fails, put `write` back in a reviewed Terraform change. A deleted recording can't be restored.

## Constitution Check after design

Unchanged, no violation. The browser keeps no voice, content or address (II), and
nothing new is logged (VII). The part uses the browser's own controls and existing
buttons (XVI, XVII). A person approves before any code (XI).
