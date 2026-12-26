# Implementation Plan: Run many test conversations by themselves

**Branch**: `copilot/feature-console-v2-evaluation-runs` | **Date**: 2026-12-26 | **Spec**: [spec.md](spec.md) | #126

## Summary

Add an engine to the management app: run formats, one store class over the existing
`evaluation-records` and `evaluation-audit` containers, and one module that starts, reads and
cancels runs and works them off in one background task. It talks to the runtime with the text client
of the Test page. The signed text permit gets one optional field, so that the runtime can mark the
conversations. The engine exists only when `CALLER_EVALUATION_STORAGE` is `enabled`, which no
environment sets.

Evidence: {"track": "high-risk", "reason": "intentChanged, interface, data, security, privacy", "required": ["spec", "ledger", "scope", "expected outcome", "acceptance scenarios", "plan", "rationale", "checks", "research", "data model", "quickstart", "contract", "compatibility", "integrity", "transition", "impact", "rollout", "success and failure checks", "recovery", "tasks", "current scope"]}

Rationale: Enhanced (high-risk in the harness), because the signed permit between the two apps changes and runs store who started them. It changes no role, grant or infrastructure. It is reversible: nothing uses it until #273 switches the setting on.

Checks: the targeted tests in [quickstart.md](quickstart.md) for the limit of three, a full runtime, restart, cancel, a changed revision, roles, the permit and the missing setting, then the required CI jobs.

Impact: none in any environment on merge. The runtime understands one more permit field, which nobody sends. Once switched on, runs use up to three of the five slots and cause model cost.

Rollout: the runtime must be deployed before the setting is switched on, because an older runtime refuses a permit with the new field. #273 switches it on, after the reviews below.

Success and failure checks: tests prove that no container is opened, no task starts and the fingerprint is unchanged without the setting; that an invalid setting stops the start as today; that upgrade and rollback change nothing; and that today's permits stay byte for byte the same.

Recovery: remove the setting and restore the reviewed fingerprint from before. Stored runs stay as they are; if the setting returns, items that had started fail and the others continue. To undo the code, switch the setting off first, then revert the pull request. Nothing reads the stored runs then.

## Technical Context

Python 3.15, Reflex, Pydantic, httpx and the async Azure Cosmos SDK, all already in use. No new
dependency. Tests use pytest with in-memory containers and a fake runtime. The app runs as one instance.

## Constitution Check

Checked before and after design; no violation.

- **I, IV, VIII**: existing apps and containers. No Terraform change and no new service.
- **II**: every operation checks the role before it reads. The runtime trusts only the signed
  field. Logs, metrics, refusals and audit records hold no content.
- **III**: `docs/architecture.md`, `docs/conversation-endpoints.md` and
  `docs/configuration-guide.md` change with the code.
- **VI**: runs, items, time and pauses all have fixed limits. A full runtime slows a run down. No
  turn that may have begun is sent again.
- **VII**: one log line with number, state and counts at the end of a run. Storage failures count in
  the existing metric.
- **IX**: tests come first in each task, for normal, boundary and failure paths.
- **X**: Enhanced, with the disabled-increment exception under *Risks and deferred reviews*.
- **XI**: Copilot decided the clarify answers under the maintainer's standing instruction, and
  they are marked so. Implementation waits for approval.
- **XVI**: no queue abstraction, no registration of executors, no route, no new setting.
- **XVII, XVIII**: no screen and no agent behavior changes.

## Design

**Operations** (`services/evaluation_runs.py`). They take the `Actor` of #119 and refuse with
its `EvaluationRefused`. No route is needed: #167 and #169 call them in the same app.

| Operation | Role | Result |
| --- | --- | --- |
| `estimate(actor, datasets)` | editor or tester | conversations and approximate seconds |
| `start(actor, datasets)` | editor | the new run |
| `cancel(actor, number)` | editor | the run; a stopped or ended run stays as it is |
| `runs(actor)` | editor or tester | the newest 50 runs with counts, without items |
| `run(actor, number)` | editor or tester | one run with its items |
| `answers(actor, number, item)` | editor or tester | the answers of one item in order |

`datasets` is a list of dataset ID and version. Refusals:

| Case | Code | Problem |
| --- | --- | --- |
| Role missing | `forbidden` | none |
| Unknown run or item | `not_found` | none |
| Six runs that haven't ended, or more than 200 items | `limit_reached` | none |
| No dataset, the same version twice, or a version that is unknown, archived, empty or has a case for voice only | `invalid` | dataset ID and version, with `empty`, `duplicate`, `not_found`, `archived` or `voice_only` |
| Storage or live revision can't be read | `unavailable` | none |

**Estimate**: one greeting plus the turns of each case, times 10 seconds, divided by three. The 10
seconds are a rough constant between the target for a greeting (5 s) and the time limit for the work
of a turn (20 s).

