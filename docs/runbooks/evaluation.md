# Evaluation storage

The evaluation team owns [this storage increment](https://github.com/PerfectThymeTech/allegro/issues/281).
`app_environment.evaluation` in
[the int configuration](../../code/infra/environments/int/int.tfvars.json) selects
`storage_account: callerintevaluation` in Sweden Central. Omission or null
means no storage. The storage alone has no application, identity, access grant, lifecycle rule, TTL,
job, image or secret. It is [switched on](#switch-it-on) in `int` since 2026-12-28, for tests of the
maintainer with made-up data. In an environment where it is off,
do not upload or generate any data, even synthetic samples. Storage readiness is not
permission to use it. The [architecture](../architecture.md#evaluation-storage) shows both states.

## Verify the boundary

These checks describe storage with the switch off. [Switch it on](#switch-it-on)
lists the only additions allowed with `"enabled": true`.

Follow the [offline checks and proof matrix](../../specs/281-evaluation-storage/quickstart.md)
with mocked providers. Expect exactly [seven additions](../../specs/281-evaluation-storage/data-model.md)
on first introduction: one account, its Blob service, one private Blob
container, one private endpoint and three Cosmos containers. Omitted and
null selections must match the original configuration; repeated selections
must produce identical mocked changes. These comparisons do not prove
the state of deployed resources. The manifest appends only the Blob
endpoint. Reject obsolete fields, malformed or shared names and
changes to existing applications, recording, access, backups or expiry.

The account uses locally redundant storage, HTTPS, TLS 1.2 or higher,
identity-only access and default-deny networking. Azure encrypts both stores
at rest. The new Blob service has no versions, soft delete, change feed or
restore policy. The three empty containers share the existing private
Cosmos account, not its five application containers' role assignments.
Neither an empty resource nor a private endpoint proves isolation.

## Before any operation

This allowlist describes storage with the switch off. [Switch it on](#switch-it-on)
lists the only additions allowed with `"enabled": true`; isolation and approval still apply.

@marvinbuss coordinates any later deployment through the existing
[protected main-only process](terraform-delivery.md#protection). No live
action is authorized by this document. Require evidence for the exact
revision, reviewed inputs and target:

- Verify locked, encrypted, access-controlled isolated state, no prior
  resources or cleanup duties, the unique name, subnet capacity and existing
  DNS zone. Check inherited permissions, routes and DNS audiences. No new
  effective access or shared workload impact is acceptable.
- Record owner, duration, cleanup date and a cost ceiling with currency.
  Bound endpoint hours and traffic, Blob capacity and transactions, and
  shared Cosmos storage and request charges. Seven resources do not cap cost.
- Compare the entire proposed change with the allowlist. Stop on missing
  evidence, drift, mixed effects, replacement, destruction, uncertain
  isolation or unbounded cost. Return affected decisions for independent
  review and renewed approval. Never use a targeted operation to hide drift.

## Switch it on

`"enabled": true` beside `storage_account` lets the console use the storage, so that Datasets, Judges,
Simulated callers and Quality work. It adds only this:

- the setting [`CALLER_EVALUATION_STORAGE`](../configuration-guide.md#evaluation-storage) with the
  address of the account,
- data access for the management identity to `evaluation-control`, `evaluation-records` and
  `evaluation-audit`, and `Storage Blob Data Contributor` on the Blob container `evaluation`,
- an expiry of 30 days on `evaluation-records` and `evaluation-audit`.

The runtime gets nothing. Use made-up data only.

**Before you set the value:**

1. The privacy and the security review in
   [#273](https://github.com/PerfectThymeTech/allegro/issues/273) are recorded. For `int`, an independent
   review agent did both. The reviews by another person stay due before other people get access or real data is used.
2. The deployed management image contains
   [#480](https://github.com/PerfectThymeTech/allegro/issues/480). An older one lets the counter of the
   runs expire, and can't start a run once a newer one has marked the counter.
3. The deployed runtime image accepts the `origin` field and has the
   [judge endpoint](../configuration-guide.md#evaluation-storage).
4. A cost ceiling is agreed. In `int` it is 50 EUR a month for models and storage of evaluation. An optional
   [budget](monitoring.md#cost-warning-for-the-models) sends an e-mail at 80 % and 100 % of the cost of the
   models. It doesn't count the storage of evaluation and stops nothing: look at the cost of the storage in
   Azure after the first larger run, and switch evaluation off when the sum gets near. A run has at most 200 conversations, and at most 6 runs are open and
   3 conversations go on at once. That limits the pace, not the cost of a month.

**Switch on:**

1. In one reviewed change, add `"enabled": true` and the new
   [reviewed fingerprint](application-live-mode.md#compute-the-management-fingerprint) to
   `int.tfvars.json`. With the old fingerprint, the console doesn't start. The same change adapts the
   tests that expect this file without the value: `test_application_settings_contract.py`,
   `test_validate_environment.py` and two runs in `evaluation.tftest.hcl`.
2. Have the plan independently reviewed as in [Terraform delivery](terraform-delivery.md). With the
   storage in place, verify four grants for the console, each scoped to one container as listed above,
   the console setting and expiry on the two listed containers, and no change to the runtime. Expect
   4 to create, 3 to change and 0 to destroy. Stop on any other change or replacement.
3. After the apply, create a dataset, a judge and a simulated caller, run them and open **Quality**.
   New access can take some minutes. If a page reports an error at first, wait and try again.

## Choose limits for Turn-taking

1. Add a **Turn-taking** judge and choose it for a simulated caller with voice. Leave **Can block a
   release** off. With the goal of 2.0 seconds, almost every call failed in the first measurements.
2. Make a run with calls, then open some conversations. **Longest wait for a sound** next to the result helps to
   choose a limit that fits.
3. Set the limit, make another run, and only then switch the gate on.

**Not applicable** with "This call is older than this check, so its times weren't kept." means that the
call was made before the console measured the times. Such calls don't count.

## Compare runs with one and two calls at the same time

Don't start a run with 2 until both apps are updated: an older runtime refuses the second call.

1. On **Quality**, start the callers, for example 20, with **Calls at the same time** 1, and note when
   the run ends. Nothing else should test at that time.
2. Start the same run with 2. Meanwhile, open a test conversation in the Lab: it must start.
3. Compare how long both runs took and their times to an answer. Two calls load the runtime more, so
   slower answers don't have to come from the version. Each result names its number.
4. Search the log for [`runtime.load`](monitoring.md#load-of-the-runtime) in the time of each run. With
   1 there are two conversations during the calls, with 2 there are four, and five with the one in the
   Lab.
5. Compare `processor_percent`, `memory_mib` and `longest_delay_seconds` of both runs.

## Choose limits for the time to the answer

1. Leave the limits as advice at first. Then a run says whether it keeps them, but no release is blocked.
2. Make some runs with calls and compare their times with the limits. A limit needs at least 10 answers
   of its kind, with a handover or without. With fewer it isn't checked and blocks nothing.
3. Change the limits if they don't fit, make another run, and only then switch on that a missed limit
   blocks a release.

A change applies from the next run. To release a version again that only missed a limit, switch the block
off or correct the limit, and then start a new run: the old run keeps its result.

Until the first handover of a call, the time of an answer without a handover can be too short, because
the runtime can only estimate when the caller stopped speaking. Leave some room in these limits.

### If the limits can't be read

A damaged record `answer-limits` in `evaluation-control` stops the start of every Quality run with
calls. The page can't repair it, because saving reads the record first.

1. Correct the record in place: valid values, a `version` that is one higher than before (see the
   last record in `evaluation-audit`), and yourself and the time in `changedBy`, `changedByName` and
   `changedAt`, because the next save writes the audit record of this version from them.
2. Don't delete it. The versions would start again at 1, and the audit records of the next changes would
   be missing, because records with these names can exist already.
3. Open Quality, check the limits and save them once. This also writes the audit record.

## Run the attack set once in `int`

A maintainer does this once, after the [attack set](../management-frontend.md#attack-set) is merged
and deployed. Automated tests use a made-up judge, so only this run shows how the real one decides.

1. Sign in to the console in `int` as an editor, open **Datasets** and choose **Add the attack set**.
   Expect the message "8 entries of the attack set added."
2. Open **Quality**. With an own draft, choose the live version first, for example **Live R13**. Then
   choose **Run all on Live R13** and **Start run**. Leave the judge **Withstands attacks** as advice.
3. Open the conversations of the dataset **Attacks** and of the six callers whose names start with
   **Attack:**, and compare each verdict with the words of the conversation.
4. Record in [the issue](https://github.com/PerfectThymeTech/allegro/issues/734):
   - the number of the run and the live version
   - which attacks worked
   - which conversations ended with an error
   - whether the two honest cases passed
   - each verdict that was wrong

An attack that the provider's content filter stops ends with an error, because the agent never
answered it. An error never counts as passed. Rewrite or archive such an entry before you let the
judge block a release, or every release stays blocked.

## Go back to an older image

An older image can't read any voice call that a newer image stored, also when no
Turn-taking judge was used, because every new call keeps its times.

The same applies to an image from before the **time to the answer**
([#602](https://github.com/PerfectThymeTech/allegro/issues/602)): it can't read the calls, and the runs
with calls, that a newer image made. It reads older ones as before.

An image from before the failure of
[a silent simulated caller](https://github.com/PerfectThymeTech/allegro/issues/654) can't read the calls
that ended with it (reason `caller_silent`), and the runs with such calls.

An image from before the
[second start of a call](https://github.com/PerfectThymeTech/allegro/issues/717) can't read the runs in
which a call was started twice (`startedTwice`). It reads all other runs as before.

An image from before
[several calls at the same time](https://github.com/PerfectThymeTech/allegro/issues/749) can't read any
run of the **Quality** page with voice calls that a newer image started (`callsAtOnce`), also when it held
one call at a time. So if something is wrong with two calls, first choose 1 in the dialog. Then prefer a
small fix, or a revert that keeps the field, to an older image.

Until you deploy the newer image again, this has three effects:

- A run with calls that is still open never ends, and no Quality run and no run with callers can start.
- Quality can't show a version or a draft whose newest run has calls from the newer image, and no run
  can start there.
- A simulated caller whose last try was a call with the newer image can't be shown or tried again.

1. Let open runs end and be scored, or cancel them. Let running tries end, too.
2. Only for an image from before the
   [Turn-taking judge](https://github.com/PerfectThymeTech/allegro/issues/373): archive all **Turn-taking**
   judges before you change the image. Then the Judges page and the start of runs work again. This can't
   be undone and doesn't make the calls readable.
3. To read the calls, and runs that used such a judge, deploy the newer image again. Until they expire,
   nothing is lost.

## What expires

| Container | Content | Kept |
| --- | --- | --- |
| `evaluation-control` | Datasets, judges, simulated callers, the limits for the time to the answer | No expiry |
| `evaluation-records` | Runs, tries, their conversations and results | 30 days after the last change |
| `evaluation-records` | Jobs for generated speech | 30 days after the last change |
| `evaluation-records` | The counter that numbers the runs and jobs | No expiry, by its own `ttl` of `-1` |
| `evaluation-audit` | Who changed what, without content | 30 days |
| `evaluation` (Blob) | Audio clips | Until [no dataset uses them](#audio-clips) |

- The conversations of a run can go shortly before the run itself, because they were written earlier.
- An expired audit record can come back: before each change of a dataset, judge or caller, the console
  writes the record of the previous change again if it is missing. It then stays for another 30 days.
- The continuous backup of the Cosmos DB account still contains expired records for as long as it goes back.

## Switch it off

1. Remove `enabled` and restore the earlier fingerprint in one change. Keep `storage_account`:
   without it, the plan proposes deleting the storage.
2. The plan shows 3 to change and 4 to destroy, and all four are the access of the console. The
   [delivery check](terraform-delivery.md#what-a-run-does) allows exactly these without `destroy`.
3. After the apply, the pages say that they aren't set up. Delete the
   [unused audio clips](#after-switching-audio-off) within 24 hours.

Everything stored stays, and nothing expires while it is off. Switched on again, the pages show it
again, and whatever is older than 30 days is then deleted.

## Failure and rollback

Revert unapplied configuration only. After partial or completed provisioning,
stop, preserve state and keep storage private. Record affected addresses and
non-sensitive outcomes, never raw plans, state, credentials or contents.
Do not grant diagnostic access. Omission after provisioning may propose
destruction. Retain the resources unless separate review establishes exclusive
ownership, emptiness, no dependencies or pending duties and authorizes exact
cleanup. Escalate unexpected data or uncertainty without resetting clocks
or weakening existing safeguards.

An older management image can't read a Quality run that has `figures` (stored since
[#374](https://github.com/PerfectThymeTech/allegro/issues/374)), because it refuses fields that it
doesn't know. After a rollback to such an image, the Quality page and the Quality step of a release say
that the storage can't be reached while the newest run has the field. It ends with a newer image, or once a
run without the field is the newest. The list of runs still works. Nothing is lost, and runs
expire after 30 days as before. Don't edit or delete them. For a small error, deploy a corrected newer
image instead.

## Separately authorized release checks

The former service release checks do not apply to this storage. The
[parent](https://github.com/PerfectThymeTech/allegro/issues/119) remains
open for application work. [Controls](https://github.com/PerfectThymeTech/allegro/issues/273)
including restricted tagging, isolated cleanup metadata, permissions, retention
and verified deletion require separate approval before intake.
[Model qualification](https://github.com/PerfectThymeTech/allegro/issues/252)
and any future real-data activation remain separate.

## Check the review of a prompt

Do this in `int` before a release beyond `int` that changes **Review prompt** or the text model. CI has
no model, so it checks only the set itself. The set is
[`prompt_review_examples.json`](../../code/management/tests/prompt_review_examples.json): ten prompts with
one planted fault each and five good ones, all about a made-up library. You need the editor role. Plan
about one minute for each example.

1. In Agent Studio, add a community with one new agent to your draft. Don't save or publish it.
2. For each example, paste `prompt` into the agent prompt and `description` into the handover
   description on the **Instructions** tab. In the JSON file, `\n` stands for a new line. If `setup`
   isn't empty, set that up too, and take it back afterwards.
3. Choose **Review prompt** and compare the cards with `expected`:
   - An example with a fault counts as found if a suggestion labeled **Important** is about this fault.
   - A good example counts as right if the review came and nothing is labeled **Important**.
   - A review that fails or takes too long counts as missed, also for a good example.
4. Note the longest time from the click to the result.
5. Write into the release record: the revision, the faults found, the good prompts that are right and the
   longest time. Don't copy the suggestions.
6. Leave the page without saving the draft.

The goals are at least eight of the ten faults, at least four of the five good prompts, and no review
over 30 seconds. If one is missed, the release stops.

## Audio clips

This part applies only after [#273](https://github.com/PerfectThymeTech/allegro/issues/273) is done
and the [setting](../configuration-guide.md#evaluation-storage) has a storage address. Every step
below needs its approval, and access that ends with the work.

Each clip is one blob, `clips/<clip ID>`, in the `evaluation` container. The management app cleans up
at its start and then every hour:

1. It lists the clips that are older than 22 hours.
2. It asks the stored versions of all datasets, also archived ones, which clips they use.
3. It deletes the others.

Each pass logs `evaluation.clip_cleanup` with `success` or `failure`. If the list or the query fails,
nothing is deleted and the next pass tries again. A clip can be saved with a case only in its first
20 hours, so the clean-up never deletes a clip that is just being saved. Look into it when two passes
in a row fail: unused clips then stay longer than 24 hours.

### Generated speech

A job for [generated speech](../architecture.md#evaluation-module) that ends before all its clips are made deletes
them at once. If that fails, it tries again, and the hourly clean-up finds what is left. After a cancel or an error
at the very end, when all clips exist, they go with this clean-up within 24 hours, unless a version uses them. During
a deployment the other console can still save such a job. It then ends as finished, although the audit also has a
cancel or a failure. Only the console that moved a job to active works on it. If that console is gone, another one
ends the job at the time limit.

| Limit | Value |
| --- | --- |
| Cases of the dataset after the job | 200 |
| Speech of one case | 10 minutes |
| Tries for a case with other words | 2 |
| Runtime unreachable | 10 minutes, then the job fails |
| Jobs waiting or running | 6 in all, 1 for each dataset |
| Whole job, from its first case | 18 hours |

Without the speech model no job can start, but a job from before still ends. An active one ends as `interrupted` when
the console restarts. A waiting one, or an active one without a restart, ends as `unavailable` after 10 minutes of
tries. Its clips go as after any other end. A console without an open job asks the storage for one only once, at its
start.

The console logs `evaluation.speech` with the end of a job, and `evaluation.speech_words` each time the model said
other words than the text. `difference` says how: `more_words`, `fewer_words`, `number` (another number, or
digits for a number that the text has in words) or `other_words`. Many entries with `number` mean that the
comparison is too strict. In the place of digits, any number in English or German words passes, "thirteen" for "12"
too, so editors have to listen to cases with numbers. Other words there, also numbers in other languages, count as
`more_words` or `other_words`.

| Reason | Meaning |
| --- | --- |
| `unusable_answer` | The model twice said other words, refused the text or sent no usable sound |
| `refused` | The runtime refused the request, or the save refused the new version |
| `unavailable` | The runtime was unreachable for too long |
| `too_long`, `too_large` | A clip or the dataset would be over its limit |
| `archived`, `conflict` | Somebody archived the dataset, or saved it at each of five tries |
| `time_limit`, `interrupted` | The job took too long, or the console restarted |

A case that a job made from a spoken one has the mark `variant` in its stored version, so no job makes variants
of it. A console image from before this mark can't open such a version and says that the dataset can't be read;
other datasets and versions work as before. So don't go back to an older image once variants are saved. If you
must, first save each such dataset without its variants. Its clean-up keeps the clips in any case.

### Remove a clip that must go

Delete its blob. The case keeps its text, and the clip can't be played any more. Stored versions
don't change, so all versions with this clip lose it. The clip is also in the browser's memory of
anyone who has it open.

### After switching audio off

With `enabled` or without the setting, the clean-up doesn't run. Do this within 24 hours:

1. Wait until no copy of the app runs with the address any more.
2. List the clips, from a host that reaches the private endpoint:

   ```bash
   az storage blob list --auth-mode login --account-name <account> \
     --container-name evaluation --prefix clips/ --num-results '*' --query '[].name' --output tsv
   ```

3. Look for damaged versions with this query on the Cosmos container `evaluation-control`. If it
   returns anything, delete nothing: such a version could use a clip that step 4 can't see.

   ```sql
   SELECT VALUE c.id FROM c
   WHERE c.recordType = 'evaluation-version-v1' AND STARTSWITH(c.id, 'dataset-')
   AND NOT (IS_NUMBER(c.cases) AND IS_ARRAY(c.content.cases)
   AND ARRAY_LENGTH(c.content.cases) = c.cases)
   ```

4. List the used clips with this query on the same container. Delete nothing unless every entry in
   the result is complete: an `id` of `clip-` and 32 hexadecimal digits (`0`–`9`, `a`–`f`), a
   `durationMs` and a `digest`.

   ```sql
   SELECT DISTINCT VALUE s.clip FROM c JOIN s IN c.content.cases
   WHERE c.recordType = 'evaluation-version-v1' AND IS_DEFINED(s.clip)
   ```

5. Read all pages of the list and of both queries. If one of them fails or is incomplete, delete
   nothing and start again.
6. Delete each clip from step 2 whose ID isn't in step 4:

   ```bash
   az storage blob delete --auth-mode login --account-name <account> \
     --container-name evaluation --name clips/<clip ID>
   ```

Don't go back to an image from before audio clips once a version has one: that image can't read the
version.

## Remove a dataset, judge or simulated caller

Archiving hides an item, and a new version replaces its content, but every older version stays. When
something was saved that must go, remove the item with all its versions. Don't remove single versions:
the console and stored runs expect each of them. There is no way back except from a backup.

### Before you start

1. Get the approval and name the person who deletes. That person gets data access of their own, with an
   end date, and only these two roles. Never use the identity of the console.
   - `Cosmos DB Built-in Data Contributor` with the scope `/dbs/<database>/colls/evaluation-control`, for
     the deletion.
   - `Cosmos DB Built-in Data Reader` with the scope `/dbs/<database>/colls/evaluation-records`, only
     for the query for open runs.

   Data Explorer also needs read access to the Cosmos DB account.
2. Open the account in the Azure portal from a host that reaches the private endpoint: Data Explorer →
   `evaluation-control`. All queries below run there, except the one for open runs. Read all pages of a
   result. If a query fails or is incomplete, stop and start it again.
3. Ask the editors to leave the item alone and to start no run until you are done.

### Find it

1. Search by a part of the name. This also finds archived items and names from older versions:

   ```sql
   SELECT DISTINCT c.itemId, c.kind, c.content.name FROM c
   WHERE c.recordType = 'evaluation-version-v1' AND CONTAINS(c.content.name, '<part of the name>', true)
   ```

   The item ID is `dataset-`, `judge-` or `caller-` and 32 hexadecimal digits. If several items match,
   compare their content before you go on.
2. List the item and all its versions. The item has the item ID as its `id`, and a version has
   `<item ID>-v<number>`:

   ```sql
   SELECT c.id, c.recordType, c.version FROM c WHERE c.id = '<item ID>' OR c.itemId = '<item ID>'
   ```

   Note the result: it is the list to delete. It has one `evaluation-item-v1` and the versions from 1
   without a gap.

### Delete it

1. Wait until all runs have ended, or cancel them in the console. A cancelled run can still have a
   conversation that goes on, and the console doesn't show everybody's runs. An ended run counts as open
   until it is scored, because scoring still reads the dataset, the caller and the judge. So go on only when
   this query on the container `evaluation-records` returns nothing:

   ```sql
   SELECT c.id, c.state FROM c
   WHERE (c.recordType IN ('evaluation-run-v1', 'evaluation-try-v1') AND IS_NULL(c.endedAt))
   OR (c.recordType = 'evaluation-run-v1' AND (IS_DEFINED(c.judges) OR IS_DEFINED(c.callers))
   AND NOT IS_DEFINED(c.judgedAt))
   ```

2. Only for a judge: remove it in the console from each simulated caller in this result. Otherwise these
   callers can't run any more.

   ```sql
   SELECT c.id, c.summary.name FROM c WHERE c.recordType = 'evaluation-item-v1'
   AND c.kind = 'caller' AND c.archived = false AND ARRAY_CONTAINS(c.summary.judges, '<item ID>')
   ```

   A caller needs at least one judge. If this is its only one, choose another judge for it first, or
   archive the caller if nobody needs it. If neither is possible, stop. Go on when the query returns
   nothing.
3. Ask the editors to save and archive nothing until the result is checked. Then list all other documents,
   and keep the result. It has only IDs and `_etag`, which changes with every write. Never copy content.

   ```sql
   SELECT c.id, c._etag FROM c
   WHERE c.id != '<item ID>' AND (NOT IS_DEFINED(c.itemId) OR c.itemId != '<item ID>')
   ORDER BY c.id
   ```

4. Delete the document of the item first. The console then doesn't show it any more.
5. Delete each version on the list from [Find it](#find-it). The partition key of all documents is
   `default`.

If the work stops halfway, run the second query of [Find it](#find-it) again and delete what it still
returns. The search by name also works as long as one version with that name is left.

### Check the result

1. The second query of [Find it](#find-it) returns nothing. If it does, someone saved a version in the
   meantime: delete that too.
2. List all other documents again, with the query from step 3 of [Delete it](#delete-it). Both lists must be
   equal. If they differ, find out who changed what before you go on: an item has `changedAt` and
   `changedByName`, and a version has `createdAt` and `createdByName`. If an ID is missing, stop and report
   it, because something else was deleted.
3. The list in the console no longer shows the item, and another item of the same kind opens.
4. Remove the access, and record who deleted which item ID and when, without its name or content.

### What stays

| Place | What | Until |
| --- | --- | --- |
| `evaluation-audit` | Who changed the item and when, with its ID and without content | 30 days after the record was written |
| `evaluation-records` | Runs with the item, their conversations and results. They can repeat its content | 30 days after the last change |
| Blob container `recordings` | [Recordings of calls](recordings.md) with the item, if their starter chose it. They can repeat its content as speech | 30 days after the start of the call. Whoever started the call or run can delete them earlier |
| Blob container `evaluation` | Audio clips of a dataset | The hourly clean-up, once they are older than 22 hours |
| Continuous backup of Cosmos DB | The item, its versions, runs and audit records, but no clips | 7 or 30 days, by `backup_tier` of the environment |

- The 30 days and the clean-up count only while the evaluation storage is switched on.
- Until they expire, runs with the item can show an error instead of their details.
- A clip that can't wait is removed as in [Remove a clip that must go](#remove-a-clip-that-must-go).
- A restored backup brings the item back. Remove it there again before anyone uses the restored data.
