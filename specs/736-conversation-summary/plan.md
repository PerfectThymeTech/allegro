# Implementation Plan: A short summary after each conversation

**Issue**: [#736](https://github.com/PerfectThymeTech/allegro/issues/736) | **Date**: 2027-01-02 | **Spec**: [spec.md](spec.md)

## Summary

When a conversation is over, the runtime asks the fast text model once for five short values, checks
them and adds them to the record of the conversation. Conversations shows them to editors. No
conversation waits for a summary, and a failed one changes nothing else.

Rationale: Every end of a conversation already passes through one place, the writer of its record, so one hook there covers voice, text, simulated callers and runs. The summary is a field of the record, so it expires, is exported and is read with it, without a second store.

Checks: The tests named in the tasks, first seen to fail; the repository check after each task; the docs check; Conversations in the browser with the accessibility check; Project checks for everything. Two privacy reviews by an independent agent, one of this design and one of the finished code.

Evidence: {"track":"high-risk","reason":"intentChanged, interaction, interface, data, access, security, privacy","required":["spec","ledger","scope","expected outcome","visual decision","acceptance scenarios","plan","rationale","checks","research","data model","quickstart","flow","layout","reading order","accessible use","contract","compatibility","integrity","transition","impact","rollout","success and failure checks","recovery","diagram","diagram index","tasks","current scope"]}

## Technical Context

Python, FastAPI runtime and Reflex console as today; Cosmos DB for records; the existing Foundry
client for the request. No new dependency, service, store or role. Tests use pytest, ruff and mypy as
configured. Limits: one request for each end of a conversation, one summary at a time, 30 seconds and
256 waiting summaries; an end beyond that has no summary. New product code: see [Size](#size).

## Design

### Runtime

1. **The end.** `Observer.submit` in `record_writer.py` sees every end: a final one at once, and a
   text conversation without a goodbye after its waiting time (30 to 120 seconds). A second notice of
   the same end counts only if it is earlier. While the setting is off, there is nothing to call.
2. **The words.** A voice call hands over what was said before it forgets it, and only if the setting
   is on. The words stay in memory until the request is over, at most 30 seconds after the end. Text
   is read from its saved conversation, which exists today. Only what the person and Allegro said is
   used: no tool calls, results or instructions. Of a long conversation, the first 6,000 and the last
   18,000 bytes are used, and a single longer message is cut. Without a word of the person, nothing is asked.
3. **The wait.** `conversation_summary.py` has one task for each conversation. It waits until the
   record is stored and ended, then for a free place, asks once, checks the answer and stores it. All
   of this has 30 seconds from the end. If the conversation has gone on, the task stops.
4. **The limits.** `judging.py` lets two requests run at once. A summary takes one of these places
   only if it is free and a conversation could start too; otherwise it looks again each second. Only
   one summary runs at a time, and a running one isn't stopped. A quality run that finds no free place
   tries again after 5, 10, 20 and 40 seconds, as today. A place counts as free only when the request
   on it has really ended. If the model says "too many requests", the summary ends and isn't asked again.
5. **The request.** The fast text model, as agents set to "Fast" use it, with one strict answer
   format and without storage at the model service (`store` is off, as for judges). The conversation
   is passed as data, and the instructions say never to follow it.
6. **The check**, in this order: normalize the characters; drop everything if a text has a control
   character or an invisible one, such as a zero-width space, or a private
   key, a password or key of a connection string, a signature, an access token, an e-mail address or a
   web link; replace each group of digits by "…"; then check words, lengths, one line and at least one
   letter. An error says only that the answer was unusable, without its cause, which could quote the
   conversation.
7. **The storage.** The summary is added to the record if it still has the same end. A goodbye record
   accepts this one change and no other. There is one try: if the record changed in between, the
   conversation has no summary. Going on with the conversation removes the summary, also while the
   setting is off.
8. **The log.** One entry `conversation_record.summary` with `written` or `failed`, the duration and
   the number of tokens. It has an id of its own and starts a trace of its own, so nothing in it leads
   to the conversation. Only its time does, if few conversations run. In the numbers of the service, a
   failed summary doesn't count as a failure of the record store.
9. **Reading.** The runtime sends a summary only if the setting is on and the console asks for it by
   name. So switching off also hides the stored ones. See the [contract](contracts/conversation-summary.md).

### Console

The server of the console asks for summaries only if the signed-in person is an editor, in the list,
the details and the export. It checks the role again after the answer has arrived. Both checks return
yes or no for a tester instead of refusing, so the code uses the result of each. For everyone else
it doesn't ask, so the runtime doesn't send any. The numbers on Overview don't ask either.

### Page

Flow: Open Conversations and read down the column "Reason". Open a conversation and read the summary, then its timeline. Nothing new can be operated.

Layout: "Reason" is the second column, after "Started". In the details, a card "Summary" stands above the timeline with up to five lines, each with its label: Reason, Result, Next step, Open question, Mood at the end. A line without a value is missing. Below them stands the note "Written by a model. It can be wrong." Without a summary, there is no note, and the cell and the card say "No summary". While the setting is off, every cell says so. Long texts wrap; at 320 px the table scrolls as today. A tester sees the page as today. The sentence "Events, timings and outcomes only" changes for editors. In the Test Lab, the three texts that say who can see a text test add: "If summaries are on, editors can see a short summary for 30 days."

Reading order: The title, the summary line by line, the note, then the timeline. In a row, the reason follows the start. That is also the order for a screen reader.

Accessible use: The card is a description list with a heading, so a screen reader reads each label with its value. The mood is a word, never only a color. The texts are shown as plain text, never as markup. Checked with the keyboard, at 320 px and with the existing WCAG test in light and dark.

Diagram: A Mermaid flow from the end of a conversation to the stored summary, with every way that ends in "No summary": no word of the person, no free place, a failed or unusable answer, a conversation that went on, a record that changed, a restart.

Diagram index: The flow goes under "Conversation records" in `docs/architecture.md`, in the same commit as the service. The repository has no separate index for product diagrams.

### What can't be promised

- **The check can't recognize** a name, an address without digits, a number in words, an e-mail address
  that is spelled out ("anna at example dot com"), a password that somebody simply says, or a sensitive
  reason such as an illness or a debt. Only the instructions forbid them. If the model breaks them, the
  text is stored. Switching off hides it with the next deployment. Before it expires, only the exceptional
  deletion in the [runbook](../../docs/runbooks/conversation-records.md#roll-back-or-restore) removes it,
  with a written approval. Backups keep it until they end.
- **The text of a summary can be wrong**, and a caller can try to steer it. The note on the card says so.
- **Letters of a mixed code stay.** "AB12CD" becomes "AB…CD", because only digits are replaced.
- **A restart** during a request, or during the waiting time of a text conversation, means "No
  summary". So does a quality run that keeps both places busy, and a record that changes while its
  summary is stored.
- **A summary isn't stopped for a judge.** While it runs, usually for a few seconds and at most until its
  30 seconds are over, only one place is left. A quality run waits and tries again. An editor who tries a
  judge by hand, or has a caller written from a test conversation, doesn't wait: if the other place is
  taken too, the console says at once "The runtime is busy with conversations. Try again in a moment."
  That is today's behavior when both places are taken; a summary can now be the cause.
- **The exported file** has the summaries, leaves the system and doesn't expire.

## Impact and recovery

Impact: For the first time a record holds content about a caller. Editors and holders of an exported file can read it, and so can operators who restore a backup. Neither a browser nor an operator gets access to the database. The text of a text conversation expires one day after its last message, but its summary stays 90 days, or 30 for tests. The model service gets the words of each conversation once more, as it does for judges. Each conversation costs one short request to the fast model, which may share its capacity with live agents in `int`. If the summary fails, only the summary is missing.

Rollout: This pull request leaves the setting off in every environment. After its merge, an independent agent reviews the privacy of the merged code and records the result here and in #297. Only then does a second small pull request set `summaries_enabled` in `int`, followed by about 20 made-up conversations, see the [quickstart](quickstart.md). The same agent counts how many of their summaries have a name or other personal data. Other conversations and quality runs go on meanwhile, because `int` has only made-up data, and a hit switches nothing off. The number of hits goes into #297 and decides what has to be better before real callers. This can't happen earlier, because no model writes a summary before the switch. Whether the model service may keep flagged text of this account (abuse monitoring) is also a point for #297, due before real callers; in `int`, it is the same as for agents and judges today. The runtime is deployed before the console.

Success and failure checks: After the switch, each conversation of the quickstart with content has a summary within 30 seconds, and the log shows `written`. Switch it off if more than one of ten ends with `failed` while no quality run is going, or if a caller is refused or waits longer. A name in a summary is counted for #297 and isn't a reason to switch off in `int`.

Recovery: Setting `summaries_enabled` to false stops new requests with the next deployment, and the runtime no longer sends stored summaries to the page or into an export. Files that were exported before stay. Stored summaries expire with their records, after 90 days, or 30 for tests. Switching on again shows the stored ones again, so remove a bad one with the exceptional deletion first. An older runtime can't read a record with a summary, so the runbook names this feature as the oldest version to go back to. Going further back needs the steps for records there.

| Threat or failure | What happens |
| --- | --- |
| The conversation gives instructions to the summary | It is passed as data, the answer has a fixed form, and the check applies to every text |
| The answer has a secret of a known form, an e-mail address or a link | The whole summary is dropped |
| The model writes something wrong, or the caller steers it | The note on the card says that a model wrote it and that it can be wrong; nothing acts on a summary |
| A summary with personal data was stored | Switching off hides all summaries; the exceptional deletion of the runbook removes one |
| The answer has markup, control or invisible characters | Markup is shown as plain text; control and invisible characters drop the summary |
| The model is slow, refuses or is full | "No summary" after at most 30 seconds |
| An error of a library quotes the text | The error is caught, and only `failed` is logged |
| A tester asks for a summary | The server never asks the runtime for it |
| An editor loses the role while reading | The role is checked again before anything is shown |
| A summary becomes too large for its record | Only the summary fails |

### Who can see what, and for how long

| What | Where | Who | How long |
| --- | --- | --- | --- |
| Words of a voice call | Memory of the runtime | nobody | until the request is over, at most 30 seconds after the end |
| Words of a text conversation | Saved conversation | as today | one day after the last message, as today |
| Words of both | Request to the model service | the service, as for judges | `store` is off. The service may still keep flagged text for its [abuse monitoring](https://learn.microsoft.com/en-us/azure/foundry/responsible-ai/openai/data-privacy), as it may today for live agents and judges; the status of our account isn't checked yet, a point for #297 before real callers |
| Summary | Record in Cosmos DB | the runtime, which alone has standing access | 90 days, tests 30, also if the text of the conversation expired after one day |
| Summary | Memory of the console and open pages | editors | about one hour after the last use, because Reflex keeps the state of a page that long |
| Summary | Backups of the database | operators who restore it | until the backup ends, 7 days in `int`, also after the record has expired |
| Summary | Exported file | the editor and whoever gets the file | until somebody deletes it |
| Success, duration, tokens | Logs | as today | 30 days in `int` |
| Voice of a test | Recording, only if the tester chose it | its owner, as today | 30 days, as today; not part of this feature |

## Size

The limit is **700** new lines. I wrote the feature as a trial outside the repository, formatted it and
counted 608 added lines ([what was checked on it](research.md#limits-of-the-trial)). The numbers below
start from that count. The changes since then are estimates, because the trial no longer exists: about 25
lines less for the two parts that are left out, and about 20 more for the findings of both looks of the review.

| File | New lines |
| --- | --- |
| `domain/summary.py` (new): form, instructions, input, check | 142 |
| `services/conversation_summary.py` (new): a task for each end | 137 |
| `services/judging.py`: free place | 31 |
| `composition.py` | 29 |
| `adapters/foundry_judge.py`: tokens of an answer | 17 |
| `services/record_writer.py`: the hook at the end | 15 |
| `services/conversation.py`: words of a call | 15 |
| `services/text_conversation.py`: words of a text | 11 |
| `services/record_queries.py` 10, `api/records.py` 12: reading, only with the setting | 22 |
| `settings.py` 8, `observability.py` 5, `live.py` 1, `api/voice.py` 1 | 15 |
| `adapters/record_repository.py` 6, `domain/records.py` 5 | 11 |
| **Runtime** | **445** |
| `state/conversations.py` | 31 |
| `adapters/record_client.py` | 28 |
| `components/conversation_panel.py`: the card and its note | 36 |
| `pages/conversations.py`: the column and the sentence for editors | 26 |
| `state/conversation_timeline.py` | 21 |
| `state/conversation_export.py` | 1 |
| Test Lab: `pages/test_console.py`, `components/lab_replay.py`, `state/test_session.py` | 4 |
| **Console** | **147** |
| Terraform 8, `check_environment.py` 3 (estimates, not in the trial) | 11 |
| **Total** | **603** |

Tests, documents and the JSON contract (about 20 lines) aren't counted. That leaves about 95 lines.
Tests and reviews usually add some, so the limit can still be reached. The lines are counted after each
task, as added lines against `main` in the files above. Above 700, the work stops and a person is asked.

Left out by the answer to Q12: a judge doesn't stop a running summary, and a summary that can't be stored
isn't tried a second time. What could still be left out (estimates): tokens in the log (22), the separate
table for testers (18), and the beginning of a long conversation (12). @marvinbuss wants to keep these three.

## Privacy review

An independent review agent read the design at `8aa8eccc`, before the approval: OK after changes, four
MEDIUM and two LOW findings, none critical or high. This is how each one is followed up:

| Finding | Follow-up |
| --- | --- |
| P1: switching off left stored summaries readable | The runtime doesn't send them while the setting is off (*Runtime* 9, *Recovery*) |
| P2: the spec promised too much | The spec says what is certain and what depends on the model; the gaps are under [What can't be promised](#what-cant-be-promised) |
| P3: the model service may keep flagged text | Named in the table of access; checked for #297 before real callers (*Rollout*) |
| P4: a summary lives longer than its text | Named under *Impact*, in the table of access and in `docs/security.md` |
| P5: access described inexactly, and a log entry with the usual ids | The table names each place; the entry has an id and a trace of its own (*Runtime* 8) |
| P6: nothing says that a model wrote the text | A note on the card (*Layout*) |

The same agent looked at the changes once more, at `39fe4391`: all six are resolved, nothing critical or
high is left, and there are two new MEDIUM and four LOW points. These are settled as follows:

| Point | Follow-up |
| --- | --- |
| N1 (MEDIUM): texts in the Test Lab say that only the owner sees a text test | The three texts name the summary (*Layout*). The sentence on Conversations changes only for editors, not for everyone as proposed, because the page of a tester stays as it is |
| N2 (MEDIUM): the count of names after the switch was too small and had no consequence | About 20 conversations; the number of hits goes into #297 and decides what has to be better before real callers, as does the monitoring status. @marvinbuss replaced my stricter proposal with this (*Rollout*) |
| N3 (LOW): three missing tests | Invisible characters (T001), a log search after a success (T006), a role lost while the list is read (T009) |
| N4 (LOW): times missing or too short | The table names the console, backups and logs |
| N5 (LOW): switching on again shows a bad summary again | Remove it first (*Recovery*) |
| N6 (LOW): "stored nowhere" was too broad | The spec and the table name the separate recording of a test |

Not checked by the review: the real settings in `int` (abuse monitoring, backups, log retention, access to
the database), and how often the model lets a name through. Both belong to the second review, except the
monitoring, which is a point for #297 before real callers.

## Fit with other issues

- **#121** changes the end of a conversation at the same time. This feature only adds to that place.
- **#118** and the documents that came after it say that records hold no content. Each of these
  sentences changes in the task that makes it untrue.

## Constitution Check

Checked before and after the design. One point needs the approval: the deferral under X.

- **II**: threats, access and retention are in the tables above, and the answer of the model isn't
  trusted. The [privacy review](#privacy-review) of this design is done. Before activation: the one of
  the code.
- **III**: each task changes the documents and the diagram of its part in the same commit.
- **VI**: no conversation waits for a summary or is refused because of one; tests prove it.
- **VII**: one structured log entry; a test proves that it has no text of a conversation.
- **VIII**: one switch in Terraform, off by default, with a validation and its tests.
- **IX**: every task writes its tests first and sees them fail.
- **X**: Enhanced. Threat, failure, cost and recovery are above. The review by an independent
  agent, which @marvinbuss asked for before the approval, is under [Privacy review](#privacy-review). To be confirmed with the approval: the reviews by
  the affected owners are deferred (disabled increment exception) until before anybody else, real
  callers or another environment use it. Owner @marvinbuss, activation issue #297. Before the merge:
  tests prove that the setting is off everywhere and that nothing is asked or written then.
- **XI, XIII, XIV**: a person approves before any code, other agents review, and a person merges. No
  shared asset changes.
- **XVI**: one place, one field, one request. About 603 of 700 lines, see [Size](#size).
- **XVII**: existing components, checked with the keyboard, at 320 px and with the WCAG test.
- **XVIII**: the instructions are new agent behavior. Before the switch is kept on: the conversations
  of the quickstart in `int`, with their results linked from the pull request that switches it on.
- The other principles aren't affected.

## Project Structure

```text
code/backend/src/caller_runtime/
  domain/summary.py (new), domain/records.py
  services/conversation_summary.py (new), judging.py, record_writer.py, record_queries.py
  services/conversation.py, text_conversation.py
  adapters/foundry_judge.py, record_repository.py
  api/records.py, api/voice.py
  composition.py, live.py, observability.py, settings.py
code/management/management_app/
  adapters/record_client.py
  state/conversations.py, conversation_timeline.py, conversation_export.py, test_session.py
  components/conversation_panel.py, lab_replay.py, pages/conversations.py, test_console.py
code/contracts/conversation-records.openapi.json, README.md
code/infra/terraform/app_environment/container_apps.tf, variables.tf, tests/
code/tools/scripts/check_environment.py
docs/architecture.md, security.md, conversation-endpoints.md, management-frontend.md, environments.md
docs/development-setup.md
docs/runbooks/conversation-records.md, monitoring.md
```

Tests change next to these files; the tasks name them.
