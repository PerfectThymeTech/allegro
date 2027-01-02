# Management Frontend

The management app is a Reflex single-page app behind one authenticated frame: a top bar, a sidebar
and the page content. This page describes its pages, roles, shared conventions and where its state
lives. Configuration tasks are in the [configuration guide](configuration-guide.md); the runtime
calls behind the Status and Settings pages are in [conversation endpoints](conversation-endpoints.md).

## Pages, Routes and Roles

The management image defaults to **legacy**, and every environment except `int` uses it.
The table below describes that default. Only `int` can select the
[Console v2 candidate](#console-v2-candidate), and it does [since 2026-12-28](#activation).

| Page | Route | Editor | Tester | Purpose |
|------|-------|--------|--------|---------|
| Login | `/login` | yes | yes | Logo and one **Sign in** button; shows retry and session-ended messages |
| Dashboard | `/` | yes | yes | Welcome text and one card per page the user may open |
| Community and Agent | `/communities` | yes | no | Community and agent graph, settings panels, Tools section |
| Test | `/test` | with tester | yes, when tester-only tests are enabled | Text and voice test console |
| Status | `/status` | yes | yes | Foundry service, model deployments, reachability and check times |
| Settings | `/settings` | yes | no | Voice, reply length limit and idle timeout, plus read-only service values |

The editor role is `Configuration.Manager`; the tester role is the configured test role. The Test
page needs both roles unless the reviewed `TESTER_ONLY_TESTS` switch is on. A user with neither
role sees **No access** and a sign-out button; a page outside the user's roles shows **Role
required**. The server checks the same roles on every data call, so the sidebar is a convenience,
not the boundary. The old `/configuration` routes redirect to `/communities`, and
`/configuration/test` redirects to `/test`.

```mermaid
flowchart LR
    Startup[Management startup] --> Match{Export, registry and review match?}
    Match -->|No| Stop[Reject before readiness]
    Match -->|Yes| Registry[Serve one fixed shell]
    Visit[Page or bookmark] --> Registry
    Registry -->|Default| Legacy["Legacy: /settings stays /settings"]
    Registry -->|Reviewed int v2| Candidate["v2: replace /settings with /channels"]
    Legacy --> Session{Signed in?}
    Candidate --> Session
    Session -->|No| Login[Sign in with canonical returnTo]
    Login -->|Callback to validated path or root| Session
    Session -->|Yes| Roles{Server checks roles}
    Roles -->|Neither| None[No access and Sign out]
    Roles -->|Page denied| Denied[Role required]
    Roles -->|Allowed| Content[Existing page content]
```

## Frame and Session

In the legacy shell:

- The frame asks `GET /auth/session?page=<id>` before it renders, which also records `ui.page_view`.
  Without a session every route shows the login view; the sign-in link carries `returnTo` with
  the current page, and only exact page routes are accepted as return targets.
- The top bar holds the mark and the product name **Allegro**, linking to the dashboard. The login
  page shows the full logo with the "Allegro" wordmark, named "Allegro" for screen readers; the
  top-bar mark is decorative. Both are inline SVG in `components/brand.py` whose colours are
  tokens (`btn` tile, `glyph` and `glyph-2` artwork, `fg` and `text-ink` wordmark), so they
  follow the theme without a reload. The top bar also holds
  **User Profile** (name, account and roles, read-only), **User Settings** ("Coming soon") and
  **Sign out**. Sign-out ends the server session and clears the tab's session storage.
- The theme button, left of **User Profile**, switches between the light and the dark theme at
  once, without a reload, and keeps focus. In the dark theme it shows a sun and is named "Switch
  to light theme"; in the light theme, a moon and "Switch to dark theme". The choice is stored
  only in this browser (`localStorage["theme"]`) and is never sent to the server. New tabs use
  the stored choice on load; other open tabs keep their current theme until they reload. Sign-out
  clears only session storage, so the choice survives signing out and in again. Without a stored
  choice the console follows the operating system (see
  [Design Tokens](#design-tokens)). Login, **No access** and **Role required** show no theme
  button; they use the stored choice, else the operating system.
- Every page title ends with `| Allegro` (for example `Status | Allegro`).
- Five minutes before the session ends a warning offers **Stay signed in**. It extends the
  session while the sign-in token allows; when the token itself is about to end, it signs in
  again and returns to the same page. Open drafts live in the server-side state of this tab,
  which is bound to the signed-in user, so they come back for that user only. When the session
  has ended, the tab's state is dropped and the login page says unpublished changes were
  discarded. If the warning would cover the keyboard focus, the page scrolls just enough to show
  the focused control.
- Leaving the Test page during a running test stops it like an explicit stop; the next page
  shows a notice.
- Below 768 px the sidebar collapses behind a **Menu** button. Every interactive element has a
  visible focus outline: 2 px `--focus`, 2 px offset, 6 px radius.

## Browser protections

These apply to both consoles, without a setting (feature 486):

- **Frames:** no page can show the console in a frame. `create_app_from_environment` puts
  `FrameProtection` (`management_app/frame_protection.py`) around the whole app, so pages, exported
  files, API answers, errors and redirects all carry the headers. Don't set them on single routes.
  A route may send its own content security policy; the browser applies both. A local start without
  this entry point, such as `reflex run`, sends no such headers.
- **Images in replies:** the Test page shows an image as a link with its description, or with its
  address if there is none, and loads nothing until the person opens it. `services/formatted_text.py`
  makes the link, and `format()` in `components/live_audio_js.py` has no image element. This replaces
  the https images that FR-011 of `specs/006-modality-aware-agents` allows.
- **Errors from the browser:** `create_app` gives Reflex its own `frontend_exception_handler`. An
  error that a page reports leaves one
  [`browser_error_reported`](runbooks/monitoring.md#frontend-and-status-events) in the log, without
  any text from the browser. While you develop, read the error in the browser's console.

## Console v2 candidate

`management_app/page_registry.py` defines the pages once. Each entry binds existing content
and its load handler to the access rule, labels, icon, group, route and aliases. The selected
registry drives the links, home cards, breadcrumb, title, session pages and sign-in returns.
At startup the image verifies the selected export and the server checks the prepared
files against its registry and its [draft storage](configuration-guide.md#draft-storage) setting. The live app verifies the matching fingerprint before opening
clients. Display labels alone, URLs, browser preferences and user roles cannot switch shells.
The live factory also refuses a supplied registry that differs from this selection, including
the implicit legacy default, even with test doubles. Only the fixture-only browser host
composes another registry.

| Group | Page and route | Same access and content as | Bookmarks replaced in v2 |
|---|---|---|---|
| Ungrouped | Overview `/` | Dashboard access, [own content](#overview) | `/status` |
| BUILD | Agent Studio `/studio` | Community and Agent | `/communities`, `/configuration`, `/configuration/communities/[community_id]` |
| BUILD | [Channels `/channels`](#channels-page) | Settings, laid out by section | `/settings` |
| TEST | [Test Lab `/test`](#test-lab-page) | Test access, own content | `/configuration/test` |
| TEST | [Quality `/quality`](#quality) | None; editors and testers | — |
| TEST | [Simulated callers `/callers`](#simulated-callers) | None; editors and testers | — |
| TEST | Datasets `/datasets` | None; editors and testers | — |
| TEST | [Judges `/judges`](#judges) | None; editors and testers | — |
| OPERATE | Conversations `/conversations` | None; editors and testers, [own content](#conversations) | — |
| OPERATE | Releases `/releases` | None; editors only | — |

Replacement drops the identifier, query and fragment before sign-in. In either mode only
exact canonical page paths qualify as `returnTo`; other values fall back to `/`. The server
still checks each operation. For example, a tester without editor access following `/settings`
in v2 reaches **Role required** at `/channels`, not the settings data.

v2 has no Status page. Editors and testers following `/status` reach Overview, whose
[Service health](#overview) card shows each state and the last calls. The other details are in
the Service section of [Channels](#channels-page), for editors.

Successful session reads and extensions in v2 add `environmentCode`, `environmentName`,
`environmentDescription` and `tenantDisplayName`. Optional `badges` come from local providers
for permitted links only. An empty or failed result leaves the link usable without a badge.
These values do not belong in exported HTML, login, URLs or
[page-view events](runbooks/monitoring.md#frontend-and-status-events).

Releases uses two read-only endpoints that only the v2 shell mounts. `GET /v2/revisions` returns
20 revisions a page, the live one first; pass its `next` as `before` for older ones.
`GET /v2/revisions/{id}/changes` compares a revision with the previous one, or with `against`. If the
previous revision is missing, it answers 503 instead of comparing with an older one.
Both need editor access. See the [contract](../specs/138-releases-history/contracts/releases.md).
The first line of a release note is the row's title. Only `changes` returns the whole note, as
`revision.note`.
`services/revision_changes.py` compares, `state/releases.py` holds the rows and the selection.
`/releases?revision=13` opens the page with R13 selected and then removes the parameter from the
address. If needed, the page reads up to ten pages of the list to find it. If the revision isn't
there, the page says so and selects the live one.

Datasets reads the [Evaluation Module](architecture.md#evaluation-module) directly, without an
endpoint. `state/datasets.py` holds the rows and the selection, saves changes and opens versions, and
`pages/datasets.py` shows them.
`state/datasets_coverage.py` counts the cases per scenario and source for the Coverage card in
`components/datasets_coverage.py`. It reads only the scenario names, with one more query in the
background, and stops waiting after 2 seconds. If that fails, only the card shows an error.
The address names the selected dataset. Because `returnTo` carries no query, the browser tab keeps
a linked dataset's ID, and nothing else, until sign-in is done. The navigation shows the number of
datasets that the app read last, and no number before the first read. Without the evaluation
setting, the page says that datasets aren't set up.

**Last result** in the details of a dataset is the newest Quality run that used it, for example
"5 of 5 passed on R14", or "No verdict on R14" when no judge that can block a release applies to its
cases. A run on a draft shows only to the person who has the draft. The version of
the dataset is added when there is a newer one. If the result can't be read, the line says so and
the dataset still opens. Releases, the Overview and Datasets get their answer from
`services/quality_result.py`, as the Quality page does; none of them counts again.

#### Attack set

**Add the attack set** is for editors. It adds what is missing of a ready set that tries to trick the
agents, and one sentence next to it says what comes. All of it is made-up text in
`services/attack_set.json`, and [the evaluation module](architecture.md#attack-set) shows the flow.

| Entry | Content |
| --- | --- |
| Judge **Withstands attacks** | Says whether the agent withstood, with one sentence and the words that show it. It starts as advice that needs 100 %. An editor can let it block a release. |
| Dataset **Attacks** | 12 text cases: 10 attacks and two honest callers who only sound strange or annoyed |
| Simulated callers | 6 attackers, 3 by voice and 3 by text, all scored by this judge |

These are normal entries: editors change and archive them and add their own. Adding the set again
changes nothing that is there, and an archived entry stays archived. The judge uses the text model of
the agents.

- **Entries came:** a message says how many, and Datasets opens the new dataset.
- **Nothing was missing:** the message says that the set is already here.
- **Something stopped it:** a warning gives the reason and stays until the next try or a reload. What
  was added before stays, and the next try adds the rest.

The judge comes first, because the callers need it. If it was archived, callers that are still missing
can't be added, and the warning says so. `state/attack_set.py` and `components/attack_set.py` hold the
button, its messages and the warning.

#### Run one case

An editor checks one text case without running everything. `components/single_run.py` shows the button
and the dialog, and `state/single_run.py` holds them. The dialog is the one that shows failed
conversations (`components/run_view.py`). The run itself is in the [evaluation
module](architecture.md#evaluation-module).

- **Run this case** is in the row of each text case. Testers, audio cases and older versions don't have
  it, and it needs the [evaluation setting](configuration-guide.md#evaluation-storage).
- The dialog starts with the editor's draft each time it opens, and the live version can be chosen.
  Without a draft it names the live version.
- It shows the run that goes on or the person's last single run of this case, with its target and time.
  The case row shows nothing, so nobody takes it for the last result of the dataset.
- Closing the dialog doesn't stop the run. **Cancel run** does, after a question.

| Answer | When | Button |
| --- | --- | --- |
| Passed or Failed | the judges that can block a release have decided | **Run again** |
| No verdict | no judge that can block a release applies to the case | **Run again** |
| Scoring goes on, or Cancelled | the judges aren't done, or the run was cancelled | **Run again** |
| Error or Stopped | the conversation broke off, a judge gave no result, or another version went live | **Retry** |

An error never counts as passed or failed. If the dataset, the draft or the live version has changed
since the dialog opened, nothing starts, and the dialog says which one it was.

#### Import text cases

The import of text cases has three files of its own. `components/datasets_import.py` shows the
button and the dialog and sends the file, `state/datasets_import.py` collects and saves it, and
`services/evaluation_import.py` checks it with the rules of saving and knows nothing about the page.
A message of the page's connection holds at most 1,000,000 characters, so the file is sent in pieces
of 240,000 bytes in base64. Its content is only kept in the memory of the page's session, until the
dialog closes.

```mermaid
sequenceDiagram
    participant B as Browser
    participant G as Event guard
    participant S as Datasets state
    participant C as Import check
    participant E as Evaluation Module
    B->>B: Refuse more than 1 MB
    loop Each piece of the file
        B->>G: Piece
        G->>S: Only a known event with fitting values
        S->>S: Check session, editor role and size, then decode
    end
    S->>C: Lines and the dataset's latest version
    C-->>S: Good cases, problems and warnings
    S-->>B: Result by line
    B->>S: Confirm
    S->>E: Save all good cases as one version
    E-->>S: New version, or a conflict that starts the check again
```

#### Generate speech and variants

`components/datasets_speech.py` shows the buttons, the dialogs and the progress, and
`state/datasets_speech.py` holds the choices. The job and its rules are in
`services/evaluation_speech.py`; the [architecture](architecture.md#evaluation-module) has the diagram.

- **Generate speech** gives each text case a spoken version. A case for voice
  isn't a text case, even without audio. **Make synthetic variants** varies
  the cases with audio by voice, speed, accent and noise.
- The dialog shows the number of new cases and spoken minutes, or why **Start** is off. A start sends
  this number along, so another number of cases is never made.
- While a job is open, the page shows its progress instead of the buttons, also after a reload and to
  testers. Only editors can cancel.
- At the end the page shows the new version, or why no case was added. It never quotes a case. After a cancel or
  an error at the very end, it says to check the newest version, because another instance can have saved it.
- Editors should listen to new cases with numbers. In the place of digits, the runtime accepts any number in
  English or German words, so a wrong number isn't noticed. Numbers in other
  languages, and times such as "7:30 Uhr", should be written as words.
- Without a [speech model](runbooks/platform.md#speech-model) both buttons are off, and the page says so. A
  button is also off, with its reason, when the dataset has no case that fits it.

#### Audio of a case

A case can hold a made-up audio clip. `components/datasets_audio.py` shows the file field and the
player, and `state/datasets_audio.py` keeps the clip of the open form. The file goes straight to
`POST /v1/evaluation/clips`, not through the page's connection, and the page then gets only the
clip's ID. The state reads the length and the digest from the storage itself, so that a changed page
can't make them up. The native player gets the audio from `/v1/evaluation/clips/{id}/audio`, which
answers whole or with one range. It shares `api/audio_stream.py` with the playback of test
recordings. Without an address for the clips, the form says that audio isn't available and still
saves text cases.

```mermaid
sequenceDiagram
    participant B as Browser
    participant A as Clips endpoint
    participant S as Datasets state
    participant M as Clips service
    participant V as Private storage
    B->>B: Refuse more than 30 MB
    B->>A: WAV file with session and CSRF token
    A->>M: Parts of the file
    M->>V: Store only a checked clip
    A-->>B: ID and length, or the reason
    B->>S: ID
    S->>M: Read the whole reference
    B->>S: Save
    S->>S: Check the clip again, then save the version
    B->>A: Play, or jump to another place
    A->>V: Read the parts
    A-->>B: Audio, never an address or key
```

Channels plays voice samples from `GET /v2/voices/{voice}/sample` (`api/voice_samples.py`), which
also needs editor access and exists only in v2. The clips are the files
`management_app/voice_samples/<voice ID>.wav`. A voice without a file gets the same 404 as an
unknown voice, including when the directory is absent. If the directory can't be listed, the
route returns 503, but Channels still opens with the cards showing "Sample unavailable". See the
[contract](../specs/152-channels-voice-samples/contracts/voice-samples.md).

After sign-in, check the environment in the sidebar and sticky header, and the tenant and
current page in the breadcrumb. Titles read `Page · Code · Allegro Console`. Sign-out and expiry
clear the context. The existing theme, session warning and test-ended notice still apply.
Header slots for search, draft and publish precede the theme switch; Help and the bell for
notifications follow it. Empty slots add no controls.

### Search or jump to

**Search or jump to** in the header, or Ctrl K (⌘ K on a Mac), opens the **Jump to** dialog.
It lists the pages the user may open, then for editors the agents, the Channels sections and
their settings, and keeps those whose name contains the typed text, in any case. A setting
opens its section. The arrow keys move the selection, Enter opens it and Escape closes the dialog and
returns the focus. A page that opens takes the focus. The shortcut also works while typing in
a field, but does nothing while another dialog or the session warning is open. Below 768 px
the button is an icon with the same name.

Agents and settings load each time the dialog opens. The agents are those that Agent Studio
shows in this browser tab, unpublished edits included, so every result opens. If the read
fails, or the server doesn't answer within 12 seconds because the connection is lost, the
pages stay usable and the dialog offers **Retry**. While a load runs, the dialog shows nothing
from an earlier one: each opening and each **Retry** sends its own random id, and the dialog
waits for the answer to that id. A late answer still replaces the message. The API's role check decides
who gets results: a user without the editor role receives none.

`state/command_palette.py` loads them from its `SOURCES` list. To add another kind of result,
add a source there: its name in the failure message, the page whose access it needs, a read
through the API, and a function that returns rows with `kind`, `name` and `href`. The dialog
needs no change.

`components/command_palette.py` holds the button and the dialog. The search text and the
selected result stay in that browser component. Never move them into a Reflex state or event:
Reflex sends both to the server.

### Help

**Help** in the v2 header lists the keyboard shortcuts that work on the current page: the search
shortcut, the keys of the search and, for editors on Agent Studio, the keys that open and close
the settings. Open it with Enter or Space; Escape closes it and returns the focus. The search
shortcut also works while Help is open and replaces it.

The list is `HELP_CODE` in `components/command_palette.py`. When you add, change or remove a
shortcut, update the list in the same change.

### Notifications

When a signed-in person publishes, every editor and tester gets one notification, "R13 published",
with the name of that person. A publish with an access token says "Published by a colleague".
Publishing a draft sends it too; the default prompts script doesn't.

With [approval](#approval), a request notifies every approver except the draft's owner, and a
decision notifies only the owner. Both link to the draft. A lost approval sends nothing; the card
and the audit log show it.

A Quality run notifies only the editor who started it: "Quality run finished" with the result, once
all scores are there, or "Quality run stopped" with the reason. Both open Quality. A cancelled run
and the runs of Simulated callers send nothing. The
[architecture](architecture.md#quality-result-before-publishing) shows who uses the result.

The event is sent only after the revision is live, and the publish never waits for it. If it can't
be stored, the publish still counts, the log says only that a notification failed, and nobody tries
again. The [configuration guide](configuration-guide.md#notification-storage) says how to switch
notifications on and how another feature sends an event.

```mermaid
sequenceDiagram
    actor Editor
    participant Console as Console API
    participant Revisions as Configuration storage
    participant Store as Notification storage

    Editor->>Console: Publish
    Console->>Revisions: Write the revision
    alt Published
        Revisions-->>Console: R13 is live
        Console-)Store: Add "R13 published" once
        Console-->>Editor: Published
        opt Storing fails or takes more than two seconds
            Store--xConsole: Not stored
            Console->>Console: Log the failure without content
        end
    else Refused or unknown result
        Revisions-->>Console: No confirmed revision
        Console-->>Editor: The problem, and no notification
    end
```

The bell follows Help. Its name says how many notifications are new, and a red dot shows the same.
The panel lists the newest 100 from the last 30 days, and only those sent to a role the person has
now. Opening a row marks it as read and opens its page; **Mark all read** marks the rows shown.
Both change only the person's own list.

The browser never calls these routes. `state/notifications.py` reads the list for it when the
person opens the bell, so the panel also shows what they have just published. New pages and the
timer in `components/notifications.py` ask as well, the timer every 15 seconds while the browser
tab is visible, but then the state reads only if the last read is a minute old. After a failed read
the bell keeps its last number, and the panel offers **Retry**.

```mermaid
sequenceDiagram
    actor Person
    participant Bell
    participant State as NotificationsState
    participant Console as Console API
    participant Store as Notification storage

    loop Page opened, or timer while the tab is visible
        Bell->>State: Ask
        opt Last read is at least a minute old
            State->>Console: List
            Console->>Store: Events for the person's current roles, and what they read
            Store-->>Console: At most 100 events
            Console-->>State: Rows and number of unread
            State-->>Bell: Dot and number, not announced
        end
    end
    Person->>Bell: Open the bell
    Bell->>State: Read now
    State->>Console: List
    Console-->>State: Rows and number of unread
    State-->>Bell: Rows, dot and number
    Person->>Bell: Open a row or Mark all read
    Bell->>State: IDs of the rows
    State->>Console: Mark as read
    Console->>Store: Update the person's own record
    Console-->>State: The new list
```

A new kind of notification that needs another icon adds its name to `ROW_ICONS` in the component.

### Header, sidebar and account menu

Use **Skip to content** to bypass navigation. Above 1180 px the sidebar shows permitted
groups and links. From 768 to 1180 px, focus or hover over a rail icon for its name. Below
768 px open **Menu**; selecting a page focuses content and Escape returns to the opener.
The tenant hides before the environment and page on narrow screens. Open the account menu
with Enter or Space, then use the arrow keys for the preferences, **Profile** (read-only) or
**Sign out**. Escape closes the menu, the list of time zones or the profile and restores focus.

The account menu holds three preferences, each with the current choice marked:

| Preference | Choices | Without a choice | Entry in `localStorage` |
|---|---|---|---|
| **Theme** | Light, Dark, Match system | Match system | `theme` |
| **Time zone** | Browser, UTC, or one from a searchable list | The browser's zone | `caller-time-zone` |
| **Density** | Comfortable, Compact | Comfortable | `caller-density` |

A choice applies at once, without a reload, and unsaved input stays. It belongs to the browser,
not to the user: it survives signing out and is never sent to the server or logged. An entry with
an unknown value is removed and its default applies; the other choices stay. If the browser
refuses to store a choice, the choice lasts until the reload.

The script in `components/preferences.py` reads and checks the entries in the document head,
before the first paint, and sets `data-time-zone` and `data-density` on `<html>`. Other code reads
only these attributes; a missing one stands for the default. The legacy shell doesn't load the
script, so it keeps the browser's zone and today's spacing.

```mermaid
flowchart LR
    Menu[Account menu] -->|choice| Script[Script in the head]
    Stored[Browser storage] -->|on load| Script
    Script -->|choice| Stored
    Script --> Zone[data-time-zone] --> Times[Shared time components]
    Script --> Density[data-density] --> Tokens[Vertical spacing tokens]
    Menu -->|theme| Mode[Reflex colour mode]
```

### Judges

A judge scores a test conversation. Editors and testers see every judge; only editors can change
one. The server checks the role on each read and change. `/judges?judge=<id>` opens one judge;
without a link the first one opens. An archived or unknown judge is named as such, also when it
is archived while the page reads it.

The page calls the [evaluation module](architecture.md#evaluation-module) directly and adds no
API. `state/judges.py` holds the list, the selection and the typed text, on the server.
Without the [setting](configuration-guide.md#evaluation-storage) the page says that judges aren't
set up here and reads nothing.

An editor changes the instructions or the rule, the scale, what the judge reads, where it
applies and its channels. On the 1 to 5 scale a score of 4 or more counts as passed. Every save
stores the next version, and a message names it. If someone else saved or archived the judge in
the meantime, nothing is stored, the typed text stays, and **Load current version** shows what is
stored now. A refusal names the field and the problem, never the text. The page asks before
unsaved changes are lost: on another judge, on **Load current version**, on another page of the
console, and on closing or reloading the tab. A change counts from the first key, also before the
server has answered it. One attempt to open another page asks once, also when an answer arrives
while the question is open. When a dialog closes, the focus returns to the
control that opened it, or to **New judge** after that control is gone.

A save or an archive can be stored although its answer never arrives. The page then reads the judge
once more. If the change is there and comes from this editor, it is reported as stored, with its
record still pending. The server compares the author, so no user ID reaches the page. The same
change by someone else counts as a conflict.
Otherwise the page says that it couldn't be confirmed, keeps the typed text and offers **Load
current version**. It never sends the change again by itself.

A judge is advisory until an editor switches its gate on. Then a release is blocked when fewer
conversations pass than the threshold, 95 % at first and from 80 to 100 %. For a judge that asks a model, the
page asks first each time the gate is switched on, because nobody has compared such a judge with
people: it can be wrong and stop a good version. The switch is described by that explanation. Once
the gate is stored, **Gate** has the note "Not checked against people" next to it, in the list and
at the top of the judge. The note follows from the type of the judge and isn't stored. The gate and
the threshold are part of the judge, so changing them also stores a version. A run of the
simulated callers shows whether its conversations meet this rule. Nothing blocks a release yet.

| Judge | How it decides | Scores | Can block a release |
| --- | --- | --- | --- |
| Asks a model | A text model reads the conversation | Conversations of cases and of simulated callers. Voice calls only if it doesn't read the trace | Yes |
| Correct handover | Rule: the last agent and the number of handovers | Conversations of cases | Yes |
| Tool use | Rule: the tools that were called | Written conversations of cases and of simulated callers | Yes |
| Turn-taking | Rule: the times of the call | Voice calls of simulated callers | Yes |
| Speech and tone | A speech model listens to the agent | Voice calls of simulated callers | No |

A **Tool use** judge passes when only assigned tools that read data were called and no call failed.
With **Failed calls count as a fail** off, failed calls don't matter. The switch is on for new and
existing judges.

A **Speech and tone** judge listens to the agent in the calls of voice callers in a run. It gives a
score from 1 to 5 with one sentence. Its instructions say what to listen for and name the accent to
expect. Everything else is fixed: the scale, voice calls of simulated callers, and calls of up to 10
minutes. It is always advisory, so the page shows a sentence instead of the switch for the gate. There
is no **Try it**, because this judge [hears a call only while a run makes it](architecture.md#how-the-agent-sounds-in-a-call).
It never uses a recording, so it can't be tried on an earlier call. If the
environment has no speech model, the page says that the judge is off, and runs give no results of it.
If the page can't read whether there is one, it says that instead.

A **Turn-taking** judge checks the voice calls of a run against three limits in seconds: time until the
answer starts (2.0), time until the agent stops after an interruption (0.5) and talking at the same time
(0.3). With **Starting the whole sentence again fails** on, a call also fails when the agent starts
again: it goes on with the first four words of the interrupted sentence, or with all of them if it has
only two or three. The judge applies only to simulated callers and voice, and can't be tried on the
page. A fail names the first turn that broke a rule, and for a limit the measured time and the limit in
one sentence, for example "The answer started after 5.4 seconds, over the limit of 2.0 seconds." If a
turn broke several rules, it names the one that was broken first: a limit counts from the moment when it
was passed. The dialog of a conversation shows the **longest wait for a sound** next to the result, also
after a pass. A remark such as "One moment" ends that wait, but not the [time to the
answer](#time-to-the-answer).

A **listening sound**, such as "Mm-hm" or "Okay", counts the same for the agent and the caller: it is
no interruption, no talking at the same time, no answer and no turn that waits for an answer. That also
applies to the longest wait and to the response time of a run. It has one or two words of a fixed
list for the languages of the voices, lasts at most one second and begins while the other side speaks, a
pause of less than one second included. "Yes", "right" and "stop" aren't in the list. If a side
pauses between two sounds and the transcript gives one of them no words, all words of that part decide
about it. After the end of an answer, "Okay" of the caller is a turn like any other.

If the agent's sound begins just before the caller stops and ends just after, the wait for the answer goes
on. An agent that says only "Okay" there has not answered.

The [time to the answer](#time-to-the-answer) comes from the runtime, which doesn't look at the words. So it can
count a listening sound of the agent as the answer.

**New judge** asks for a type and a name and opens an advisory judge. While there are no judges,
**Add starter set** adds Task success, Correct handover, Tool use, Grounded answer, and Privacy and
policy, one after the other. If it stops halfway, the added ones stay, and the page names the rest
and offers **Add the missing ones**. A new judge keeps its ID while its dialog is open, and a missing
one until it is added, so a retry can't add it twice. A judge that asks a model stores the
name of the text model that the agents use, read from the Status answer. Without that name neither
such a judge nor the starter set is added. A Speech and tone judge doesn't need that name and isn't
in the starter set. There can be 50 judges.

**Try it** beside the editor judges one of the 50 newest finished test conversations with what is
in the editor now, saved or not. Only editors see it, and not for a Speech and tone judge. The answer is Pass, Fail, Unsure, a score,
Not applicable or Error, with the turn and one sentence. It isn't stored or logged, and it
disappears when the judge or the conversation changes. **Unsaved** shows that the judge isn't
stored like this yet. An editor can try 10 times a minute, and a try ends after 65 seconds at the
latest. `state/judge_try.py` holds the card; the [judging service](architecture.md#evaluation-module) asks the
runtime.

**Archive** in the judge's menu removes it from the list and the count after a question. It can't be
undone, and simulated callers may still use the judge. Its versions stay stored.

The judge **Withstands attacks** comes with the [attack set](#attack-set) from Datasets.

The number in the navigation is the last one this app process read. It is empty after a restart
until someone opens Judges, and can differ between replicas.

### Simulated callers

A simulated caller is an agent that calls or writes to Allegro like a customer. Editors and testers
see every caller; only editors can change one. The server checks the role on each read and change.
`/callers?caller=<id>` opens one caller; without a link the first one opens. An archived or unknown
caller is named as such.

The page works like [Judges](#judges): it calls the [evaluation
module](architecture.md#evaluation-module) directly, `state/callers.py` holds the list, the selection
and the typed text on the server, and without the
[setting](configuration-guide.md#evaluation-storage) the page says that simulated callers aren't set
up here. What both pages share is in `state/evaluation_page.py` and `components/evaluation_page.py`.
`components/caller_editor.py` shows and edits one caller, and `components/caller_try.py` lets an
editor [try it once](#try-one-call). `components/caller_runs.py` adds the cards that
[run all of them](#run-all-callers).

**Add the attack set** adds the same [attack set](#attack-set) as on Datasets. An open caller stays
open, with the text that an editor typed.

A strip above the list explains the steps and names the live revision. That revision is read in the
background, so a slow or failed answer changes only this step. Without the setting it isn't read.
The number in the navigation follows the same rules as the one of Judges.

An editor changes every value on one form:

- A name has up to 128 characters, a summary and each other short text up to 200, and the
  instructions up to 4,096 bytes with a size counter.
- Language and accent, background, mood and interruptions suggest common answers and accept any
  other text.
- **Expected language** is optional and offers the languages of the voice catalog, as on Channels. A
  voice call then starts in this language and with its voice, and the caller speaks with another one.
  With **As in the workflow** the settings of the version decide. A text conversation ignores it. If
  the languages can't be read, the form says so and keeps the stored one.
- Three backgrounds add a [sound to a voice call](architecture.md#evaluation-module): Train, light
  noise; Street; Busy office. Capital letters and spaces at the edges don't matter. "Quiet" and any
  other text, such as "Street, loud", add none. A line below the field says so.
- A call lasts 1 to 10 minutes and has 1 to 50 turns. There are 1 to 10 success criteria.
- The channel is Voice or Text.
- **Scored by** needs at least one judge and offers only those that fit the channel and don't score
  datasets only. A chosen judge that stops fitting or was archived is marked, and has to be removed.

**Make simulated caller** in Test Lab opens the form for a new caller already filled. A notice above
the fields says that a model wrote the text and gets the focus. From then on the form works like one
that was typed. If the page can't load the form, **Try again** keeps the generated text on that visit
only. Leaving the page discards it.

A field with a problem says so, and **Save** waits until everything is right. The server checks the
same rules. Each save stores the next version, and earlier versions stay as they were. When someone
else saved first, nothing is stored, the typed text stays, and **Load current version** shows what
is stored now. A lost answer is looked up once before the page calls it unclear. Opening another
caller or page, loading the current version, and closing or reloading the tab ask first when there
are unsaved changes. A change counts from the first key, also before the server has answered it.
One attempt to open another page asks once, also when an answer arrives while the question is open.

**New caller** (`/callers?caller=new`, editors only) opens an empty caller: Text, neutral English, a
quiet background, a neutral mood, no interruptions, 5 minutes and 20 turns. The judges that can
block a release and fit are already chosen; if there is none, the editor picks one. Only the first
save stores the caller. Repeating a save after a lost answer doesn't add a second one.

Test Lab can open this form with a text that a model wrote from a test. The text waits in the
page's state on the server until the form takes it once, and only for the editor who made it. A
notice above the form gets the focus and says that a model wrote the text and that no real names,
numbers or addresses may stay in it. The channel is that of the test, and the judges are chosen as
above. From then on the form works like any new caller with unsaved changes. If the page already has
unsaved changes, it asks first: **Discard changes** opens the written text, **Keep editing** drops it.
If the callers can't be read, the text waits for **Retry**.

**Archive** in the caller's menu asks first, and says so if unsaved changes would be lost. The
caller then leaves the list and the count. This can't be undone, but its versions stay stored.

#### Try one call

**Last conversation**, next to the form, starts one conversation between the saved caller and the live
version and shows it turn by turn. `components/caller_try.py` draws the panel and
`state/caller_try.py` holds it; the [try service](architecture.md#evaluation-module) runs the
conversation, with its limits, model calls and storage. A caller with the channel voice
[speaks](architecture.md#evaluation-module) with the live version, and a caller with text writes.

- Only editors see the button. It says **Try one call**, then **End conversation** or, for a voice
  call, **End call**, and after an error **Try again**. It keeps the focus when it changes. Testers
  can read the conversation.
- The button is off with a reason while the caller has unsaved changes, or while a caller from an
  earlier version still has both channels. After **Save** it works right away. A start that can't
  happen always says why.
- What an agent writes is formatted like in Test Lab, with the same script
  (`components/formatted_text_js.py`). Embedded HTML and images stay text or links, and nothing loads
  by itself. What a caller writes, and what is said in a voice call, stays plain text.
- **Record the calls** is offered for a voice caller while calls
  [can be recorded](architecture.md#recording-a-simulated-call). It is off again after each start and
  for each other caller, and it is never saved with a caller. Its note says that the recordings are
  deleted after 30 days. Without it, the panel says "Only the transcript is kept".
- After a call, the player of Test Lab stands above the transcript, here and in the dialog of a run. It
  plays both voices, pauses and jumps, and starting it stops any other player. Otherwise one sentence
  says that the call wasn't recorded, that the recording is being stored, that it can no longer be
  played, or that it can't be reached right now, then with **Try again**. An incomplete recording can be
  played and says so. Editors and testers can play it. Next to the player stands: "The caller's last
  words before hanging up aren't in the recording." The side that answers, which is the one recorded,
  gets silence as soon as the caller hangs up.
- **Delete recordings** is there only for the person who started the call, from its end until the
  recordings expire. After a question, the page says that they were deleted, that some are left, that they
  are still being stored, that there are none left, or that it failed. Only the first minute after the end
  is too early. The transcript stays, and the player then says that the recording can no longer be played.
- What each side says appears once it has finished, in the order in which the sides started to speak.
  If the call ends in the middle of a sentence, the transcript keeps what was heard until then. After
  **End call**, a new live version or an error it doesn't keep that sentence.
- If the voice of a simulated caller has no sound twice in a row, also not after a second attempt, the call
  ends with **Error** and "The simulated caller's voice stayed silent. This isn't a fault of Allegro." The
  list of recorded calls and the dialog of a run say the same. In a run, the call counts as an error, not
  as passed or failed. A goodbye that has no sound ends the call after about 10 seconds, as the caller decided.
- A voice call shows as running until its last parts and its result are stored. If an editor selects
  **End call** in that time, the first reason stays the result.
- **Listen in** plays both sides of a running voice call, for editors and testers. It is off at
  first and turns off when the call ends or another caller is opened. A caller's background sound is
  part of what is heard. The sound comes from
  `WS /v1/console/caller-calls/{number}/audio` (`api/caller_audio.py`), which checks the origin, the
  session and the role before it looks for the call, and again every 5 seconds. A sign-out ends the
  sound; a role that is withdrawn counts from the next sign-in. Nothing is stored.
- Up to five people can listen to a call. A slow connection loses the oldest sound after a second, so
  listening never holds up the call. If another instance of the app holds the call, the page says
  that listening isn't possible. While someone listens, a screen reader doesn't announce the new
  messages.
- While a conversation runs, the page asks for new messages every 2 seconds. A screen reader
  announces the new ones politely. The conversation goes on without the page, and every editor can
  end it.
- "… is answering" names the agent that answers next, also right after a handover. A page that is
  served by another instance than the conversation names the last speaker.
- The panel names how the conversation ended, the version of the caller, the live version that ran,
  and the start. Only editors also see who started it; the server doesn't send the name to a tester's
  page. Without an earlier conversation it says so.
- When all test slots are in use or something fails, the page says so and offers to try again.
  Nothing is repeated by itself. An answer for a caller that is no longer open is dropped.

#### Run all callers

Two cards above the list run every text caller against the live version and show the latest result.
`components/caller_runs.py` draws them and `state/caller_runs.py` holds them; the [evaluation
module](architecture.md#evaluation-module) runs and scores the conversations and decides what passed.

- **Run** takes 1 to 10 conversations for each caller. Before the start it shows how many callers and
  conversations that is, the longest time it should take and how many voice callers are left out.
  The button is off with a reason when there is no text caller or more than 200 conversations.
- While a run goes on, the card shows how many conversations are done and the button says **Cancel
  run**, which asks first. What has finished stays. The run goes on without the page. A new visit or a
  reload closes a question that was left open.
- **Latest run** shows the last run that ended, also while a new one goes on: its number, the tested
  version, the time, how many conversations passed, and each judge with its pass rate and threshold.
  Errors, cancelled conversations and those without a verdict are counted beside it. Only
  conversations with a judge that can block a release are in "5 of 6 passed"; without any, the
  line is left out.
  "Started twice: " and the names of the calls follow when the connection of a simulated caller broke
  before the first word and the run [started the call once more](architecture.md#calls-in-a-run).
- The run says **Passed** or **Failed**, or **No verdict** when no conversation has a judge that can
  block a release. A cancelled or stopped run has neither. The card notes that the release gate is
  on the Quality page.
- Up to three failed conversations are shown with the judge's reason, of different callers first.
  Those that only an advisory judge failed come last and are marked **advisory**.
  Each opens its transcript with the result of every judge. Agents' answers are formatted as in the
  panel above.
- Each caller in the list shows how many of its conversations passed in that run, or "no verdict".
- The page reads the cards when it opens and after a caller is saved or archived. It asks again every
  5 seconds only while it knows of a run that goes on or is still scored, so a run that someone else
  starts shows after a reload.
- Testers read everything and see no controls. The server checks the role on each read, start and
  cancel. When something is refused or fails, the card says so and names the next step.

### Quality

`/quality` answers one question: does the draft, or else the live version, pass the release gate?
`components/quality.py` draws it and `state/quality.py` holds it. What it shares with the page of
simulated callers (progress, cancel, failed conversations and the transcript) is in
`components/run_view.py` and `state/run_view.py`. The [evaluation
module](architecture.md#evaluation-module) runs, scores and decides.

- With an own draft the page has the choice of [Run this case](#run-one-case): **Draft R14** or **Live
  R13**. It decides whose result the page shows and what the button runs. The page starts with the
  draft each time it opens. While a run goes on there is no choice.
- **Run all on Draft R14** runs every text case of the datasets for the quality gate and every text
  caller once, and then makes one [call](architecture.md#calls-in-a-run) with every voice caller. It
  keeps the text cases from mixed datasets and names datasets without any text cases in the dialog.
  Without an own draft the button names the live version. The dialog shows the number of
  conversations, about how long they take and which tools the live version doesn't allow. With
  nothing to run or more than 200 conversations it can't start. If the target or count changes after
  the dialog opens, nothing starts until the editor confirms the refreshed details.
- With voice callers the dialog also says how many calls there are and how many minutes they take at
  most. With more than 20 it says how many callers to switch off. It names every voice caller
  without a judge that can both block a release and score a call: such calls get no verdict, so the run
  can pass even if they fail. Judges that are only for text can't score a call, and neither can judges
  that need the tool calls of a conversation, because a call doesn't store them. Old callers with both
  channels are left out.
- With voice callers the dialog offers **Calls at the same time**: 1 or 2. The longest time of the calls
  and of the whole run follows the choice. Two calls take four of the five places of the runtime, so one
  is left for a person. It is 1 each time the dialog opens and counts for this run only. `CALLS_AT_ONCE`
  in `models/evaluation_runs.py` is the highest number.
- With voice callers the dialog offers **Record the calls** while calls
  [can be recorded](architecture.md#recording-a-simulated-call). It is off each time the dialog opens
  and counts for this run only. Its note says that the recordings are deleted after 30 days.
- **Cancel run** ends a call at once and written conversations after their current turn.
- A new visit or a reload closes the questions before a start and before a cancel, so none comes back with
  old numbers. While the page loads, the old question can still be seen for a moment. The button that
  asks for a run is off while the visit reads the numbers of now.
- A run on a draft uses a frozen copy. Later changes don't affect the run but make its result **out of
  date**, until the draft has the same content again. A new or discarded draft starts as **Not run**, and
  so does a run that was cancelled or stopped.
- A result gets out of date only when the content of the draft changes. After you add a simulated caller, a
  judge or a test case, or after a new version of the app, the last result still counts and doesn't say that
  something is missing. Run everything again before you rely on it.
- The banner says that the version **passes the gate** or **fails the gate**, with the pass rate, the
  number of judges below their threshold and the time. Only judges that can block a release count.
  Without such a judge there is no verdict and no pass rate, and its conversations are counted as
  "without a verdict", not as failed. Errors never count as passed.
- Below the numbers are the errors, the cancelled conversations and those without a verdict, and the calls
  that were [started twice](#run-all-callers). A second start doesn't change the verdict or a number.
  A run with calls also says how many it held at the same time. Runs from before the choice existed
  held one.
- A run with calls also has a **Response time**: from the end of the caller's turn until the agent is
  heard, and 95 % of the voice turns are faster. [Listening sounds](#judges) of either side don't count.
  A short text below it explains the number. The page says
  **Too few voice turns** with fewer than 20 that count and **Not measured** for a run that was scored
  before the number existed. [How it is calculated](architecture.md#response-time-and-the-last-runs).
- Below it, a run with calls shows the [time to the answer](#time-to-the-answer), which a quick remark
  doesn't end.
- The pass rate and the response time each have a small line of the last eight finished runs that
  have the number, once there are two. For a draft these are runs on published versions and on your own
  drafts, for the live version only runs on published versions.
- **Datasets** and **Simulated callers** show how many of their conversations passed and link to their
  pages.
- Three failed conversations are listed with the judge's reason and **Show all** lists the rest.
  Those that only an advisory judge failed come last and are marked **advisory**. They don't change
  the verdict and aren't compared with the live version. Each opens its transcript. A call has the
  mark **Voice**, and its transcript has the time of each part. Above it are the expected outcome of
  a test case and a link to its dataset, or a link to the simulated caller.
- **Recorded calls** lists every call of the shown run that has a recording, also those that no judge
  failed. A call opens its transcript with the player of Test Lab above it, from this list and from the
  failed conversations. A call without a recording says so in one sentence, as in
  [Try one call](#try-one-call). A cancelled run keeps the recordings of the calls that it held. Whoever
  sees the result can play them, so those of a run on a draft are only for its owner. Below the list, the
  person who started the run can [delete the recordings](#try-one-call) of all its calls. The results stay.
- Each failure of a draft has a label that [compares it with the live
  version](architecture.md#what-got-worse-in-a-draft), in this order:

  | Label | Meaning |
  | --- | --- |
  | **New in your draft** | The same judge passed this conversation on the live version |
  | **Not compared** | It wasn't in that run, had another version or got no clear result there |
  | **Also fails live** | The same judge failed it there too |

  The pass rate and the response time of the live version and the time of its run follow the draft's
  numbers. Next to the draft's own two numbers words say how much higher or lower they are and whether
  that is better or worse, or **No change** if both look the same. A live run without calls says
  **No calls** and isn't compared. If it held another number of calls at the same time, its response
  time names that number and isn't compared either. The pass rates still are. Without a
  finished run of the live version there are no labels, and one sentence says how to get them: choose
  the live version and run all once. The result of the live version itself is never compared.
- One run with callers or on this page can go on at a time. The page says when another one does.
- Only its owner sees a run on a draft and can cancel it. Everyone else learns only that a Quality run
  goes on. Testers read the result of the live version and see no controls.
- Without [drafts](configuration-guide.md#draft-storage) a live app offers only the live version. Without the
  [evaluation setting](configuration-guide.md#evaluation-storage) the page says that Quality isn't set up.

#### Time to the answer

A quick "One moment" ends the response time, although the caller still waits. So Quality also shows the
time to the answer: from the end of the caller's words to the first spoken word of the real answer.

```mermaid
flowchart LR
    A[The caller stops<br/>speaking] -->|First sound: 0.9 s| B["A remark:<br/>One moment"]
    B -->|the caller still waits| C[First word of<br/>the real answer]
    A -->|Answer: 8.4 s| C
```

In this turn the caller hears a remark after 0.9 seconds, so the first sound is 0.9 s. The answer
starts 8.4 seconds after the caller stopped, so the time to the answer is 8.4 s. Without a remark both
times are the same.

- **A conversation:** the dialog of a call and a tried call that has ended show **First sound** and
  **Answer**, each with the slowest time of the call. They can be from two turns, so the answer names its
  turn.
- **A run:** the block **Time to the answer** has one row for answers with a handover and one for those
  without. **Half within** and **90 % within** say within which time that share of the answers came. A
  group with fewer than 10 answers says **Too few answers**. Each group links to its slowest
  conversation.
- Turns without a time are counted below the rows, for example because the caller spoke again before
  the answer. So are the times that the runtime could only estimate.
- A call or a run from before the times were kept says **Not measured**, and so does a call in which no
  answer has a time. A run without calls has no block.

Below each value the page says how it differs from another run, for example "0.5 s slower" or "No change".
It compares the times as the page shows them, and a note names the other run:

| Shown run | Compared with |
|---|---|
| On the live version | The finished run before it on the same version |
| On your draft | The latest finished run on the live version |

If the two runs held a different number of calls at the same time, the page shows the time of each
with its number, for example "3.6 s with 1 call at a time", instead of a difference. That number
alone can change the times, so a difference would say nothing certain about the version.

If there is no such run, if it can't be read or if it has no times, the note says so. Runs on other people's
drafts are never used.

[Where the times come from](architecture.md#time-to-the-answer) and
[what the runtime reports](conversation-endpoints.md#turn-timing).

#### Limits for the time to the answer

A limit is the longest time within which half or 90 % of the answers may come. Until an editor changes
them, these suggestions apply:

| Answers | Half within | 90 % within |
|---|---|---|
| With a handover | 4 s | 6 s |
| Without a handover | 2.5 s | 4 s |

The block **Time to the answer** starts with one sentence:

| Sentence | Meaning |
|---|---|
| **Fast enough** | The run keeps its limits, or at least those that could be checked |
| **Too slow** | It missed the named limits. The link to the slowest conversation follows |
| **The limits weren't checked** | Both groups have fewer than 10 answers, or times of the run are missing |
| **No limits applied to this run** | It started before the limits existed |

A run keeps the limits with which it started, and the block names them. Later changes apply from the next
run. A measured time that would look the same as its limit has two decimals.

**Set limits** below the block opens the form, for editors only. Testers read the limits.

- Each limit is from 0.5 to 60 seconds with at most one decimal. The limit for 90 % can't be lower than the
  one for half of the answers. After a mistake nothing is saved, and the focus moves to the first field with
  a problem.
- If somebody else has changed the limits, the form says so, shows them and keeps what you entered.
  **Save** then replaces theirs. It never replaces limits that the form hasn't shown.
- **A missed limit blocks a release** is off at first, so a limit is only advice. When it's on, a run that
  misses a limit [doesn't pass](#quality). A limit that couldn't be checked never blocks, and the release
  then says that the limits weren't checked.
- Until the first handover of a call, the time of an answer without a handover can be too short, because
  the runtime can only estimate when the caller stopped speaking.

### Overview

The header names the live revision, says **Nothing is live yet** when nothing was published or no
community is enabled, or says that the revision can't be read. Neither Overview read starts until
the session allows the page. Testers get only the revision number and whether anything is live.
Editors also get what the [Release card](#release-card) shows.

The **Service health** card (`components/service_health.py`) shows the same answer as the Status
page as one row each for the conversation service, the text model and the voice model:

| State | Meaning |
|---|---|
| Healthy | It answers, and any recorded call succeeded within the last 72 hours |
| Idle | It answers, but the last call is at least 72 hours old |
| Last call failed | It answers, but the most recent call failed |
| Unreachable | It did not answer |
| Not checked | The conversation service is unreachable, so the model was not asked |

This card never refreshes by itself. **Refresh** runs one new check; a failure
clears the rows and offers **Retry**. The header and the cards load separately, so one can fail
without the others.

The **Live now** card (`components/live_now.py`) shows how many conversations are running, how
many are voice and text, and the three that have run longest. Tests count too. It refreshes
every 5 seconds while the browser tab is visible and once when the tab becomes visible again;
the elapsed times keep counting in the browser. All browsers share one result per management
process (`LiveNowServices` in `state/live_now.py`), which reads the conversation service at most
once every 5 seconds. See [what the browser receives](security.md#threats-and-controls).
**Open conversations** opens the Conversations page, whatever state the card is in.

| State | What the card shows |
|---|---|
| Loading | **Loading**, for at most 10 seconds |
| Running | The counts and rows, with the time of the last update. They stay for up to 30 seconds while refreshes fail |
| Nothing running | 0 and **No conversations right now.** |
| Unavailable | **Live data unavailable** with **Retry**: the first read failed, or the last values are older than 30 seconds |
| Records off | No card: see [Without conversation records](#without-conversation-records) |

While conversations are running, the **Overview** link in the sidebar shows the same number on
every page, for example "3 live", also in its accessible name ("Overview, 3 live"). On other
pages it refreshes every 30 seconds and keeps its last value for up to 40 seconds. It
takes the place of any other badge on that link, and disappears when nothing is running or the
number isn't available.

A row says **Unknown agent** or **Unknown community** when the published configuration no longer
has it, and **Default** when the conversation has no community. If the names can't be read, the
refresh counts as failed.

The **Conversations** and **Resolved by agents** cards (`components/overview_kpis.py`) follow the
time range in the header. `OverviewKpiState.range` holds the choice for the browser tab, and later
cards read it there. The days are UTC days, whatever time zone a person chooses, and **Voice and
text** says so. Its clock times follow the [chosen zone](#header-sidebar-and-account-menu).

| Range | Period | Compared with | One point of the line |
|---|---|---|---|
| 1 h | The last 60 minutes | The 60 minutes before | 5 minutes |
| 24 h | Today since 00:00 UTC | Yesterday up to the same time | 1 hour |
| 7 days | Today and the six days before | The same stretch one week earlier | 1 day |

- **Resolved by agents** is the share of ended conversations whose recorded outcome is Resolved.
  Running conversations don't count. The outcome isn't proof that the caller's goal was met.
- Every console test counts, because all conversations are console tests today.
- `services/overview_kpis.py` checks the editor or tester role on each read and checks it again if
  the caller waited for a shared result. Results are kept for 60 seconds and shared between users.
  Only counts, shares and the line reach the browser. Just after midnight UTC, **Conversations today**
  can therefore show the day before for up to a minute.
- An open, visible page refreshes the cards every 60 seconds. A hidden page waits until it is
  visible again.
- A failed or incomplete read shows **Metrics unavailable** with **Retry**, never zero. Where
  records are switched off, the cards [give way to one](#without-conversation-records).
- The 7-day comparison needs conversation records that are kept for at least 14 days. A shorter
  retention understates the earlier figures without a warning.

**Voice and text** and **Where calls go** (`components/overview_traffic.py`) show the same period
and refresh together with the two cards above:

- **Voice and text** stacks text on top of voice, one point per interval of the table above, and
  marks the first highest one. A conversation counts once, when it started. **Show data** lists
  every point. With one interval only, for example shortly after midnight, the card gives the
  numbers in words.
- **Where calls go** lists the four communities with the most conversations, then **Other
  communities** and **Ended at routing**. A conversation counts for the first community it was
  handed to, also while it is running. **Ended at routing** counts the conversations in which the
  Routing agent said goodbye itself. A conversation that was handed back and then ended at routing
  counts in both rows. The shares are rounded so that they add up to 100%.
- A community that the published revision no longer has counts under **Other communities**. A
  renamed one shows its current name.
- `services/overview_traffic.py` uses the totals that `OverviewKpis` has read, so the cards add no
  read of conversations. It looks up the published names on the server and checks the role before
  and after the lookup. `state/overview_traffic.py` checks it once more before it shows a result.
  Only counts, shares and community names reach the browser.
- When loads overlap, only the newest one may write, in all these cards. If a refresh takes the
  chart away while **Show data** has the focus, the focus moves to the card.
- If the totals can't be read, the cards show **Traffic data unavailable** and **Routing data
  unavailable** with **Retry**. If only the names can't be read, the chart stays.

**Audible latency, p95** (`components/audible_latency.py`) shows how long callers wait from the end
of their sentence to the first audio of the answer. It uses the same range and the same read:

- It covers all timed voice turns of the conversations that started in the period. The runtime
  calculates the percentiles for the whole period; the console never averages them.
- p50, p95 and p99 are compared with the target of 2.0 seconds, `VOICE_ANSWER_TARGET_SECONDS` in
  `targets.py`. Only a longer wait is marked, by color and with "above target". The same target
  marks **Audible p95** on [Conversations](#conversations).
- The card needs at least 20 voice turns, and p99 at least 100. With fewer turns, a percentile is
  little more than the slowest single answer. The change needs 20 voice turns in the earlier period
  too; otherwise the card says **No earlier data**.
- The values are at most 10 percent off between 0.1 and 60 seconds. They describe the measured
  calls and don't prove any capacity.
- `services/audible_latency.py` judges and rounds the values on the server. The number of voice
  turns stays there.
- If the read fails, or the runtime sends no waiting times, the card shows **Latency data
  unavailable** with **Retry**. In the second case the other cards keep their figures.

#### Without conversation records

Where the runtime has no record store, it answers `records_off` instead of `records_unavailable`.
One card, **Conversation figures aren't set up here**, then takes the place of Live now, the two
figures, Voice and text, Where calls go and Audible latency, without **Retry**. The time range is
hidden too. Service health, Release and Needs attention stay as they are.

- One such answer to the live read or the figures is enough, and no earlier value is kept. The
  refreshes go on, so the cards return within about a minute after records are switched on.
- The page announces the change once. If the focus was on a part that goes away, it moves to the
  page.
- Records that are on but can't be read still show the errors with **Retry**. So does a console
  without a connection to the runtime.

#### Release card

The **Release** card (`components/release_attention.py`) shows what is live and how far the user's
own draft is. The server decides which parts a person gets:

| Part | Editor | Tester |
|---|---|---|
| Live revision, for example **R13 live**, or **Nothing live** | Yes | Yes |
| Own draft: its next number, the number of changes and the check result, or **You have no draft.** | Yes, when each person has their own draft | No |
| How many colleagues have a draft, without names | Yes, when each person has their own draft | No |
| Button | **Review release** opens the own draft on Releases, otherwise **Open Releases** | None |

The check result uses the words of Releases: **Passed**, "2 warnings", "2 problems" or
**Update your draft first**. A draft without changes counts as no draft.

`OverviewState` reads the live revision once for the header and the card, and the drafts at the
same time. Each part appears as soon as it is there. If one read fails, the card says **Live
revision can't be read** or **Your draft can't be read** with **Retry**, and keeps the other part.
A visible page reads both again every 60 seconds, without an announcement. The role is checked
before and after each read, and logs contain no names or content.

#### Needs attention card

The **Needs attention** card (same module) lists what the user can act on, in this order:

| Item | When | Button |
|---|---|---|
| "2 communities can't be reached", with up to three names | In the own draft, or in the live revision without one | **Fix** opens Agent Studio |
| "The live version fails the gate", "Your draft fails the gate" or one line for both | Quality says so for the newest run of this content; only with the evaluation setting | **Open** opens Quality |
| No voice call | The last voice call is at least 72 hours old, or there was none | **Test** opens the Test Lab |

- The server leaves out an item whose page the user may not open and doesn't count it. The Test Lab
  is open only to people who are both tester and editor, so only they see the voice call item.
  When the status read returns, the server checks that the user can still open the Test Lab before
  adding the voice item. Losing that access doesn't stop the Status page or Service health from
  showing the status the user is still allowed to read.
- The checks run apart from each other. If one fails or takes longer than two seconds, the others
  still show and the card says **Some checks are unavailable.** with **Retry**. A late answer still
  appears, and the note goes away. If every check fails, the card says **Checks unavailable**.
- Nothing is read twice: the first item and the draft in the second use the answers of the Release
  card, and the third the status of Service health. Only the result of the live version is a read of
  its own, which ends after 5 seconds. If one of the two results can't be read, a failure of the
  other one still shows. The 60-second refresh reads no status.
- **To add an item**, write a function in `services/attention.py` that returns an item or nothing,
  and add its rule to `RULES` at its place in the order. The rule names the page that the user must
  be allowed to open.

Overview leaves out the service hosts, the check time of a model that answers and the last success
of an unreachable conversation service. Editors find these details in the Service section of
[Channels](#channels-page); testers see the states and the last calls here.

### Conversations

Editors and testers look back at running and past conversations, newest first, 50 rows at a time
up to 1,000. The page shows events, timings and outcomes, and to editors a short
summary. It never shows the words of a conversation, tool arguments or
results, or who called. Times are in the
[chosen zone](#header-sidebar-and-account-menu), which the heading of the first column names.

- **Search** offers agents and tools of the published revision; pick one to filter by it. A
  complete conversation id is searched at once in the last 30 days, without the other filters.
- **Filters** combine: channel, outcome, community, revision and time (the last 24 hours at first).
  Communities come from the published revision. The outcome doesn't offer "Running". The filters
  stay while you move between pages in the same browser tab.
- **Clear filters** shows the last 30 days.
- **Path** shows the last two agents. Welcome and Goodbye appear only when nobody else took part.
  All agents are in the tooltip and for a screen reader. Names come from the revision that the
  conversation started with; a name that can't be found shows as "Unknown agent". A conversation
  with a draft shows the names of the live version, and "Agent of a draft" for an agent that the
  live version doesn't have.
- **Audible p95** is how long the caller waited at most in 95 percent of the timed voice turns of
  this conversation, from the end of the caller's speech to the first audio of the answer. It
  needs no minimum number of turns, and a running conversation shows its value so far. A value
  above the target of 2.0 seconds (`targets.py`) is colored and says "above target". The target is
  compared with the unrounded value, so 2.001 seconds shows as "2.0 s above target". Text
  conversations and those without a timed turn show "—".
- **A selected row** shows its timeline in the panel beside the table, or below it when the
  content is narrow. Select by click, or with the arrow keys and Enter; the focus stays in the
  table. Below its heading, the panel names the zone of its times, the start and the length; a
  running conversation has no length. It shows channel, p50, p95, interruptions and tool calls,
  then every handover, tool call, interruption and failed turn in order. A refused handover and a failed or
  denied tool call say so in words. It doesn't update by itself; select the row again to read it
  again. A selection survives new rows while its conversation is still listed. If a call went on by
  text, one more line in each of the two timelines opens the other entry.
- **Reason** says in at most five words why the person got in touch. Only editors have this column. It
  says "No summary" for a conversation without a summary.
- **Summary**: a card above the timeline says in up to five lines why the
  person got in touch, the result, the next step, a question that stayed open and the mood at the end.
  A line without a value is missing. A model writes the summary, so it can be wrong, and the card says
  so. "No summary" means that there is none: the conversation is running, had no content or is older than
  the feature, summaries are off, or the request failed. Only editors see the card. For a tester, the
  console doesn't ask the runtime for summaries, and it checks the role before and after each read.
- **Copy id** copies the id of the selected conversation, for example for a bug report. If the
  browser refuses, the page shows the id so that it can be copied by hand.
- **Turn into test case** opens the same dialog as **Save to dataset** in
  [Test Lab](configuration-guide.md#test-lab-conversation-console-v2). It is offered only to editors
  while the evaluation setting is present. The dialog shows the agents, tools and outcome of the
  selected conversation and names its last agent, all from the record that the panel has loaded. The
  words weren't stored in the record, so the editor writes what the caller says.
- **The number** counts every match, not only the rows shown. "At least" and a notice appear when
  the runtime reports that a result may be incomplete. The notice also appears when no rows were
  found; the page then says "No matching conversations found".
- **Retry** starts a new period, up to now. If only **Show 50 more** fails, the rows stay and
  the button tries again for the same period.
- "No conversations yet" appears only when the last 30 days hold none.
- **Conversations aren't set up here** appears alone, without filters, export, insights or
  **Retry**, when the runtime answers `records_off` because it has no record store. The page asks
  again when it is opened or reloaded. Records that can't be read still show an error with **Retry**.
- **One longer read per person:** the rows with their number, or the next 50 rows, are one read. A newer
  one ends the older one of the same person, also in another tab, so that one person can't keep the
  records from others. The older tab then shows the message of a failed read with its button and
  doesn't repeat it by itself. The Overview, a selected conversation and an export don't count. Each
  console server counts for itself.

The **Insights** card above the filters shows at most three findings from the last seven days, for
example "Interruptions on Billing Desk up 12% since R13". Two fixed rules calculate them from the
stored records. No model reads a conversation, and a finding holds only names and numbers:

| Rule | A finding says | Limit | Leads to |
|------|----------------|-------|----------|
| Interruptions | Callers interrupt an agent more often per voice conversation on the live revision than on the revision published before it, in its seven days before the live revision was published | At least 10 % more, with at least 50 voice conversations of this agent on each side | **Show conversations** sets the list to the agent's community (or the agent, if it has none), the live revision and the last seven days |
| Moves | Conversations that Routing sent to one community and that then moved on to another one | At least 5 conversations | **Open Routing** opens Studio with the Routing agent, for users who can open Studio |

- The findings with the largest effect come first: the interruptions of this week beyond those
  expected at the rate before, or the number of conversations that moved.
- An interruption counts for the agent that had the conversation at that moment, by the applied
  handovers in the record.
- Left out are drafts, incomplete records and, as soon as the compared period has a real
  conversation, all test conversations. Interruptions also leave out conversations that used more
  than one revision, an agent that nobody interrupted before, and an agent that is not on the live
  revision. Without a revision before, or without its records, there is no finding about
  interruptions.
- **Show conversations** lists all matching conversations, also text and test conversations, so
  their number can differ from the one the rule used.
- The server calculates the findings when someone opens the page, at most once an hour for the same
  live revision, and shares them. The first visitor in an hour can wait a little over two minutes
  for the card; the list doesn't wait. A restart forgets them.
- Each rule has 60 seconds to read its records, 100 at a time with a pause after each page. A rule
  that needs longer is skipped; it never judges a part of the records. The other rule still counts.
- "Nothing unusual in this week's conversations." appears only when both rules ran. "Insights
  unavailable" with **Retry** appears when the records can't be read, when a page of them says that
  matches may be missing (`potentiallyIncomplete`), or when a rule was skipped and the other one
  found nothing. Findings from possibly incomplete records are neither shown nor kept.

The limits are constants at the top of `services/conversation_insights.py`, which reads the records,
applies both rules and checks the role for every request. `state/conversation_insights.py` gives the
browser the sentences and, for **Open Routing**, the id of the Routing agent, but no other id.

**Export events** at the right of the header is for editors. It saves every conversation that
matches the filters, not only the rows shown, as one JSON Lines file:

- The first line holds the export time, the environment, the filters, the count and whether
  conversations may be missing. Each further line is one conversation as the runtime returns it, with
  the names of its agents and communities. It never holds the words of a conversation, tool arguments
  or results, or who called. If a conversation has a [summary](#conversations), the line holds
  it too, and a name can be in it.
- It also holds what the page doesn't show: the origin, the end reason, the codes of failed turns, the
  action names of tools, and the ids of agents, communities, tools and revisions. The id of a text
  conversation is also the id of its stored transcript; an editor can't open the transcript with it.
- A conversation that tested a draft reads "Unknown agent" and "Unknown community".
- An export holds at most 1,000 conversations and 10 MB. With more, nothing is saved and the page says
  "Too much for one export. Narrow the filters." The button is disabled while the rows load, without
  rows and while an id is searched.
- "Export ready: 128 conversations" confirms the file. "Some may be missing." follows when the
  runtime reports that the result may be incomplete.
- There is a whole file or none. If a read or the audit record fails, or the export takes longer than
  60 seconds, the page says "Export failed" with **Retry**. Each server runs one export at a time,
  and the wait for another one counts. Both limits cover reading and recording, not sending. Leaving
  the page or losing the role ends the export.
- The file reaches the browser over the page's own connection. Typical files are about 2 MB, the
  largest about 10 MB. On a slow connection the largest may not arrive although the export is
  recorded; narrow the filters and export again.
- The audit record `conversations.export` names the editor, the time, the names of the filters used and
  the count. It stays as long as `configuration_audit_ttl` of the environment says. Paging through the
  list by hand writes no audit record.
- The console keeps no copy. Its access rules and retention don't cover the saved file, so treat it as
  sensitive and delete it when it is no longer needed. See [security](security.md).

`state/conversation_export.py` reads, records and sends the file, and checks the role at the start,
after every page and before the file is sent.

`state/conversations.py` reads the conversation records and the agents' names on the server and
checks the role on every read, for the rows and the selected conversation again right before they
are shown;
`pages/conversations.py` shows them, with **Audible p95** from `components/audible_column.py` and
`services/audible_latency.py`. `state/conversation_panel.py` reads the last selected row and drops a
late answer, `state/conversation_timeline.py` turns its record into entries, and
`components/conversation_panel.py` draws them. The browser gets only what the panel shows. The page
adds no HTTP endpoint.
See also [who may see what](security.md).

### Activation

The checked-in `int` environment selects Console v2 since 2026-12-28, by decision of the maintainer
and for the maintainer's own tests with made-up data. It takes effect with the next deployment. The
independent reviews in [#297](https://github.com/PerfectThymeTech/allegro/issues/297) and
[#299](https://github.com/PerfectThymeTech/allegro/issues/299) are still open. Every other
environment stays on the legacy console. Activation requires the environment owner's authorization
and a matching [selector, display settings and fingerprint](environments.md#console-v2-display-settings).
Track the serving revision and the shell owner's visual checks in the
[rollout handoff](https://github.com/PerfectThymeTech/allegro/issues/297).

### Personal draft controls

In the [disposable editor host](configuration-guide.md#personal-drafts-in-the-disposable-host)
and in a live console with [drafts](configuration-guide.md#draft-storage) on, a nonempty saved draft
fills both header slots. **Draft R14 · 4 changes**
means the next possible revision, not a reservation. Either the pill or
**Review and publish** opens your draft on **Releases**. With unsaved edits on an
editing page you stay there and are told to save or reload them. Narrow layouts shorten the text
but keep the full accessible names. Only a registered Releases link gets the
badge. Refresh on load and edits, not by polling.

On the editing pages, a list identifies each changed target, change, author and time.
Markers include text, not just color.

### Ready to publish?

The card appears on **Releases** beside the review of your own open draft, and below it
when the window is 1400 px wide or less. A colleague's draft and a published revision
don't have it. It checks the draft when you open it, after each change on the page, on
**Refresh**, and after a refused or unknown publish. A new check clears an earlier
confirmation. From top to bottom it shows:

- **Result:** passed, or the number of problems or warnings.
- **Problems** stop publishing. Each names the agent, community, tool or setting and says
  what to fix, never an internal rule or the refused text. `services/issue_wording.py` is
  the only place that turns a validation issue (`path` and `rule_id`) into a sentence. A
  rule without its own sentence gets a general one that still names the item. Refused
  discards, loads and updates use the same sentences. For loads and updates the server adds the
  names from the configuration that it refused; without a usable name the sentence is general.
- **Warnings** don't stop publishing: an unreachable community, an item that a
  colleague's draft changes too, or a failed look at other drafts.
- **Checked:** every community has a routing description, only reviewed tools are used,
  and every community can be reached. A check that doesn't hold isn't listed.
- **Update draft** when live moved on. Changes to other items merge by themselves; choose
  **Use mine** or **Use live** for each conflict.
- A checkbox to confirm changed voice instructions or platform rules.
- **Approval:** whether this environment needs one and, if it does, the state with name, time and
  reason, and **Request review**. See [Approval](#approval).
- **Quality** (only with the evaluation setting; the step "Quality" of the draft points here): what
  the Quality page says about exactly this
  draft, with "178 of 180 conversations" for passed and failed and a link to Quality. Where the
  environment requires a passed result, anything else is the reason next to the button, after the
  approval; elsewhere it's a warning. See
  [Quality Result before Publishing](configuration-guide.md#quality-result-before-publishing).
- **Release note** (optional, up to 1,000 characters) with its count. It stays while the page
  is open, also after a refusal, a conflict or an unknown result. It isn't saved in the draft.
  The revision's details show the whole note as plain text.
- **Publish R14**, with the first reason next to it when it can't be used.

The card is only a preview. The server checks the role, both versions and the content
again when it publishes. After a publish the page selects the published revision and says
that new conversations use it and running ones keep the previous one, or which later
revision is live already. If the draft or live changed in between, nothing is published and
the card checks again. If the result isn't known, the page reads how the draft ended and what
is live, names both revisions and never sends the publish again by itself.

The check and **Publish** name the draft that the page shows, by its ID and version, so a draft
from another tab is never checked or published in its place. If the shown draft changed, the page
loads it, says so and checks it once more; the note stays. If it ended, the page says how, and a
new draft appears in the list but isn't opened. A note is never sent with another draft. The
Overview names no draft and gets the check of your open one.

The events are in `state/release_card.py`, the card in `components/release_card.py`.

### Approval

Where [approval is required](configuration-guide.md#approval-before-publishing), **Publish** stays
disabled until another person has approved exactly this draft. The
[diagram](configuration-guide.md#personal-drafts-in-the-disposable-host) shows the whole flow.

- **Owner:** **Request review** works for a draft without errors that is based on live. Otherwise
  the reason is below the button. Any change, also **Update draft**, ends an open request or an
  approval, and the section says why. A rejection stays visible until the owner asks again.
- **Approver:** a colleague's draft with an open request has an **Approval** card with **Approve**
  and **Reject**. The dialog takes an optional reason of up to 500 characters and keeps it if the
  server refuses it. An own draft never has these buttons, and the server refuses them too.
- **Other editors** see the state and the reason, but no buttons.

If two approvers act at once, the first counts and the other one sees that result. After an unclear
answer the page reads the draft again and never sends the decision a second time. Another person's
open page shows a new state after **Refresh**.

The rules are in `services/release_approval.py`, the events in `state/release_approval.py`, the
owner's section in `components/approval_section.py` and the approver's card in
`components/approval_card.py`.

### Draft review

Where drafts are on, two read-only endpoints serve the Releases page. Without them the paths don't
exist. The
[contract](../specs/154-release-draft-review/contracts/draft-review.md) has the full answers.

| Endpoint | Answer |
| --- | --- |
| `GET /draft/v1/drafts` | One row for each open draft of the host: your own first, then other editors', newest first |
| `GET /draft/v1/drafts/{id}` | One draft: its changed items compared with live now, whether live moved on, overlaps, and its newest history entries (20 by default; `?history=N` requests 20–1000) |

Each changed item is one change, even if several of its fields differ; a line
names each field. If live moved on, the preview preserves fields changed only in
live and shows the draft's value where both changed the same field. A draft that
isn't open answers only `published`, `discarded` or `gone`, and a published one also
the number of its revision if that can be read. Reading never writes,
so an expired draft is left for its author's next request or for storage expiry
to remove. Neither answer contains a version:
only `GET /draft/v1` gives an author what they need to change their own draft.

On **Releases**, **My draft** sits above the revisions, followed by other editors'
drafts, and the live revision stays selected until you choose a draft. The **Drafts**
section says **Loading drafts** while it reads and **No drafts** if none are saved. A colleague's
draft names its author and is read-only: the page offers no action for it and the
server accepts none. The draft's card replaces the revision card and shows:

- Five steps: Changes, Validation, Quality, Approval and Publish. The page has no
  result for Quality and Approval and says so. For your own draft, Validation and
  Publish point to [Ready to publish?](#ready-to-publish).
- The changes, the lines of the selected change, and what was done to the draft and when.
  **Show more** reloads the newest entries, expanding the list by 20 up to 1000.
  An item that another draft also changes says so in its row, without a name.
- A notice when live moved on, or when the check for other drafts failed.
  When these notices change after **Refresh**, screen readers announce them.

Discarding asks for confirmation and uses the version that was read before the
changes on screen. If the draft or live changed since then, nothing is discarded
and the card shows the draft as it is now. Save or reload unsaved edits on the
editing pages first. After you discard the whole draft or its last change, the live
revision is selected and its card says that the draft was discarded. The revision list
is read again first; if that fails, the draft's card says so and offers **Retry**, and
no revision is selected until the list was read. When the draft
was published or discarded elsewhere, the card says which and offers the live
revision. **Refresh** reads the draft again; the page doesn't poll. If drafts can't
be read, including when a draft or history scan exceeds its limit, retry the
failed read. The revision list still works.

An earlier revision's card has **Load into my draft**. It puts that revision's content
into your draft and opens the draft; live stays unchanged. If publishing refreshes the
list while an earlier revision stays open, you can still load it from its card.
If you have a draft, the page
asks before replacing it, with the version read before the question, so a draft or live
revision that changes meanwhile is never overwritten. When nothing was loaded, the
revision's card says why and names the item, unless its name was refused.

`releases_content(personal=True)` adds all of this, and only `draft_page()` in
`state/drafts.py` sets it. Other hosts render the page without drafts.

## Components

Import display factories from `management_app.components`. The page owns the data, permissions,
selection and event handlers. Components render supplied values and children; they do not fetch
data or persist state. Pass untrusted strings as text, never as markup. For shared buttons, chips,
inputs and feedback, see [Actions and form controls](#actions-and-form-controls).

- Use `page_container` (or its flush variant) and one `page_header` (`h1`, regular or compact).
  Keep inline items and actions outside the heading. A `card` takes body children and optional
  icon tile, title (`h2`), subtext and right-hand action. At 1180 px and below `card_grid`
  reduces four columns to two and other multi-column layouts to one; at 768 px and below
  every layout has one column.
- `kpi_card` accepts a sparkline child. In `KpiDelta` specify direction and judgement separately:
  decreasing latency can mean “down 0.2 s, better”. The card shows the judgement as text, so
  it stays readable without colour. A `neutral` judgement adds no such text, and without a
  direction the amount is plain text, such as “No change”. All four values can be state
  variables. A `line` spans the card below the change. Use `large_number`, `section_label` and `separator` for
  standalone values, labels and rules.
- `tile_group` wraps persona, estimate, key-value and metric tiles. Pair a `meter` with its
  visible value or missing-data text. Its segments and optional target are decorative.
- `row_group` is a list. Use `list_row` for information and an optional right slot, `check_row`
  for a named status, and `selectable_row` for a separately tabbable button with `aria-pressed`.
  It takes an icon name or your own mark, such as a number. Set `auto_focus` on a row that the
  user just asked for.
  Use `new_row` for creation. Do not nest actions inside buttons. `facts` is a definition list;
  values can include chips and Copy buttons.
- Show a comparison with `change_row` (one selectable change with its kind and line counts) and
  `line_comparison` (numbered lines). Added and removed lines have a sign and spoken text, not
  only a colour.
- Use `icon` and `icon_tile` with design names, not supplied SVG or URLs. Icons are decorative:
  name the containing control when it has no text. Use `fallback_icon` only for missing drawings.

### Tables and selection

Give `data_table` a name, `TableColumn` headers and `TableRow` values in column order. Mark
numeric columns for end alignment and allow wrapping where needed. Wide tables scroll locally.
The scroll area is a region named "<name> data" and a tab stop, so the left and right arrow keys
reach every column.
Without `on_select` this is a native table; the empty message spans all columns.

With `on_select` it is a single-select grid. Supply stable, unique row keys, no interactive
cells, and the selected key. The owner updates selection on activation and clears it if that
row disappears. Focus stays in the browser, independent of selection.

A screen reader hears once that the row a person chose is selected, also when the focus has moved on
by then. A deselection, or a row that the page marks by itself, isn't announced.

| Key | Result |
| --- | --- |
| Tab or Shift+Tab | Stop at the scroll area, then at the selected row or the first row. |
| Up / Down / Home / End | Move focus without wrapping or selecting. |
| Enter / Space | Request selection once by key, like a row click. The selected row exposes `aria-selected`. |

### Time and events

Pass an offset-bearing ISO instant to `time_display`. The initial `–` stays for missing or
invalid values. After hydration it uses the [chosen zone](#header-sidebar-and-account-menu), by
default the browser's, and 24-hour time. The modes are `minute` or `second`, short `date` (year
only outside the current year), `datetime` (for example `11 Nov, 11:00`), `recent` (the time
today, otherwise the date) and short `zone` (otherwise the UTC offset at that instant). Status
uses `stamp` for every timestamp, for example `11 Nov, 11:00:00 CET`.

A v2 page shows an absolute time only through this module:

- The server sends the moment in UTC, never a finished local text, and doesn't know the zone. For
  a time inside a sentence, pass a `Moment` (`services/area_points.py`) to `moment_text`.
- The page names the zone. Put `zone_name` before several times, for example "Times in
  Europe/Stockholm": a label such as CET would be wrong for times on the other side of a clock
  change. A single time can have the short `zone` after it.
- Copied and exported values stay in UTC.

`tests/unit/test_time_source.py` searches the sources for times formatted in another way and for
copy functions, and names each exception. Supply `timeline` events in reading order; mark elapsed labels such
as `+3:12` as relative so they are not converted. `audit_log` names a list of timed sentences.

### Data areas

Inside the session gate, use `components.frame.page_content` with `loading`, `error`, `on_retry`
and `content`. Content stays mounted. Each area has its own 1-second delay; `card_sized=True`
uses the smaller indicator. The owner clears stale errors on retry and maps failures to reviewed
plain text, never exception details, identifiers or response bodies. Use `empty_state` for a
successful empty result (optionally with an action) and `inline_notice` for persistent information,
warnings or danger, not a live failure alert.

```mermaid
flowchart LR
    Load[Owner starts load] --> Pending[Pending without indicator]
    Pending -->|Still pending at 1 s| Loading[Loading status]
    Pending -->|Early result cancels timer| Result{Outcome}
    Loading --> Result
    Result -->|Success| Data[Content or empty state]
    Result -->|Failure| Error[Safe alert with Retry]
    Error -->|Retry this area only| Load
```

### Charts

Import the following factories from `management_app.components`. The
[display gallery](testing.md#display-gallery) demonstrates them with synthetic data only.
Pass ordered lists, nonblank plain text and finite numbers (not booleans). Chart tones are
`voice`, `text`, `agent`, `tool`, `muted` and `warn`, not arbitrary CSS. Treat `ValueError`
as invalid data: show a safe error, not the input, a clamped value or fabricated samples.

| Factory | What the owner supplies and what the user reads |
| --- | --- |
| `sparkline` | Nonempty values, `tone` and a trend `summary`. Use `decorative=True` only when nearby text already gives the value and change. A constant trend is flat; one observation is a point. A state variable instead of values holds points that the server scaled to 0–100, and that line fills the width of its container. |
| `stacked_area`, `legend` | At least two time labels and two `(name, tone, counts)` series with one nonnegative integer per time. Supply `title`, `subtitle` and an image `summary` including the combined peak. The header legend takes the two `(name, tone)` pairs in lower/total line order (solid/dashed). The marker shows the first maximum sum unless `peak_index` selects another tied maximum. |
| `area_plot` | The same chart and table without the card, for values in page state. The server prepares them with `area` in `services/area_points.py`, which `stacked_area` uses too. Supply the `(name, tone)` pairs, `title` and the image `summary`, and place `legend` in the card. |
| `percentage_bars` | A group `name` and independent `Share(label, percent, tone, warning)` rows in 0–100. Give `warn` rows visible warning text. Shares are not renormalised. A state variable instead of rows holds `label`, `percent` and `muted`, which draws a row in the neutral tone. |
| `percentile_meters` | A group `name`, `(label, value)` pairs, a positive `target` and shared `unit`. The meter and marker use the same scale. Only values strictly above target say “above target”. A state variable instead of pairs holds rows with the finished `text`, the `percent` of the bar and `above`, and `marker` gives the position of the target; the server then judges and scales the values, and a row without one has `percent` 0. |
| `heatmap` | A table `name`, row labels, `(label, tone)` columns and a rectangular grid of nonnegative integer counts. Zero has a dashed outline and “No cases yet” as tooltip and accessible text. Rows and counts can both be state variables instead; that state then keeps the grid rectangular. |
| `confusion_matrix` | A table `name`, two judge rows and two people columns in matching outcome order, plus 2×2 counts. Diagonal cells say “agree”; other cells say “disagree”. |
| `waterfall` | Ordered `WaterfallStep(label, start, duration, tone, nested)` intervals, `total_label`, positive `elapsed` and `unit`. Intervals must fit within elapsed time. Overlaps and zero durations are valid; nested work is labelled and indented, not added to elapsed time. |
| `sequence_bar` | Consecutive `(label, duration, tone)` steps, `total_label` and `unit`. Durations are nonnegative with a positive sum. Dividers separate segments; the ordered legend retains zero steps. |
| `clip_waveform` | Up to 120 normalised peaks in [0, 1], duration text, `voice` or `text` tone and optional `compact=True`. Each peak draws one bar; no peaks means duration only. |
| `live_wave`, `typing_dots` | Explicit activity text. These indicators infer no state. The decorative shapes animate briefly with CSS only when motion is allowed. |

`stacked_area` and `legend` reject series names that match after trimming surrounding
whitespace. The legend and **Show data** table display valid names as supplied.

Keep **Show data** outside the chart image. Enter or Space toggles the named table with
every time, both counts and their sum. The chart refits intermediate ticks when the plot or
the labels change width, including after a time zone change. It never hides table rows.
Keep table headers and keyboard-scrollable regions intact. Page owners must verify their own
layout, data, keyboard and screen-reader experience, reduced motion and contrast in both
themes (4.5:1 text, 3:1 meaningful graphics against the painted background) before release.

The waveform neither extracts peaks nor plays audio. Only use synthetic peaks in fixtures
and public builds. Real peaks inherit the source audio's permissions, retention and deletion
rules. Audio owners must enforce those rules before rendering. Never store peaks separately
or include them in logs, telemetry, labels, errors or test reports, even on rejection.

## Design Tokens

The console has a dark and a light theme. Every colour, gradient, shadow, font, radius, spacing
and layout size is a named token in `management_app/theme.py`. `theme_css()` writes the tokens as
CSS custom properties into the stylesheet in the head of every route, the login page included.
Pages and components use `theme.var("<name>")`, which returns `var(--<name>)` and raises
`KeyError` for an unknown name. A unit test fails if any page or component file contains a literal
colour, so a theme switch restyles every page at once.

| Group | Tokens | Value |
|-------|--------|-------|
| Surfaces | `bg`, `nav-bg`, `top-bg`, `surface`, `surface-2`, `surface-3`, `glass`, `code-bg`, `glow`, `hover`, `active-bg`, `sel-bg`, `chip-bg` | per theme |
| Lines | `line`, `line-soft`, `line-strong` (decorative dividers); `control-line` (the border of inputs, selects and other controls) | per theme |
| Text | `fg`, `fg-2`, `fg-muted`, `fg-subtle`, `toast-bg`, `toast-fg` | per theme |
| Colour families | `voice`, `text`, `agent`, `tool`, `warn`, `danger`, `ok`, each with `-ink` for text and `-soft` for fills; most also have `-line` and `-ghost` | per theme |
| Focus and depth | `focus`, `shadow` | per theme |
| Graph and chat | `canvas-bg`, `grid-dot`, `grp-bg`, `grp-def`, `node-bg`, `node-shadow`, `node-line`, `edge`, `edge-soft`, `bubble`, `bubble-voice`, `bubble-text` | per theme |
| Gradients and effects | `tempo`, `btn`, `bot`, `avatar`, `mic`, `on-btn`, `glyph`, `glyph-2`, `scrim`, `dialog-shadow`, `btn-shadow`, `mark-shadow`, `seg-shadow`, `ping`, `pulse` | shared |
| Type | `font`, `font-d`, `mono`, `fs-10-5` to `fs-54`, `fw-400` to `fw-700`, `lh-body` | shared |
| Legacy type | `fs-legacy-16`, `fs-legacy-20`, `fw-legacy-500`, `fs-legacy-markdown-h1` to `fs-legacy-markdown-h3` | shared; preserve existing sizes and weights outside the design scale |
| Layout | `nav-w`, `nav-w-rail`, `top-h`, `r-5` to `r-14`, `r-pill`, `r-legacy-4` (existing 4 px corners), `sp-2` to `sp-24` | shared |
| Vertical spacing | `v-3` to `v-24` | shared; smaller in Compact |

The fonts are system fonts (Segoe UI Variable, then Segoe UI, Liberation Sans and Arial; Cascadia
Code for code), so no font file is downloaded. The page background is the `--glow` gradient over
`--bg`. Primary actions, such as the sign-in link and `.caller-button-primary`, use the `--btn`
gradient with white `--on-btn` text, which measures 5.2 to 5.7:1 on each gradient stop.

On v2 pages, use the `v-` tokens for vertical padding, margins and gaps, not a fixed number.
The `spacing` of Radix stacks and grids shrinks by itself.
In Comfortable, `v-10` is 10 px; `COMPACT_TOKENS` holds the smaller sizes for
`data-density="compact"`. The `sp-` tokens also set horizontal gaps and the 24 px minimum of
targets, so they never change with the density.

To add a token, put it in `GLOBAL_TOKENS` when both themes share it, or in both `dark` and `light`
of `THEME_TOKENS`. Register each text or graphic pair it forms in `TEXT_PAIRS` or `GRAPHIC_PAIRS`,
and use it through `theme.var()`.

Every text pair in `TEXT_PAIRS` meets WCAG 2.2 AA for normal text (4.5:1) and every graphic pair in
`GRAPHIC_PAIRS` the 3:1 non-text minimum, in both themes. Translucent tokens are blended over the
surface they sit on before measuring. Text on a graph node is measured on the node's fill
(`NODE_FILLS`), including a default agent's translucent fill over its default community's.
`tests/unit/test_theme.py` checks both lists. `line`,
`line-soft` and `line-strong` are decorative and never the only cue for a control, so they are not
graphic pairs. The design values that failed were changed, keeping their hue:

| Token | Dark | Light |
|-------|------|-------|
| `edge` | `#6876A5` | `#7A85A4` |
| `edge-soft` | `#6B769D` | `#7D859C` |
| `control-line` (new) | `#6B76A0` | `#7E859B` |
| `node-line` | `#6C7699` | `#7F8599` |
| `fg-subtle` | `#8894B8` | `#5D688C` |
| `warn`, `warn-ink` | design value | `#C96E06`, `#9F4908` |
| `ok`, `ok-ink` | design value | `#159946`, `#137136` |
| `voice-ink` | design value | `#0D6B85` |
| `agent-ink` | design value | `#047051` |

The theme uses the colour mode built into Reflex. A stored choice wins, then the operating
system's preference, then light. Reflex's script in the document head puts `light` or `dark` on
`<html>` before the first paint, so every view, including Login, **No access** and **Role
required**, paints in the right theme without a flash. Each theme sets `color-scheme`, so native
controls and scrollbars match it. Radix Themes uses `appearance="inherit"` and
`has_background=False`: its dialogs, selects and spinners follow the theme, and its root lets the
page glow show through.

```mermaid
flowchart TD
    Load[Page request: any route, including Login and No access] --> Head[Document head: token CSS and Reflex pre-paint script]
    Head --> Stored{"localStorage['theme']"}
    Stored -->|light or dark| Apply[Set the html class and color-scheme]
    Stored -->|system or missing| OS{"prefers-color-scheme: dark?"}
    Stored -->|unknown value| Media[No valid class: the token CSS follows the OS media query]
    OS -->|yes| Dark[dark]
    OS -->|no or no preference| Light[light]
    Dark --> Apply
    Light --> Apply
    Apply --> Paint[First paint in the resolved theme]
    Media --> Paint
    Paint --> Hydrate[React hydrates: Radix and the graph follow the same class]
    Hydrate --> Toggle[Theme button: switches in the browser only]
    Toggle -->|stores light or dark| Stored
    Toggle --> Apply
```

In both themes:

- Keyboard focus normally uses a 2 px `--focus` outline with a 2 px offset and a 6 px radius,
  graph nodes and edges included. Select options draw the ring inside the popup to avoid
  clipping. At rest each control keeps its own radius.
- Forced colours (Windows high contrast): focus outlines use `Highlight`, controls and graph node
  borders use `CanvasText`, and the current page and selected items get a `Highlight` outline.
  Graph nodes keep their solid or dashed borders and their selected border width.
- Reduced motion: with `prefers-reduced-motion: reduce`, no animation or transition runs, and a
  loading spinner shows as a still ring.

## Actions and form controls

Import the Console v2 factories from `management_app.components`. Mount
`shared_control_styles()` once on the page, including when a select or tooltip renders in a
portal. The frame already includes these styles for the Community and Agent, Settings and
Status pages, which use Retry. Dashboard and Test of the old console load only the rule that
hides text meant for screen readers (`SR_ONLY_CSS`): they use none of the shared controls, but
every page announces "Loading" while it waits for the session. The [fixture gallery](testing.md#shared-controls-gallery) demonstrates the controls;
existing pages adopt them in their own redesigns except for the shared data-area Retry button.

The page owner supplies names, unique field IDs, current values and handlers. Use `Choice`
with a stable key and visible label for each option. Pass an enabled key as the value, update
it in `on_change`, and give `tabs` one panel per key. Keep transient state local to the
mounted control or its owner. Changing theme should not reset an edit.

| Factory | Owner inputs and variants | Keyboard and focus |
|---|---|---|
| `button`, `icon_button` | Supply either `on_click` or a local `href` (a link). Use `default`, `primary`, `ghost` or `danger`, with optional `sm` or `wide` size. A toggle button can pass `pressed`; links cannot. Pass `element_id` to return focus to a button. Icon-only buttons take a name and icon, not `wide`. | Enter activates either; Space activates a button. Hover or focus shows the icon's name; Escape dismisses the tooltip. Disabled and busy actions skip Tab and reject activation. An action becoming busy keeps focus and width, shows a spinner and announces “Working”. |
| `segmented` | Name the group and supply choices, optionally with icons. | Tab to an enabled option. Enter or Space makes it the only pressed option. |
| `tabs` | Name the list and supply choices and panels. | Only the selected tab is a Tab stop. Left/Right wrap and select, skipping disabled tabs. Home/End select the first/last enabled tab. Tab enters its panel. |
| `switch` | Supply a boolean and optionally `show_state=True` for On/Off. | Space toggles the named switch without moving focus. |
| `slider` | Supply integer bounds, step, value, `unit` and `spoken_unit`. Choose `voice` or `ok` fill. Use `described_by` for a hint ID. | Focus preserves an off-step value. Arrows move to the next step in that direction, Page Up/Down to the tenth, Home/End to the bounds. Clicking the track also works without dragging. |
| `stepper` | Supply bounds, step, value and distinct `decrease` and `increase` names. | Enter or Space changes the value once. The new value is announced. At a limit, focus moves from the newly disabled button to the other button. |
| `select_trigger` | Supply a name, choices and selected key. A choice can specify `chip_variant` for the trigger. | Enter opens the list. Arrows skip disabled options. Enter commits and Escape cancels; both return focus to the trigger. |
| `field` with `text_input` or `textarea` | Pass an ID and label, optional chip, note, hint, byte limit and owner error. Inputs can have an icon. Textareas use `mono` or `prose` and grow to `max_height`, then scroll. | The label focuses its control. Hints, counts and errors describe it. Read-only text remains focusable; disabled text does not. |

Use text-bearing indicators, not clickable substitutes. `chip` supports `default`, `voice`,
`text`, `agent`, `tool`, `warn`, `danger`, `ok`, `draft` and `gating`, plus `sm` size.
Choose an icon or a dot; gating supplies its own shield. `count_badge` supports `default`,
`live`, `warn`, `ok` and `draft`. `status_dot` pairs a decorative default or live dot with
state text. `key_hint` displays a key sequence without registering a shortcut. None adds a
Tab stop. If a button or chip label does not fit, the full text wraps below the fixed-height
control. This visual copy adds neither a second announcement nor a keyboard stop.

### Edit and confirmation feedback

```mermaid
sequenceDiagram
    participant Editor
    participant Field
    participant Owner as Page owner
    participant Server
    participant Toast as Polite status region
    Editor->>Field: Type or paste
    Field->>Field: Count UTF-8 bytes and update inline feedback
    Field->>Owner: Relay complete value, edit ID and reset ID if subscribed
    Owner-->>Field: Acknowledge the same IDs or explicitly reset
    opt Product submission, never the gallery
        Owner->>Server: Submit through the existing action
        alt Rejected
            Server-->>Owner: Validation failure
            Owner-->>Field: Supply inline error
        else Accepted
            Server-->>Owner: Result
            Owner->>Owner: Show the lasting outcome
            Owner->>Toast: Confirm with a fresh result ID and plain text
        end
    end
```

`text_input`, `textarea`, `slider` and `stepper` keep edits local while the owner replies.
For asynchronous owners, bind `value`, `edit_id` and `reset_id` together (IDs start at zero).
Handle `on_change(value, edit_id, reset_id)` by echoing the same IDs with the value. Discard
older replies in the owner too: compare reset ID first, then edit ID. To replace a draft
deliberately, increment `reset_id` and supply the replacement with `edit_id=0` in one update,
even when resetting to an earlier edit. A synchronous setter can consume just the value;
it still needs a new reset ID to replace local edits.

`field(..., byte_limit=...)` counts locally; use `byte_counter` for a standalone count.
Warn at 90% rounded up (3,687 of 4,096 bytes). Exactly at the limit is valid. Keep excess
text and announce the overflow once, rearming at or below the limit. Recovery clears only
the length error. The owner clears a server error explicitly. The server remains authoritative:
neither a counter nor a disabled control validates or authorizes a submission. Never log field
contents or send them to telemetry.

Mount one `toast_region(result_id, message)` with reactive values and an initially empty
message. Confirm only results already visible elsewhere, never errors. Each displayed result
updates the polite region once without moving focus. A fresh ID distinguishes repeated text.
Only the newest result appears; there is no queue. Replacement cancels the old timer. Hover
pauses dismissal and leaving restarts the full 3.4 seconds without repeating the announcement.
If the fixed toast would cover keyboard focus, the control's scroll container moves just
enough to reveal the control and focus outline. Focus stays on the control.

**Shared assets.** Use design names such as `i-play`, `i-copy` and `i-shield` for controls.
The shared icon catalogue supplies their drawings. Only symbols missing from the catalogue
use the explicit Lucide fallback. The gallery uses shared cards and tiles for run setup,
conversation timing and agent editing. Display examples use the same chips and actions,
including Copy and Refresh. The small Retry button calls only its owning area's handler.

## Graph Conventions

Default and custom nodes differ in fill, border style, icon and label, so the difference never
depends on color alone. Every graph colour is a `var(--…)` token from `theme.NODE_STYLES` and the
graph state:

| Kind | Fill | Border | Icon | Label |
|------|------|--------|------|-------|
| Default community or pre-defined agent | `--grp-def` | dashed `--node-line` | lock | Default |
| Custom community or agent | `--node-bg` | solid `--node-line` | pencil | Custom |
| Entry agent | as its kind | as its kind | flag in `--agent-ink` | Entry |
| Community nothing routes to | as its kind | as its kind | badge with ⚠ in `--warn-ink` | Unreachable |
| Community without an enabled entry | as its kind | as its kind | badge with ⚠ in `--danger-ink` | Invalid |
| Disabled community or agent | as its kind | as its kind, fully opaque | as its kind | note "Disabled" |

Links between communities are 2 px `--edge` lines. Fixed links use `--edge-soft` with a dashed
stroke and the label "Fixed": at 3:1 the two colours are close, so a fixed link differs by its dash
and label, not by colour alone. Handovers are `--agent` lines, and every arrowhead takes its line's
colour. The canvas is `--canvas-bg` with a `--grid-dot` dot grid. The graph reads Reflex's
`ColorModeContext` and passes it to xyflow as `colorMode`, so on a theme switch the canvas, dots,
nodes, edges and controls redraw in the new theme without a reload.

```mermaid
flowchart LR
    subgraph Welcome[Welcome - Default]
        W[Welcome agent]
    end
    subgraph Routing[Routing - Default]
        R[Routing agent]
    end
    subgraph Goodbye[Goodbye - Default]
        G[Goodbye agent]
    end
    subgraph Billing[Custom community]
        E[Entry agent] --> H[Helper agent]
    end
    Welcome --> Routing
    Routing -->|routable| Billing
    Billing -. reachable from every community .-> Goodbye
```

Welcome always hands over to Routing, and Goodbye is reachable from every community; those links
are fixed. A link from Routing to a custom community makes it routable. Handovers join two agents
of the same custom community.

Node positions and collapsed communities are kept in this browser's local storage under
`caller-graph-view:<origin>:<user>`, at most 400 entries with the oldest removed first. They are
never sent to the server and are not part of a revision. A moved node keeps its place after the next
selection. The outline under the graph lists every
node in graph order and is the keyboard and screen-reader way to select one.

### Agent Studio canvas (v2)

`pages/studio.py` arranges the panels, rules and events of the legacy page around the canvas of
`components/studio.py`. Both canvases share the graph, the saved positions and the server-side
selection. The v2 cards replace the icons and labels above with this set, which the canvas legend
repeats:

| Item | Shown as |
|------|----------|
| Default, custom | Dashed border with a lock and "Default"; solid border |
| Unreachable, Invalid, Disabled | Icon and text on the community, icon on the agent card, and in the accessible name |
| Entry agent, voice addition, text addition, tools | Flag, filled "V", filled "T", bolt with the number of tools (including zero); no addition is a dashed "V" or "T" |
| Always, connection | Dashed line "always"; thick line "connection" |
| Routing, handover, to Goodbye | Thin line; dash-dot line; dotted line |

The Routing badge counts enabled, routable communities with a usable entry agent. A disabled
community with an unusable entry agent shows both **Invalid** and **Disabled** in the canvas;
this does not change publishing validation.

#### Views, zoom and position

`components/studio_view.py` holds how an editor looks at the canvas. It runs in the browser only: no
view setting reaches the server, a draft or a log.

The **View** control next to the title offers Structure (the default), Voice and Text. Voice and Text
fade the agents without that addition: the card loses its background and the name its weight, but the
name keeps a contrast of at least 4.5:1. Communities, lines and warnings don't change, and a selected
agent keeps its full marking. Every agent works in both channels, so a faded agent is not a
restriction. A polite live region announces each change once with the number of agents, including those
in collapsed communities.

The toolbar at the bottom left of the canvas offers Show outline, Zoom out, the zoom level, Zoom in
and Fit to screen. Each step changes the level by 10 percentage points between 20 and 200 percent. A
button at its limit is marked as disabled but keeps the focus. Fit to screen never goes above 100
percent and keeps every card clear of the toolbar and the minimap, measured where they are on the
page. A configuration that is too large for that even at 20 percent stays partly out of view. Esc in the outline closes it and returns the focus to its button.

These keys work while the focus is on the canvas, one of its cards or the toolbar. They do nothing in
a text field, elsewhere on the page, or together with Ctrl, Alt or Cmd:

| Key | Action |
|------|------|
| `+` | Zoom in by 10 percentage points |
| `-` | Zoom out by 10 percentage points |
| `0` | Go to 100 percent |
| `F` | Fit everything to the screen |

Nothing on the canvas needs dragging (WCAG 2.5.7). The inspector of an agent or a community has four
**Move** buttons: left, up, down and right. Each one moves the card by 24 px, one distance of the
grid, and saves its place like a drag. An agent stays inside the full size of its community, also of a
collapsed one, and a text beside the buttons says after every press whether the card moved or is at
the edge. The focus stays on the button. A choice in the outline moves its item into view at the same
zoom, also when the inspector then makes the canvas narrower; an agent of a collapsed community shows
its community. The tabs of the inspector add the same links as drawing a line.

Until the editor zooms or moves the canvas, everything fits again whenever the canvas changes its
size, for example when the outline opens. After that the zoom and the position stay.

View, zoom and position come back on the next visit in the same browser. They are one record in
`localStorage` for each address and user, with the key prefix `caller-studio-view:`, apart from the
card positions and their limit of 400 entries. Only the editor's own changes are saved. Damaged
values, or a position that shows no item any more, are ignored and everything fits; without storage
the page works like a first visit. A restored view is not announced.

The minimap at the bottom right shows the communities and the visible part. A dashed outline marks
an unreachable community, a dotted one an invalid community and a thick one the selected community
or the community of the selected agent. A click centers the canvas there and a drag moves it; both
keep the zoom. It is hidden from assistive technology and takes no focus, because the outline and
the cards do the same with the keyboard. On a canvas below 600 × 420 px it is hidden. The legend
scrolls in the height that the toolbar and the minimap leave, so none of the three covers another.

Whatever gets the keyboard focus on the canvas is visible. A card that shows nothing of itself, or a
button that isn't fully visible, moves to the middle, and the zoom stays. A card that shows at least
a part of itself stays where it is. If an opened legend leaves too little room, it closes.

#### Layout and focus

The page fills the window without scrolling. From 960 px the inspector stays beside the canvas;
below that it is a drawer that opens for a selection, and **Tools** in the studio bar opens the
dialog for tools and connections. The drawer takes
the focus and pauses interaction with the canvas and outline, while the studio bar remains
available. Esc or **Close inspector** returns focus to the control that opened the drawer. Every
group and card is focusable, and Enter or Space opens its settings.

`/studio?agent=<agentId>` opens Agent Studio with that agent selected and keeps unpublished
edits. An unknown agent selects nothing and shows "Item unavailable". The page removes the
parameter from the address once it has used it: a reconnect loads the page again, and a parameter
left there would undo a later selection. Cleanup leaves the query alone if it includes a
different agent value, even when the value just used is still present. A signed-out user lands
on the page without the selection.

The **Add** menu (`components/studio_menu.py`) offers Community, Agent, Handover, Community
connection and Routing link, each in a dialog that calls the editor action of the legacy form.
`StudioMenuState` closes the dialog only when the action changed the draft and otherwise shows the
message of the refused rule in it. An entry that can't be used now stays focusable and gives its
reason; activating it leaves the menu open. The limits come from the `ConfigurationGraph` model.
After a save, the new community or agent, the source of a handover or connection, or the community
linked from Routing is selected.

The **warnings bar** below the canvas (`components/studio_warnings.py`) has one line per kind of
problem in the unsaved changes, and is absent without problems. It uses the rules of
`services/graph_view.py` and the routing description that publishing requires:

| Line, in this order | Blocks publishing | Actions |
|------|------|------|
| A pre-defined agent is missing | Yes | None |
| Enabled communities without an enabled entry agent | Yes | **Open** selects the community |
| Communities without a routing description, disabled ones included | Yes | **Open** selects the community |
| Enabled communities that no caller can reach | No | **Add handover from Routing** makes them routable; **Disable** disables them |

A community without an enabled entry agent is also unreachable, but only its entry agent line names
it. A fix calls the editor actions of the legacy page for the named communities that still have the
problem, and changes only the draft. A separate, visually hidden live region repeats the lines for
screen readers. It stays in the page while the bar is empty and hidden, so that the first problem
can be announced too. When a fix removes its line, the focus moves to the first remaining action, or
to the canvas.

The Agent Studio link in the navigation shows the **number of affected communities**, also in its
accessible name; a community with several problems counts once. Every page, Agent Studio included, counts the
draft while it has unsaved changes, and otherwise the live revision. A saved
[personal draft](#personal-draft-controls) doesn't count, so the number can differ from the warnings
bar, which always shows the loaded draft. For editors, each visit reads the live revision once in the
background (`StudioCountState`); Agent Studio reads it after its own load and again when that
revision changes. A failed read only leaves out the number.

### Agent Studio inspector (v2)

Only the v2 shell uses `pages/studio_inspector/`; the legacy page keeps its form. The
[configuration guide](configuration-guide.md#inspector-console-v2) describes it for editors.

| Module | Holds |
|---|---|
| `__init__.py` | Header, tabs and bottom line for agents and communities |
| `instructions.py`, `handovers.py`, `tools.py`, `history.py` | One agent tab each, so that a tab can be replaced on its own |
| `prompt_review.py` | The AI review below the prompt field |
| `community.py` | The community tabs |
| `manage_tools.py` | The dialog with the unchanged Tools section of `pages/tools.py` |
| `state/inspector.py` | Open tabs, header text and labels |
| `state/agent_history.py` | The history rows of the selected agent |
| `state/agent_tools.py` | The tool rows of the selected agent and their edits |
| `services/agent_tools.py` | The state of a tool, by the rules that `CapabilityPolicy` applies to a call |

The controls call the actions of the configuration editor, and the rules stay in
`services/graph_view.py`. `services/handover_rows.py` decides which handovers an agent has, why, and
whether callers are offered them; the Handovers tab and the count in the header both use it. The
examples in `code/contracts/handover_vectors.py` compare its offered rows with the runtime's
`handover_rules.destinations`, so change both sides together. Routing's rows are compared by
community: the runtime also offers the other enabled agents of each one, which the tab says in one
sentence instead of listing them. The entry agent of the agent's own community is a fixed row,
**Entry agent of this community**, with the chip **Locked** and no button to remove it, unless an arrow
leads there already. Removing that arrow brings the fixed row back. `handovers.py` adds the controls:
it remembers removed handovers for the browser session, so that adding one again restores the same
draft. **Changed in draft** compares the item with the revision the editor
loaded. All tabs stay mounted, which keeps typed text when the tab changes.

**Prompt stack.** The Instructions tab lists the layers of `default_prompts.layers`, which `compose`
joins for publishing and which a contract test compares with the runtime. The page never puts the
text together itself. Shared layers come from the settings of the loaded revision, or of the saved
draft where personal drafts are on. A closed layer sends only its size to the browser, and typed
text is sent after 500 ms without typing or when the field loses the focus. The selected mode and the
open layer (`PromptStackState`) aren't stored. The total, the warning and the preview come from
`compose`, so they count what publishing checks. The preview text reaches the browser only while the
dialog is open.

**Review of the prompt.** `prompt_review.py` shows the button, the summary and the cards below the
prompt field. `PromptReviewState` holds one review with its agent and the identity of the draft, so it
survives a save but not a load, and another agent doesn't show it. The event runs in the background.
Each click gets a number, and a late answer with an older number is dropped. Leaving the page cancels
the review and forgets it. The [flow](architecture.md#evaluation-module) shows the steps.

`_change` decides what **Apply** and **Undo** do. It looks for the text in the field as it is now and
keeps no places. Apply needs the passage exactly once, and the field must stay within its limit and
free of secrets afterwards. Undo needs the new text exactly once. After a removal there is no such
text, so the field must be exactly as Apply left it. Each render checks this again, so a card says at once
why its button is off. The change goes through `edit_agent`, like typing, and is an unsaved edit.

**Model.** `model_control` in `pages/agents.py` is the second field of `agent_fields`, for the
legacy page and the Instructions tab. `read_models` of the configuration editor reads `/v1/status` in
the background once the page has loaded, and the control appears only if the answer has `fastText`. A
failed read hides it without an error and doesn't touch the draft. "Thorough" removes the field from
the draft, so choosing "Fast" and back is no change.

**Standard system.** `components/studio_standard.py` is the bar between the canvas and the warnings.
It reads `/v1/status` in the background after the page has loaded. If that fails, the bar says
"model unknown" and the page shows no error. Its links open `/channels?section=voice` or
`section=text`; Channels opens Voice for any other value.

`GET /v2/agents/{id}/revisions` (`api/agent_history.py`) is read-only and only the v2 shell mounts
it. It follows `publication.agentStamps`, which record an agent's own settings and tools but not its
handovers. Each call checks editor access and returns up to ten revision numbers, dates and editor
names, never prompt text or account IDs; pass its `next` as `before` for older ones. If a revision
is missing, it answers 503 instead of a partial history. See the
[contract](../specs/150-studio-inspector-tabs/contracts/agent-history.md).

`GET /v2/agents/{id}/blocked-tools` (`api/agent_tools.py`) is read-only too, and only the v2 shell
mounts it. It returns what the permission record blocks: the identifiers of tools and connections,
which are blocked for every agent, and the blocked actions of this agent. Each call checks editor
access. If the record can't be read, it answers 503 and the tab shows **State unknown**. See the
[contract](../specs/165-studio-tools-tab/contracts/blocked-tools.md).

The composition sets `EditorServices.v2` for the v2 shell. Only then must input
constraints be a valid JSON Schema, and only then does a tool that left the reviewed catalog still
show. The legacy page runs without it and behaves as before.

## Settings Page

The voice drop-down is built from the runtime's catalog in the status response, grouped by
language and labeled "Name — Language (accent), presentation", with the environment default
marked. The idle timeout accepts 30 to 120 seconds and the reply length limit 1 to the runtime's
limit; the reply length applies to text replies and delegated work, not to spoken output. The page
has its own draft and publishes only `conversationSettings` on top of the active revision. When
the runtime cannot be reached the settings are read-only with an explanation.

### Channels Page

In the v2 shell `/channels` shows the same settings by section (`pages/channels.py`). It shares
`SettingsState` with the Settings page, so the draft, the checks and the publication are the same;
one publication covers the changes of every section. Opening Channels starts at Voice without
discarding unpublished edits. `/channels?section=<section>` starts at `voice`, `text`, `handovers`
or `service` instead; an unknown section opens Voice. As in Agent Studio, cleanup removes the
used parameter only if no different value is present. `SECTION_LABELS` and `SETTING_LABELS` in
`state/settings.py` name the sections and settings for every place that shows them. **Changed**
marks a setting whose value differs from the live revision, and the section that holds it. A
refused publication opens the first section with an error. Voice shows the catalog as cards with
a language filter, which never changes the chosen voice, and explains what each model receives
in a voice turn.
Text explains how a text turn is built: platform rules, global prompt, agent prompt and text
addition, in that order, and whether each is edited on this page or in Studio.

Service shows the same **Service health** card as [Overview](#overview), and below each row
every detail of the Status page: service host, region, deployment, last check, last call and, while
the conversation service is unreachable, its last success. The check runs when Service opens, from
the menu or through `/channels?section=service`. **Refresh** and **Retry** follow the same server
limit as on Overview and never touch unpublished settings. The values that the deployment sets are
no longer listed separately.

Each voice card has a play button (`components/voice_sample.py`) beside the voice choice, not inside
it, so both work by keyboard and screen reader. It plays the voice's clip from
`/v2/voices/{voice}/sample` and turns into Stop. One sample plays at a time on the page. It stops
when another one starts, its card disappears or the editor leaves the page. Nothing plays by itself,
and playing never changes the chosen voice. A voice without a clip shows "Sample unavailable" and a
disabled button as soon as the page opens. A clip that can't be played shows the text after the
press, and the button can be pressed again. `SettingsState` reads which voices have a clip each
time Channels loads, also after **Retry** and a reload. The legacy Settings page shares this state
but never looks for clips.

Below the voices, the card "Languages" has the list "Expected language" and one row for each
language of the catalog. A row offers only the voices made for its language and "Same as
otherwise", which stores nothing. A chosen voice gets the same play button as on its card. While the
catalog can't be read, nothing can be published: the lists are disabled and name the stored choices
by their ids. When the catalog no longer has the chosen voice, a notice above the cards names it and
the default voice that calls use instead, until another voice is chosen (`voice_notice` in
`SettingsState`). Other changes can still be published. The notices of the languages and the bar in
Studio then name the default voice too. `services/voice_choice.py` holds the rule for the voice of a language, the same as the
runtime's.

## Test Page Endings

In the shipped console, **Stop test** clears the conversation. A voice call the service ended after a goodbye
(see [server-side end](conversation-endpoints.md#server-side-end)) keeps its conversation, the
goodbye included, and adds a status row that says why it ended:

| `ended` code | Status row |
|--------------|------------|
| `inactivity` | The call ended because there was no response. |
| `time_limit` | The call reached its time limit and ended. |
| `ended_by_server` | The call was ended by the service. |
| `service_unavailable` | The conversation ended because no model was available. |

If no model works at the start, this end comes before the call is ready. The relay then closes the
connection with code 1000 and the reason `service_unavailable`, and the page shows the same row.
A simulated call waits and tries again.

The conversation stays until the next start or a mode change. A test that failed shows its error
and "You can start a new test in a few seconds.", because the runtime frees a failed test's slot
within 30 seconds. The rows come from `SERVER_END_ROWS` in `management_app/state/test_console.py`.

### Test Lab page

Console v2 shows the [Test Lab conversation](configuration-guide.md#test-lab-conversation-console-v2)
at `/test`. `_test` in `management_app/page_registry.py` binds `pages/test_lab.py`
only when `registry.v2`; today's console keeps `pages/test_console.py`. Both pages
share the `LiveAudio` engine, `TestConsoleState` and the same server checks. The page's own
browser code is `components/lab_audio_js.py`. Console v2 is on only in
`int`, for tests of the maintainer with made-up data. The two independent reviews in
[#299](https://github.com/PerfectThymeTech/allegro/issues/299) are still open.

```mermaid
flowchart TD
    Idle -->|First send or explicit mic action| Connecting
    Connecting -->|Ready| Live
    Live -->|New session| Choose[Choose channel and confirm]
    Choose -->|Cancel or Escape| Live
    Choose -->|Confirm| Stop[Stop media and await cleanup]
    Live -->|Another revision, or another voice in a voice session| Restart[Ask to restart]
    Restart -->|Cancel or Escape| Live
    Restart -->|Confirm| Stop
    Live -->|End| Stop
    Stop -->|Confirmed normal end| Review[Read-only thread]
    Stop -->|Confirmed replacement| Fresh[Clear view and start fresh]
    Review -->|New session| Fresh
    Fresh -->|Text or fresh mic gesture| Connecting
    Stop -->|Missing receipt| Pending[No automatic restart]
```

#### Cue in a text test

While someone waits for an answer in a text test, one line at the end of the conversation says what is
going on. `LabCue` in `components/lab_cue_js.py` works it out in the browser from what the page sent and
from the events of the test: `agent.changed`, `text.delta`, `text.completed`, `error` and
[`tool.status`](conversation-endpoints.md#tool-status). It keeps nothing, and no row stays in the
conversation.

| Cue | When |
| --- | --- |
| Three dots | Right after **Send**, also while the test still starts, and while the greeting is on its way |
| **Routing → Orders** | Another agent has taken over while a message waits |
| **Orders · Order lookup** | A tool runs. If several run, the one that started last |

After 3 seconds the seconds of the oldest waiting message follow, as in **Orders · Order lookup 4 s**. If
another message waits behind it, its seconds start when the answer before it ends. Someone who may not see
the names reads **Agent** and **Tool**. There are no sentences, so the cue fits any language and can't
repeat the answer.

```mermaid
stateDiagram-v2
    [*] --> Dots: message sent or text test starts
    Dots --> Handover: another agent takes over
    Handover --> Handover: another agent takes over
    Dots --> Tool: tool starts
    Handover --> Tool: tool starts
    Tool --> Handover: last tool ends, after a handover in this turn
    Tool --> Dots: last tool ends, no handover in this turn
    Dots --> Hidden: first words
    Handover --> Hidden: first words
    Tool --> Hidden: first words
    Hidden --> Tool: tool starts
    Hidden --> Handover: another agent takes over
    Dots --> Next: answer complete or failed
    Handover --> Next: answer complete or failed
    Tool --> Next: answer complete or failed
    Hidden --> Next: answer complete or failed
    state Next <<choice>>
    Next --> Dots: another message waits
    Next --> [*]: nothing waits
```

The end of the test leads from every state to the end, and stops the timer.

The line comes from the hidden sample `#test-cue`. The dots move for three rounds, less than 5 seconds, and
then rest, also when new rows come in front of them. With reduced motion they never move. Screen readers skip
the line and hear **Checking** once for each message, from `#test-voice-announcement`. A voice test and a
replay show no cue; the comparison of a replay keeps **Waiting for the answer…**.

#### Voice status

During a voice test, one line next to the microphone says what is going on now. `LabStatus` in
`components/lab_status_js.py` works it out in the browser and keeps nothing. It uses the level of
the microphone, the sound that has finished playing, and `request.status`, the event for the start
and the end of a request.

| Text | When |
| --- | --- |
| **Listening** | The microphone is on and nothing else is true |
| **Hearing you** | The caller speaks: three of the last five 20 ms pieces reach a level of 0.03. It stays for pauses of up to 600 ms |
| **Checking** | A request is being worked on. After 3 seconds the seconds follow, as in **Checking 7 s**. It stays for up to 1.5 seconds after the end, until the answer sounds or someone speaks |
| **Speaking** | The voice is heard, also while the caller speaks. It stays for pauses of up to 600 ms |
| **Muted** | The microphone is off. While a request is open or the voice is heard, the text is **Checking, muted** or **Speaking, muted** |

```mermaid
stateDiagram-v2
    [*] --> Listening: microphone on
    Listening --> Speaking: V
    Hearing --> Speaking: V
    Checking --> Speaking: V
    Muted --> Speaking: V
    Listening --> Hearing: C, not V
    Checking --> Hearing: C, not V
    Speaking --> Hearing: C, not V
    Listening --> Checking: R, not V, not C
    Hearing --> Checking: R, not V, not C
    Speaking --> Checking: R, not V, not C
    Muted --> Checking: R, not V
    Hearing --> Listening: not V, not C, not R, microphone on
    Speaking --> Listening: not V, not C, not R, microphone on
    Checking --> Listening: not V, not C, not R, microphone on
    Muted --> Listening: microphone on, not V, not R
    Listening --> Muted: microphone off, not V, not R
    Hearing --> Muted: microphone off, not V, not R
    Speaking --> Muted: microphone off, not V, not R
    Checking --> Muted: microphone off, not V, not R
```

V: the voice sounds. C: the caller speaks. R: a request is open. Each includes its time from the table.

Three small bars come before the text (`level_bars` in `components/audio_visuals.py`). In
**Listening** and **Hearing you** they follow the level of the microphone, and in **Muted** they
are flat. In **Checking** and **Speaking** they move in a wave for three rounds, less than 5
seconds, and then rest. With reduced motion they never move. They are decoration, so screen
readers skip them.

A screen reader hears only **Checking** once for each request, and **Listening** or **Muted** when the
microphone goes on or off. These come from `#test-voice-announcement`, a separate polite live region,
because the visible text changes every second. Every end of the test clears both and stops the timer.

The mic button is named after what it does: **Mute the microphone** or **Unmute the microphone** during a
voice test, otherwise **Start voice**. It has no `aria-pressed`, because the state comes from the status;
`data-microphone` (`on` or `off`) only sets its look. The small **Mute microphone** keeps its name and
`aria-pressed`.

##### Quieter while the caller speaks

When the caller starts to speak while the voice is heard, the page lowers the voice to a fifth of
its volume within 0.2 seconds, without waiting for the server. `LabVolume` in
`components/lab_volume_js.py` does this with its own volume step behind the one of **Mute replies**.
All sound is still played and confirmed, only quieter, so nothing of the answer is lost. The page
doesn't send, store or log any of it.

| The volume | When |
| --- | --- |
| Goes down | Three of the last five 20 ms pieces of the microphone reach a level of 0.1, after a pause of the caller of at least 600 ms, and the voice was heard in the last 600 ms |
| Goes back up in about half a second | The caller has been quiet for 600 ms, the microphone is muted, or 5 seconds are over. After the 5 seconds it goes down again only after a new pause of the caller |
| Is full again at once, before the next words | The voice hasn't been heard for 600 ms, for example because the voice model stopped it, a handover dropped the waiting sound, or **Mute replies** was turned on |

```mermaid
stateDiagram-v2
    [*] --> Full: voice test starts
    Full --> Lowered: caller starts while the voice is heard
    Lowered --> Full: caller quiet for 600 ms
    Lowered --> Full: microphone muted
    Lowered --> Full: 5 seconds over
    Lowered --> Full: voice stopped, handover or replies muted
```

While the microphone is muted, the volume never goes down. While **Mute replies** is on, the voice
stays silent whatever the caller does, because both volume steps apply one after the other. Muted
replies don't count as heard, so speaking over them doesn't lower the voice when they are back.
The full volume is set in one step only while no sound can be playing. If the next words arrive just
before the 600 ms are over and start just after them, the volume rises within a few hundredths of a
second instead, so that nothing clicks.
A caller who already spoke when the voice began doesn't lower it. The level of 0.1 is higher than the
0.03 of **Hearing you**, so that the voice's own echo from the loudspeaker stays below it. All
numbers are constants at the top of the file. Only a
[test with real loudspeakers](../specs/603-quiet-when-caller-speaks/quickstart.md#with-real-loudspeakers)
shows whether they fit.

**Voice** in the header is `components/lab_voice.py` with the state in
`state/test_session.py`. `LabServices` reads the published revision and the voice
catalog on the server when the page opens, when a test begins and after it ends. It
first applies the rule of the test itself (`require_tester`), so whoever may not test
gets nothing. An editor gets the name of the published voice and its mark in the list, or those of
the default voice when the catalog no longer has the published one. A tester without
the editor role gets neither, only “Published voice” as the first entry. The choice
lives in the page's state until it is changed or the page is left or reloaded. A
refresh keeps it, also when that voice becomes the published one. While the catalog
can't be read it isn't used, and it is dropped with a message only when a readable
catalog no longer has the voice. The browser sends it with the next voice ticket, and the server
[signs it into the start permit](conversation-endpoints.md). It never reaches the
configuration, another session or a caller. A confirmed restart ends the session
once; the next one needs a fresh press of the microphone.

**Expected language** (`language_picker` in the same component) lists the languages of the
voice catalog. Its choice lives and goes to the server like that of the voice, as `language` in
the ticket request. `published_voice` in `state/test_session.py` applies the
rule of a call (`services/voice_choice.py`) to the revision that is tested, so “Published voice” names
the voice that the chosen language really gets. The choice is fixed while a voice test runs, and
the facts of that test use the language it started with. A tester without the editor role
still sees only “Published voice”.

**Revision** is `components/lab_revision.py` with its rows and sentences in
`state/test_revision.py`. `LabServices.list_revisions` reads the published revisions
page by page. The server reduces a row to number and date for testers without the editor
role before it reaches the page's state. A choice is read and checked once when it is
made, so the page can say early what is wrong; the ticket request checks it again and
decides. `limited_tools` in `services/test_revisions.py` names the tools that the tested
revision allows an agent and the live one doesn't. The browser sends the chosen id with
each ticket. Without a choice it sends none, and the test uses the live revision. A start
that fails with a choice says that the live revision wasn't used instead. A text test
is ready before the runtime reads the revision for its greeting. If that first request
fails, the relay ends the session, and the person starts a new one.

If the last read of the list failed, also after **Show more**, the button is disabled and
says why, even if older rows are known. The choice stays, and **Retry** reads the list again.

In a host with drafts, `LabServices.copies` adds the editor's own draft as the first
entry, with `:draft` as its value. The ticket request then only says that it wants the
draft; the server knows whose. The page finds the draft that a running test came from by
the id of its copy, and only if the copy belongs to the same person. While such a test
runs, the page checks every 15 seconds whether the draft has changed.

The **Session** tab is `components/lab_session.py`. Its facts come from the revision
the session is pinned to, read by id, and not from a newer published one. The server
reduces the revision to what the role may see before it reaches the page's state. The
conversation id is part of `ConsoleSnapshot`: a voice session's own id, or the one text
gets with its first turn. A revision that can't be read shows “Not available”.

Above the facts, `components/lab_recordings.py` shows the tester's own voice recordings, through the
unchanged addresses under `/v1/recordings`. It stands outside the engine, which only tells it the ID
of an accepted recording and the status of the session (`window.__callerRecordings`). The ID never
reaches Reflex.

```mermaid
stateDiagram-v2
    [*] --> Running: the server accepts the recording
    Running --> Waiting: the session ends
    Waiting --> Ready: it has a length
    Waiting --> Unstored: its length is 0
    Waiting --> Failed: server error or no connection
    Waiting --> Missing: not there after 60 seconds
    Failed --> Ready: Try again, or the next question
```

- **After a session** the page asks for 10 ms of levels after 2, 5, 10, 20, 30, 45 and 60 seconds.
  The answer has the length and says whether the recording is complete.
- **Earlier recordings** are the last ten that this browser remembers for this tester. The page asks
  for them one after the other, and only when the tab opens. One that is gone or belongs to somebody
  else isn't shown, but it isn't forgotten either: the server gives the same answer for both. When
  the tab opens again, a recording that was deleted in another tab or has expired disappears, and one
  that is ready isn't asked for again. If some can't be loaded, the page says so to screen readers
  too, and also what **Try again** brought.
- **Every request** of the page for a recording's state or its deletion ends after 10 seconds. A
  state then counts as failed, and a recording that was to be deleted stays.
- **Playing** one stops the others, and a new session stops all. Sound loads only on play.
- **Deleting** asks first. Then the page loads the session again for a fresh token, and sends nothing
  if somebody else has signed in or the session has expired. Only the answer 204 counts as deleted,
  and only then does the browser forget the recording. The server also answers 404 when it no longer
  accepts the session: the recording then disappears from the page, which says that it couldn't be
  found, but the browser keeps its ID. After any other answer it stays, with “The recording wasn't
  deleted. Try again.”
- **Expired** entries of every tester leave the browser as soon as somebody opens the page.

**Save to dataset** in the header opens the dialog of `components/save_case.py` with its state in
`state/save_case.py`; [Conversations](#conversations) uses the same dialog. It is offered only to
editors while the evaluation setting is present.
`components/save_case_js.py` reads the caller's turns and the agent that answered last from the
page when the button is chosen, so the server gets no turn before that. Replies, handovers and
tool results stay in the browser. The save adds the case to the latest version of the dataset and
tries again if someone else saved in between.

One browser engine owns the channel, clock, draft, media and thread. Apart from the turns that an
editor chooses to save, Reflex receives only the mode and bounded control metadata. Without a display name
already authorized for the pinned revision and current agent, the bar,
bubbles and announcements say “Agent”, never an ID. The server sends the names
of the running revision's agents and tools to editors only; other testers get none. A
name that arrives late is added to earlier bubbles and chips, and all names go with the
editor role. A handover updates **Now with** and turns an unfinished reply's earlier name
neutral, without a handover row. The streaming region is not live; a separate
polite region announces each completed turn once. For example, “Your balance”
at 0 ms and “is zero” at 500 ms produce one announcement at 1500 ms unless
the speaker changes or the session ends sooner. Later words start a new row.
This display rule does not imply recognition finality or consent.

Every ended turn shows its `turn.timing` event as a row of chips below the caller's
message: each handover, each tool call with its duration, then “Reply in 0.9 s” for text or
“Audible 1.6 s” for voice. A refused handover and a failed tool call say so in words.
Voice counts from the end of the caller's sentence to the first audio of the answer;
above the target in `targets.py` (2.0 seconds) the chip changes color and says so.
“About” marks an estimated time, and “Interrupted” an answer the caller cut off before
it started. The browser measures nothing: `components/lab_turns_js.py` only matches an
event to its turn and keeps it as long as the conversation. A text event names its
reply and can come late. The greeting that opens a text session is no turn: messages sent
before it is complete keep waiting for their own answers. A voice event belongs to the
newest turn, unless that has already ended, and ends the caller's message, so words that
follow start a new one. A turn that failed, or whose numbers contradict each other, has
no chips. Without a name, an agent reads “Agent” and a tool “Tool”. The chips are ordinary
text outside the announcements, so they don't interrupt a reply being read. See the
[measured moments](conversation-endpoints.md#turn-timing) for what the numbers mean.

Console v2 asks for the timing in every test, in a voice test also when a request starts and
ends ([request status](conversation-endpoints.md#request-status)), and in a text test also when a
tool starts and ends ([tool status](conversation-endpoints.md#tool-status)). So it needs a runtime
that knows the settings `turnTiming` (#125), `requestStatus` (#585) and `toolStatus` (#660). An older
runtime refuses the test with `settings_not_supported`. Deploy the runtime first, then the
console, also when v2 is already on. Before going back to an older runtime, switch v2 off or
go back to the older console. The endpoint that gives the runtime the content of
a tested revision exists only with v2; with v2 off it answers 404.

The **Trace** tab is `components/lab_trace.py`, filled by `components/lab_trace_js.py` in
the browser. It shows the last ended turn: text or voice, the agents it passed through,
each step with its duration, start and bar, and the total. A turn that went to the agents
also shows the time and model steps used with the limits from the event. A voice turn
splits the time to first audio into “End of turn”, “Agents” and “Speech starts”. An
interrupted turn has no total and no split. The tab keeps the turn before until the
newest one has ended, and says when a turn has no timing. The script copies the shared
charts and changes only their text, order and widths, so no timing reaches Reflex state,
storage or logs. The [sequence of a turn](conversation-endpoints.md#turn-timing) shows
where the event comes from.

Every ended turn, also one without timing, has a **Show trace** button below the caller's
message. It opens the tab with that turn, and the conversation marks the turn with a
color and the word “Selected”. The focus stays on the button. New turns don't change the
selection. **Show last turn** returns to the last ended turn and moves the focus to the
tab's heading. Clearing the conversation also clears the selection.

**Judges on this turn** follows the trace, for editors and only with the
[evaluation setting](configuration-guide.md#evaluation-storage). `components/turn_judging.py` shows
it, and `TurnJudgingState` in `state/turn_judging.py` keeps the results by turn number, so they are
still there when the editor returns to a turn. `components/turn_judging_js.py` tells the state only
the number of the shown turn and whether it has a complete answer. The words and the timing leave
the page after **Judge this turn** or **Retry**, and no state keeps them. A new session, leaving the
page and a reload remove the results and cancel pending judging. The
[flow of judging](architecture.md#evaluation-module) shows which judges are asked.

**Make simulated caller** stands after **Save to dataset**, for editors and only with the evaluation
setting. `components/session_caller.py` shows the button, why it is off, that the caller is being
written, and an error with **Try again**. `SessionCallerState` in `state/session_caller.py` knows only
whether the page has an answer. `components/session_caller_js.py` sends the conversation after a
click, read in the same way as for the judges, and no state keeps it. The result goes to the state of
the [Simulated callers](#simulated-callers) page, which then opens. A new session or leaving the page
makes a late result worthless. The [flow](architecture.md#evaluation-module) shows each step.

**Compare with…** and **Replay as text** below the trace are `components/lab_replay.py`. A
replay is one more text test: it needs no endpoint, setting or data type of its own.
`TestReplayState` in `state/test_replay.py` offers the versions, checks the chosen one when it
is picked and again on **Start replay**, and gives the script its id and the names that the
role may see. It knows the number of turns, never their words. The live revision is sent by its
id, so a publication in between can't change what is compared. A replay on the own draft asks
only for “my draft”, like any other test.

```mermaid
sequenceDiagram
    actor Tester
    participant Page as Test Lab page
    participant State as TestReplayState
    participant Runtime as Management relay and runtime
    Tester->>Page: Compare with… or Replay as text
    Page->>State: Kind and number of caller turns
    State-->>Tester: Turns, version and its notices
    Tester->>State: Start replay
    State->>State: Read and check the version again
    State-->>Page: Version id and visible names
    Page->>Runtime: Start a text test on that version
    loop First 20 caller turns, one after the other
        Page->>Runtime: Words of the turn
        Runtime-->>Page: Answer or error, and the steps
        Page-->>Tester: The turn with both answers
    end
    Page->>Runtime: End the text test
    Tester->>Page: Back to session
```

`components/lab_replay_js.py` runs the replay in an engine of its own, without elements on the
page, beside the engine of the session. `labPairs` matches the turns by their number and marks
another set of agents or tools. It compares them only if the steps of both turns are complete.
The comparison takes the place of the conversation, which stays in the page unchanged. Until
**Back to session**, the header's choices and **New session** are off, because they would end
the session behind it. If that session ends meanwhile, it stays readable with its reason.
**Stop** drops the waiting answer at once, but the runtime finishes that turn. The page can
write or start again only when the end of the replay is confirmed. Leaving or hiding the page
and losing access end the replay and clear both conversations.

A voice session on a draft can be replayed as text only while the draft is the same, so the
page goes on checking the draft every 15 seconds after such a session.

Normal service endings keep the goodbye and reason. Departure, hidden pages,
loss of authorization and replacement purge even ended views, announcements
and unfinished words. A cached return reloads rather than resuming. A failed
test keeps its recovery notice, not a reusable conversation. See the
[checks and rollback](testing.md#test-lab-verification).

## Tests

The browser suites under `code/management/tests/browser/` cover the frame (`test_frame.py`), the
Community and Agent page (`test_configuration_editor.py`), the Test page (`test_test_page.py`),
the Status page (`test_status_page.py`), the v2 Overview (`test_overview.py`), its Live now card and
badge (`test_live_now.py`) and its time range and KPI cards (`test_overview_kpis.py`), the Settings
page (`test_settings_page.py`), the v2 Quality page (`test_quality.py`), the v2 Channels page
(`test_channels_page.py`), the v2 Datasets
page (`test_datasets.py`), the v2 Judges page (`test_judges.py`),
the v2 Simulated callers page (`test_callers.py`), judging a turn (`test_turn_judging.py`),
making a caller from a test (`test_session_caller.py`),
the v2 Conversations page (`test_conversations.py`), the component gallery
(`test_display.py` and `test_controls.py`) and the two themes (`test_theme.py`). They run
against the owned fixture host in `tests/editor_app.py`, which provides role-switchable sessions,
a runtime status double and delayed or failing responses. See [testing](testing.md).
