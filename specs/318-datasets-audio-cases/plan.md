# Implementation Plan: Console v2 · Datasets: audio cases

**Branch**: `copilot/feature-console-v2-datasets-audio-cases` | **Date**: 2026-12-27 | [Spec #318](spec.md)

## Summary

A dataset case can hold a reference to a made-up WAV clip. The browser sends the file to a new
path of the management app, which checks it and keeps it in the private evaluation storage. The
page's existing save adds the case. The clip plays through the app like a test recording. An
hourly job deletes clips that no version uses, and test runs leave audio cases out. See
[decisions](research.md), [data](data-model.md), [interface](contracts/clips.md) and
[validation](quickstart.md).

Evidence: {"track":"high-risk","reason":"intentChanged, interaction, interface, data, security, privacy, destructive","required":["spec","ledger","scope","expected outcome","visual decision","acceptance scenarios","plan","rationale","checks","research","data model","quickstart","flow","layout","reading order","accessible use","contract","compatibility","integrity","transition","impact","rollout","success and failure checks","recovery","tasks","current scope"]}

## Technical Context

Existing Python 3.15 and Reflex 0.11 management application on Azure Container Apps, with one
replica and 1 GiB of memory. Datasets stay in the Cosmos containers of #119. Clips go to the
private Blob container `evaluation`, which Terraform already has. No new dependency, container,
setting, role or permission. One existing setting accepts one more kind of value.

Rationale: A plain request can carry 30 MB in parts, while the page's connection refuses
messages of more than 1,000,000 characters. Checking the whole file before it goes to the
storage means that the storage never holds a refused or incomplete clip
([decisions](research.md)).

## The clip's way to the server

| Step | What protects it | Proof |
| --- | --- | --- |
| Request arrives | Session, origin, CSRF token, editor role and setting, all before the first byte is read | `test_only_an_editor_with_the_setting_can_upload` (new) |
| Body is read | A declared size over 30 MB is refused at once; the bytes are also counted, with a limit of 4 minutes | `test_one_byte_too_much_is_refused` (new) |
| File is checked | Real format, length and size, never the name | `test_a_wrong_or_damaged_file_is_refused` (new) |
| File is stored | Only after the check, in one request that never leaves a part. If only the storage's answer is lost, the whole clip is unused and the clean-up deletes it | `test_a_refused_or_broken_upload_stores_nothing` (new) |
| Case is saved | Editor again, all rules of saving, and the clip exists and is young enough | `test_a_case_needs_a_stored_clip` (new) |
| Clip is played | Session and the editor or tester role, on every request | `test_only_editors_and_testers_can_play` (new) |
| Reflex's upload route | Stays blocked with 403 | `test_protected_reflex_boundary_denies_uploads_without_dispatching` (exists) |

- The body goes in parts to a temporary file, never to the page's state. At most two uploads run
  at a time; a third is told to try again.
- The storage library holds the file in memory while it sends it. So only one clip at a time
  goes to the storage, which is at most 30 MB of memory.
- The browser compares the file's size with the limit before it sends anything. That is only the
  quick answer.
- The browser never sends the file's name. The answer has the clip's id and duration, no address.

## Design

Flow: **Add case** → choose an audio clip → the app sends and checks it → its duration appears →
type the transcript and the other fields → save → the dataset has a new version and the row
shows the duration → **Play** opens the player below the row.

Layout: The dialog keeps its one column. The optional field **Audio clip** sits above
**Caller turns**. With a clip, that field is called **Transcript** ("One line for each thing the
caller says"), the channel is fixed to *Voice*, and **Remove clip** is next to the duration. A
case row keeps its foldable part on the left and gets the play button on the right, outside the
part that folds. The player takes the full width below the row. At 320 px the button moves below
the text, and nothing scrolls sideways.

Reading order: In the dialog: note about made-up audio, clip, its state or error, transcript,
other fields. In the details: how many cases are audio cases and that test runs leave them out,
then the rows. A row reads name, *Audio* with the duration, play button. The transcript is where
the caller turns are today.

Accessible use: Native file field, buttons and `<audio controls>`, all in tab order. The play
button has the name of its case. Sending and the result are announced as a status, a refusal as
an alert at the field. *Audio* is a word, not only an icon. Starting one clip stops the other.
Focus goes to the player when it opens.

1. `services/evaluation_import.py`: one reason for each turn, not only one for all turns. Today a
   wrong form hides a secret in another turn, because saving stops at the first kind of mistake.
   So a line that is refused has each of its turns checked on its own.
2. `services/evaluation_clips.py` (new): checks a WAV file with `wave` and a comparison of all
   sizes, limits the parallel uploads and holds the hourly clean-up.
3. `adapters/clip_store.py` (new): put, read by range, look up, list and delete below `clips/`
   in the `evaluation` container. A small sibling of `recording_store.py`.
4. `models/evaluation.py`: the optional `clip` of a case. `services/evaluation.py`: `save()`
   checks new clips. `adapters/evaluation_store.py`: one query for the clips of all versions.
   `services/evaluation_import.py` still refuses a line with `clip`.
5. `settings.py`, `live.py` and `composition.py`: the value of the setting, the wiring, and the
   start and stop of the clean-up.
6. `api/clips.py` (new): the two paths. The parts of `api/recordings.py` that both need (range,
   streaming, private headers) move to one shared place, and recordings behave as before.
   `reflex_security.py`, `health.py`, `metrics.py` and `observability.py` learn the two paths.
7. `components/datasets_audio.py` (new): file field and player with their few lines of browser
   code. `state/datasets.py` and `pages/datasets.py`: a few lines each, because saving, conflicts
   and messages stay where they are. After an upload the state gets the id from the browser and
   the whole reference from the server's store. So what it sends to save equals what is stored,
   and its check after a lost answer keeps working.
8. `services/evaluation_runs.py`: leaves audio cases out and counts them.
9. Docs: `architecture.md` (the Evaluation Module diagram gets the clips),
   `configuration-guide.md`, `management-frontend.md`, `security.md`, `testing.md` and
   `runbooks/evaluation.md`.

Merge `main` before the first code change and before the last push.

Checks: `pytest` for the check, the store, the paths, the save, the clean-up and the runs, with
the existing test doubles and a test clock; the existing Playwright setup with axe and contrast
checks for one keyboard journey in both themes, which waits only for what the page shows; the
existing recording tests for the shared playback code; Ruff, mypy and docs checks through
`ci.py quick` and `ci.py check`; CI runs the full suites and CodeQL.

## Risk

Impact: Only someone with an editor's session can upload, and nobody can while the setting is
off. The clean-up is the only part that deletes. The table lists what can go wrong.

| Risk | Answer |
| --- | --- |
| The clean-up deletes a clip that a version uses | It lists clips older than 22 hours first, then asks all versions, then deletes. A new clip can be saved only in its first 20 hours, so a save can't meet the deletion, also while two copies of the app run during an update. If the query fails, nothing is deleted |
| A forgotten clip stays longer than 24 hours | The job runs every hour and at the start, so a clip goes after 22 to 23 hours, with one more try before 24. Failures are logged as a code |
| A large or slow upload fills memory or disk | Size limit while reading, two uploads at a time, 4 minutes each, temporary files are always removed |
| A file built to break the check | The standard library reads only the header; every size must match the real file; any other error is "damaged" |
| Recordings of real people are uploaded | The form and the docs forbid it. #273 owns the privacy review before the first use |
| A typo in the setting switches evaluation on | Only `enabled` or a complete storage address is valid. Anything else, such as `disabled`, stops the start as today |
| Audio, transcript or names leak through logs | Only counts and codes are logged. The path has the clip's random id |
| Shared playback code changes recordings | Moved without a change in behavior; the existing recording tests stay as they are |

It adds no notable cost: at most 30 MB for each clip, and one listing and one query an hour.

Rollout: Nothing changes for users on merge. The page needs the v2 shell (#297), and audio needs
the evaluation setting with the address of the storage (#273). No environment sets either.
Terraform stays as it is. The existing tests in [quickstart](quickstart.md#stays-off) prove this
before merge.

Success and failure checks: The journey adds a spoken case and plays it. Every refusal in
[quickstart](quickstart.md) leaves the storage and the dataset unchanged. A test puts the clean-up
into the middle of a save and finds the clip afterwards.

Recovery: While no clip has been saved, revert the pull request. Later, set the setting back to
`enabled` to stop uploads and playback. Datasets keep working and clips stay. To remove a clip
that must go, delete it in the storage; its case then says that the clip can't be played.

Limit: An image from before this change can't read a version that has a clip. So once a clip has
been saved, don't go back to such an image. Until then going back is safe.

Limit: While the setting is `enabled` or missing, or after a revert, the clean-up doesn't run. So
switching audio off has a second step, due within 24 hours: the operator lists the clips in the
storage, asks the stored versions which of them are used, and deletes the others. The runbook
has the exact steps and the query.

## Review deferral

Constitution X lets a person defer the independent security review of the design. The approval
asks for it and for the same with the privacy review, as the issue says.

- **Why it's safe**: no environment has the evaluation setting, so nobody can upload or play a
  clip, and the clean-up doesn't start.
- **Owner and time**: the security owner and the privacy owner, in #273, before the evaluation
  setting is first switched on.
- **Not deferred**: the code and spec reviews of this pull request, and CodeQL.

## Constitution Check

Checked against version 8.1.0 before and after the design. No violation.

- **I, VIII**: uses the Blob container and identity that Terraform has; no resource changes.
- **II**: private storage, server-side role on every request, no address or key in the browser,
  strict limits, made-up data only.
- **III**: the maintained docs and the existing diagram change in the same pull request.
- **IV, V, XVI**: stays inside the management application; reuses playback, stores and dialogs;
  no new dependency.
- **VII**: counts and codes only.
- **IX**: each task writes its failing tests first.
- **X, XI**: a person approves and decides on the deferral.
- **XVII**: one keyboard journey with axe and contrast checks in both themes.
