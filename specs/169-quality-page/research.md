# Research: Quality page

Read against `main` and the branch of [#457](https://github.com/PerfectThymeTech/allegro/pull/457).

## Decisions

| Decision | Reason | Not chosen |
| --- | --- | --- |
| A Quality run is a normal run with a mark | Queue, cancel, restart, scoring and counting exist and are tested | A record of its own: a second queue and a second counting |
| The copy of #347 with a longer life | Check, fingerprint, content endpoint and tool rule exist | Copying the draft into the run: the runtime would need a new way to read it |
| 24 hours as a second fixed value of the copy's expiry | The storage deletes it even after a crash, without a timer of ours | Renewing 15 minutes again and again: needs a job, and a crash loses the run |
| The run keeps names of the draft's agents and tools | Scoring still needs them after the copy is gone | Keeping the copy until all scores are there: an unpublished draft would stay longer than decided |
| Delete the copy before the run is settled | Every end of a run passes there, and unsettled runs are tried again after a restart | Deleting it where a run ends: a cancel with nothing running takes another way |
| Owner rule in the one read of `EvaluationRuns` | Every page follows it, also Judges | A check in each page: one is forgotten sooner or later |
| The list leaves out runs of others in the query | A list entry has no field for who started it, and the limit of 50 stays right | Filtering afterwards: shorter lists and a new field for everyone |
| The Conversations page leaves out conversations of runs on drafts, for everyone | Q1 gives them to the owner alone. The record doesn't say who started the run | A filter in the runtime: it should learn only the permit. Showing them to the owner there: needs the run for every row |
| Compare the fingerprint `policyHash` | It covers the content and not the layout, so moving a box doesn't make a result out of date | The ETag of the draft: every save would |
| The runtime allows `origin` and `revision` together | It is the only thing that refuses it today; reading and comparing the content exist | A new origin for drafts: records and filters would change |
| Move the shared parts first, as their own commit | The unchanged tests of #457 prove that the page stays the same | Copying them, or changing them together with the new page |

## Findings

- **Three places compare with the live version** in `services/evaluation_runs.py`: before the next
  conversation, when one is taken, and when its state is written. Missing one of them would stop a draft run
  or skip its conversations.
- **Three methods read the store directly**: `Judging.conversations` for the list to try a judge on,
  `Judging.attempt` for the try, and `CallerRuns._found` for a conversation and a cancel. They must go through the owner rule too.
- **`_start` checks for a second run with the query of Latest run.** Once that query leaves Quality runs
  out, the check needs its own.
- **The shared draft check drops the problems**: `RevisionChoices` answers only "rejected". The page has to
  name them, so the answer must carry them.
- **Only the test host has drafts.** `composition.py` gives the live app no copies: not for the content
  endpoint, the tool rule or Test Lab. #347 decided that, and it stays.
- **A conversation can't outlive its copy.** The engine looks at the run before every turn, so after the
  stop with 10 minutes left a running conversation ends within one turn.
- **The store refuses a second run with callers**, but a Quality run may hold only cases. So the check asks
  for the mark too. The counter's ETag already decides when two start at once.
- **The newest runs with callers** are found by one query for the Simulated callers page. It must leave out
  Quality runs, or **Latest run** would show one.
- **A cancelled run can end without the engine**: with nothing running, `cancel` ends and settles it. The
  deletion of the copy therefore belongs to settling.
- **A broken case is an error for every judge that fits cases**, also for **Correct handover** when the case
  expects no agent. #167 left this to #169. It stays: errors never count as passed.
- **The Conversations page shows no text**, but time, outcome, handovers and tools of every conversation, to
  editors and testers. Its records name the revision and the origin, so the ones of runs on drafts can be
  told apart. No other page lists evaluation conversations.
- **The runtime answers `upstream_unavailable` when it can't read the copy**, the same as when the live
  configuration can't be read. The engine waits on it before the first turn, so a short outage doesn't make
  200 errors.
- **A copy is read at every turn** and at every tool call, always with the check of its expiry.

Nothing is left to clarify.