**Background task**. It starts and stops like the expiry of recordings and holds three workers, one
per technical caller `evaluation-1` to `evaluation-3`. So more than three items can't run. A new run
wakes it; otherwise it looks every 5 seconds.

1. On start, fail every running item as `interrupted`.
2. Take the oldest run that hasn't ended.
3. Each worker takes the next waiting item, stores it as running **before** the first request, and
   sends the greeting request and then the turns in order. Every answer is stored before the next turn.
4. Before each item, before every attempt to send a turn, and before an item counts as finished,
   compare the live revision and read the state of the run. If the run was cancelled or stopped, the item ends as cancelled.
5. When no item waits or runs, store the end of the run and its audit record.

If a change of the run can't be stored, the task tries again with the pauses below and sends nothing
until it is stored. If an answer can't be stored, the item fails as `not_stored`.

One lock covers every change of a run. The check before a turn takes it too, so no turn starts
after a cancel has returned.

**When an item waits instead of failing** (FR-005):

| Moment | Waits | Fails |
| --- | --- | --- |
| Greeting request, before its first event | `capacity_unavailable`, `upstream_unavailable`, no connection, or a 503 without the runtime's own error | any other refusal: `refused` |
| Later turn, before its first event | reason `capacity_unavailable` or `manager_busy`, or no connection | anything else: `conversation_broke` |
| After the first event of a request | never | `conversation_broke` |

A 502 or 504 can also come after the runtime began to work on the request, so it never leads to a
second try. Pauses are 5, 10, 20, 40 and then 60 seconds. When the greeting request has to wait, the item goes
back to waiting. A later turn waits inside the item and its 10 minutes (`time_limit`). If no item
runs, and none could start for 60 minutes since the run became active or an item last started, the
run stops with `no_item_started`.

**Text client**. `TextRelay` sends a turn and checks the answer in a function that is tied to the
browser connection. That part moves into one module function, which yields the checked events; the
Test page and the engine both use it. The Test page behaves as before, which its existing tests prove.

**Permits**. Each item gets one `StartPermit` for its technical caller, in text mode, with the origin and
a lifetime of a little over 10 minutes. As on the Test page, `TurnPermits` makes a fresh permit from it
for every turn, which is valid for 30 seconds and can be used once.

**Origin**. See [the contract](contracts/text-start-permit.md). The runtime passes the origin of
the verified permit to the conversation record that #182 adds. This part starts once #182 is on `main`.

**Shared files beyond the issue's list.** The issue names `composition.py` and `settings.py`; the
answer to Q1 adds the permit. `settings.py` doesn't change. Also needed: `live.py` builds the
store, `adapters/azure_clients.py` allows the container `evaluation-records`, and
`adapters/text_relay.py` gives up the function above, because the alternative is a second text client.

## Risks and deferred reviews

| Risk | Answer |
| --- | --- |
| The app stops between storing an item as running and its first request | The item fails as `interrupted` although it never started. The other order could run a conversation twice |
| During a deployment, two instances overlap for a short time | Items are taken with the ETag of the run, so none runs twice. The runtime allows one conversation per technical caller, so three stays the limit. A running item that no worker holds and that is older than 12 minutes also fails as `interrupted` |
| The runtime refuses every item for a lasting reason | Every item fails as `refused` and the run ends. The counts show it |
| A person can't get a slot | Three of five slots at most. Two stay free for people |
| Someone else uses the origin or a technical caller | Only the management app can sign permits, and user IDs from Entra are never `evaluation-1` |
| Name and ID of the starter have no expiry | Accepted for this increment (Q5). #273 sets one before switching on |
| Cost | None on merge. Once on, at most 1,200 conversations can be active or queued |

**Deferred with the approval of this plan**, both to #273, which @marvinbuss owns: the independent
privacy review of the stored starter and answers, and the independent security review of the new
permit field. He names the reviewers; owning the issue isn't reviewing it. Until both are recorded
there, nobody sets `CALLER_EVALUATION_STORAGE` in an environment, grants an identity access to
`evaluation-records`, or writes data to it. Reviews of the pull request aren't deferred.

**Why it is inactive everywhere:** the setting is absent, so no container is opened, no task starts
and no permit has the new field. Terraform doesn't know the setting, and no app identity has a grant
on the container.

## Project Structure

```text
code/management/management_app/
├── models/evaluation_runs.py          new: formats, states and limits
├── adapters/evaluation_run_store.py   new: Cosmos documents
├── services/evaluation_runs.py        new: operations and background task
├── adapters/text_relay.py             one part moves into a function
├── adapters/azure_clients.py          one container name
├── models/test_session.py             one optional permit field
└── composition.py, live.py            wiring
code/backend/src/caller_runtime/
├── domain/conversation.py             one optional permit field
└── services/admission.py, services/conversation_policy.py   origin of the record, after #182
code/management/tests/, code/backend/tests/, code/contracts/   tests and the shared permit vector
docs/architecture.md, docs/conversation-endpoints.md, docs/configuration-guide.md
```

## Complexity Tracking

None.
