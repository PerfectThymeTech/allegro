# Data model

Nothing is stored. All values live in the page state of one browser tab.

## Live read

`LiveRevision`: `number` (a whole number, or `None` when nothing was ever published), `live` (a
community is enabled), `unreachable` (names of the live communities that can't be reached; always
empty for a person who isn't an editor). A community without a name is "Unnamed community".

## Release card

| Value | Source | Shown |
| --- | --- | --- |
| Live revision | live read | "R13 live"; "Nothing live" when `number` is `None` or `live` is false; "Live revision can't be read" with **Retry** on failure |
| Draft | review, own draft with at least one change | "Draft R14" and "1 change" or "3 changes"; otherwise "You have no draft." |
| Check result | review | "Passed", "2 problems" or "1 warning"; problems come before warnings; "Update your draft first" when live moved on |
| Colleagues | number of listed drafts that aren't the person's | "1 colleague has a draft" or "2 colleagues have drafts"; nothing for 0 |
| Button | page registry | **Review release** with a draft, otherwise **Open Releases**; none without access to Releases |

The draft, the check result and the colleagues are read and shown only for editors on a host with
per-user drafts. If that read fails, the card says "Your draft can't be read" with **Retry** and
keeps the live revision and **Open Releases**.

## Items

| Order | Page | Appears when | Title | Detail | Button |
| --- | --- | --- | --- | --- | --- |
| 1 | Agent Studio | at least one community can't be reached in the own draft, or in the live revision without a draft | "2 communities can't be reached" | up to three names, then "and 2 more"; "In your draft" or "Live" | **Fix** |
| 2 | Test Lab | the last voice call is at least 72 hours older than the check of the status, or none is known | "No voice call for 3 days" or "No voice call yet" | the time of the last call, if known | **Test** |

## Checks

Each check is waiting, answered or failed. Its two seconds start with its first request and never
start again within the check, so the list of drafts and the review share them.

- The reachability check answers with the draft read, and for a person without a draft with the live
  read. The voice check answers with the status; it fails when the status can't be read, the
  conversation service doesn't answer, or a time isn't valid.
- The card is loading until every permitted check has answered or failed, for at most two seconds.
- Afterwards it shows the items in order and their number. It adds "Some checks are unavailable."
  with **Retry** while a permitted check has failed or is still waiting.
- If no permitted check has answered, it shows "Checks unavailable" with **Retry** instead.
- It says "Nothing needs attention." when every permitted check answered without an item, also when
  no check is permitted.
- A load of the status, also by **Refresh** in Service health, clears the earlier voice answer and
  starts its two seconds again.
- The silent refresh every 60 seconds reads the reachability again, never the status. It keeps the
  earlier answer until the new one arrives or fails. After two seconds without a new answer the note
  appears beside the earlier items, and "Nothing needs attention." is hidden until the answer arrives.
- **Retry** in this card reads the live revision and the draft again. If the voice check has failed,
  it also runs `StatusState.refresh`, as **Retry** in Service health does, because a plain load can
  return the same failed answer for 60 seconds. The status route still checks at most every 10 seconds
  for each session.
