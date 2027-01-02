# Implementation Plan: A short summary after each conversation

**Issue**: [#736](https://github.com/PerfectThymeTech/allegro/issues/736) | **Date**: 2027-01-02 | **Spec**: [spec.md](spec.md)

## Summary

When a conversation is over, the runtime asks the fast text model once for five short values, checks
them and adds them to the record of the conversation. Conversations shows them to editors. Nothing
waits for a summary, and a failed one changes nothing else.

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
   one summary runs at a time. A judge or simulated caller that finds no free place stops the running
   summary and gets its place. A place counts as free only when the request on it has really ended.
   If the model says "too many requests", the summary ends and isn't asked again.
5. **The request.** The fast text model, as agents set to "Fast" use it, with one strict answer
   format and without storage at the model service (`store` is off, as for judges). The conversation
   is passed as data, and the instructions say never to follow it.
6. **The check**, in this order: normalize the characters; drop everything if a text has a private
   key, a password or key of a connection string, a signature, an access token, an e-mail address or a
   web link; replace each group of digits by "…"; then check words, lengths, one line and at least one
   letter. An error says only that the answer was unusable, without its cause, which could quote the
   conversation.
7. **The storage.** The summary is added to the record if it still has the same end. A goodbye record
   accepts this one change and no other. If the sweep wrote the record in between, the write is tried
   again on the new version. Going on with the conversation removes the summary.
8. **The log.** One entry `conversation_record.summary` with `written` or `failed`, the duration and
   the number of tokens. It has no id of the conversation.
9. **Reading.** The runtime sends a summary only if the console asks for it by name. See the
   [contract](contracts/conversation-summary.md).

### Console

The server of the console asks for summaries only if the signed-in person is an editor, in the list,
the details and the export. It checks the role again after the answer has arrived. For everyone else
it doesn't ask, so the runtime doesn't send any. The numbers on Overview don't ask either.

### Page

Flow: Open Conversations and read down the column "Reason". Open a conversation and read the summary, then its timeline. Nothing new can be operated.

Layout: "Reason" is the second column, after "Started". In the details, a card "Summary" stands above the timeline with up to five lines, each with its label: Reason, Result, Next step, Open question, Mood at the end. A line without a value is missing. Without a summary, the cell and the card say "No summary". Long texts wrap; at 320 px the table scrolls as today. A tester sees the page as today.

Reading order: The title, the summary line by line, then the timeline. In a row, the reason follows the start. That is also the order for a screen reader.

Accessible use: The card is a description list with a heading, so a screen reader reads each label with its value. The mood is a word, never only a color. The texts are shown as plain text, never as markup. Checked with the keyboard, at 320 px and with the existing WCAG test in light and dark.

Diagram: A Mermaid flow from the end of a conversation to the stored summary, with every way that ends in "No summary": no word of the person, no free place, a judge that needs the place, a failed or unusable answer, a conversation that went on, a restart.

Diagram index: The flow goes under "Conversation records" in `docs/architecture.md`, in the same commit as the service. The repository has no separate index for product diagrams.

### What can't be promised

- **The check can't recognize a name, an address without digits, a number in words, or a password
  that somebody simply says.** Only the instructions forbid them. If the model breaks them, the text
  is stored and can't be deleted by hand.
- **Letters of a mixed code stay.** "AB12CD" becomes "AB…CD", because only digits are replaced.
- **A restart** during a request, or during the waiting time of a text conversation, means "No
  summary". So does a quality run that keeps both places busy.
- **The exported file** has the summaries, leaves the system and doesn't expire.

## Impact and recovery

Impact: For the first time a record holds content about a caller. Editors, people with direct access to the database and holders of an exported file can read it. The model service gets the words of each conversation once more, as it does for judges. Each conversation costs one short request to the fast model, which may share its capacity with live agents in `int`. If the summary fails, only the summary is missing.

Rollout: This pull request leaves the setting off in every environment. After its merge, an independent agent reviews the privacy of the merged code and records the result here and in #297. Only then does a second small pull request set `summaries_enabled` in `int`, followed by the calls of the [quickstart](quickstart.md). The runtime is deployed before the console.

Success and failure checks: After the switch, each conversation of the quickstart with content has a summary within 30 seconds, and the log shows `written`. Switch it off if more than one of ten ends with `failed` while no quality run is going, if a caller is refused or waits longer, or if a summary has any personal data.

Recovery: Setting `summaries_enabled` to false stops new requests with the next deployment. Stored summaries expire with their records, after 90 days, or 30 for tests. An older runtime can't read a record with a summary, so the runbook names this feature as the oldest version to go back to. Going further back needs the steps for records there.

| Threat or failure | What happens |
| --- | --- |
| The conversation gives instructions to the summary | It is passed as data, the answer has a fixed form, and the check applies to every text |
| The answer has a secret of a known form, an e-mail address or a link | The whole summary is dropped |
| The answer has markup or control characters | Markup is shown as plain text; control characters drop the summary |
| The model is slow, refuses or is full | "No summary" after at most 30 seconds |
| An error of a library quotes the text | The error is caught, and only `failed` is logged |
| A tester asks for a summary | The server never asks the runtime for it |
| An editor loses the role while reading | The role is checked again before anything is shown |
| A summary becomes too large for its record | Only the summary fails |

### Who can see what, and for how long

| What | Where | Who | How long |
| --- | --- | --- | --- |
| Words of a voice call | Memory of the runtime | nobody | until the request is over, at most 30 seconds after the end |
| Words of a text conversation | Saved conversation | as today | as today; this feature doesn't change it |
| Words of both | Request to the model service | the service, as for judges | not stored by the request (`store` is off) |
| Summary | Record in Cosmos DB | editors on the page; people with access to the database | 90 days, tests 30 |
| Summary | Backups of the database | operators who restore it | until the backup ends, also after the record has expired |
| Summary | Exported file | the editor and whoever gets the file | until somebody deletes it |
| Success, duration, tokens | Logs | as today | as today |

## Size

I wrote the feature as a trial outside the repository, formatted it and counted the added lines. What
was checked on it is in [research.md](research.md#limits-of-the-trial). It is not the final code.

| File | New lines |
| --- | --- |
| `domain/summary.py` (new): form, instructions, input, check | 140 |
| `services/conversation_summary.py` (new): a task for each end | 146 |
| `services/judging.py`: free place, judges first | 46 |
| `composition.py` | 28 |
| `adapters/foundry_judge.py`: tokens of an answer | 17 |
| `services/record_writer.py`: the hook at the end | 15 |
| `services/conversation.py`: words of a call | 15 |
| `services/text_conversation.py`: words of a text | 11 |
| `services/record_queries.py` 10, `api/records.py` 10: reading | 20 |
| `settings.py` 8, `observability.py` 2, `live.py` 1, `api/voice.py` 1 | 12 |
| `adapters/record_repository.py` 6, `domain/records.py` 5 | 11 |
| **Runtime** | **461** |
| `state/conversations.py` | 31 |
| `adapters/record_client.py` | 28 |
| `components/conversation_panel.py`: the card | 31 |
| `pages/conversations.py`: the column | 24 |
| `state/conversation_timeline.py` | 21 |
| `state/conversation_export.py` | 1 |
| **Console** | **136** |
| Terraform 8, `check_environment.py` 3 (estimates, not in the trial) | 11 |
| **Total** | **608** |

Tests, documents and the JSON contract (about 20 lines) aren't counted. Tests and reviews usually add
lines, so **600 to 700** is realistic. The limit is about 500. What could be left out (estimates):

| Left out | Saves about | Then |
| --- | --- | --- |
| Tokens in the log | 22 | the log has only success and duration |
| Own table for testers | 18 | testers see an empty column "Reason" |
| A judge stops a running summary | 15 | a judge can be refused for the seconds that a summary takes |
| Beginning and end of a long conversation | 12 | only the end is used, and the reason of a long call may be wrong |
| Second try if the record changed in between | 10 | a few more conversations have no summary |

All five together save about 77 lines, and the feature would still have about 530. The first three
would also break a sentence of the issue or of the answers. I recommend keeping all five.

## Fit with other issues

- **#121** changes the end of a conversation at the same time. This feature only adds to that place.
- **#118** and the documents that came after it say that records hold no content. Each of these
  sentences changes in the task that makes it untrue.

## Constitution Check

Checked before and after the design. One point needs the approval: the deferral under X.

- **II**: threats, access and retention are in the tables above, and the answer of the model isn't
  trusted. Before approval: the privacy review of this design. Before activation: the one of the code.
- **III**: each task changes the documents and the diagram of its part in the same commit.
- **VI**: no conversation waits for a summary or is refused because of one; tests prove it.
- **VII**: one structured log entry; a test proves that it has no text of a conversation.
- **VIII**: one switch in Terraform, off by default, with a validation and its tests.
- **IX**: every task writes its tests first and sees them fail.
- **X**: Enhanced. Threat, failure, cost and recovery are above. Before approval: the review by an
  independent agent, which @marvinbuss asked for. To be confirmed with the approval: the reviews by
  the affected owners are deferred (disabled increment exception) until before anybody else, real
  callers or another environment use it. Owner @marvinbuss, activation issue #297. Before the merge:
  tests prove that the setting is off everywhere and that nothing is asked or written then.
- **XI, XIII, XIV**: a person approves before any code, other agents review, and a person merges. No
  shared asset changes.
- **XVI**: one place, one field, one request. More lines than the limit, see [Size](#size).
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
  state/conversations.py, conversation_timeline.py, conversation_export.py
  components/conversation_panel.py, pages/conversations.py
code/contracts/conversation-records.openapi.json, README.md
code/infra/terraform/app_environment/container_apps.tf, variables.tf, tests/
code/tools/scripts/check_environment.py
docs/architecture.md, security.md, conversation-endpoints.md, management-frontend.md, environments.md
docs/runbooks/conversation-records.md, monitoring.md
```

Tests change next to these files; the tasks name them.
