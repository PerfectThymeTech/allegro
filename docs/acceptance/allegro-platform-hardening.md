# Acceptance record: Allegro platform hardening (feature 008)

This record holds the results of the int acceptance of feature 008 (T094, T098 to T104, T109). The steps are in
the feature's [quickstart](../../specs/008-allegro-platform-hardening/quickstart.md). The probe details are under
R14 in the [research](../../specs/008-allegro-platform-hardening/research.md#r14-probe-results). Times are UTC.
Context use, quietness and what was heard are the owner's observations. Roles and paths come from the runtime events.

## Current decision

**Accepted on 2026-12-07, with three owner decisions:**

- The waiting sound failed its listening check (T099) and was removed (FR-026 outcome note).
- A6 is waived on int as in feature 007, because int has no reviewed tool.
- The time-limit goodbye run of T101 is waived (see [server-side ends](#t101-server-side-ends-sc-003)).

Every other acceptance task passed on int.

## Deployments (T094, T109)

| Date | Images | Terraform App Environment run | Result |
|------|--------|-------------------------------|--------|
| 2026-12-01 | `sha-1500117f06a4155f6ca4fa429900a6e266a169b3` | 46554310088 | Passed: 30 changes in one apply, the model change to `gpt-6.2-sol` included. The environment check passed, functional journey included. Before the deploy the owner confirmed that no published community had a blank description. The first plan (run 46547401258) was refused by the delivery script's replace guard, which #76 fixed. |
| 2026-12-01 | `sha-4a68de410781798c13565bf066f4ebf36de887d7` | 46694841728 | Passed from the renamed repository (T109), see [rename](#rename-t107-to-t110-sc-007) |
| 2026-12-03 | `sha-45970809d4424814b8e7f42edff4a4656690feca` | 47001841219 | Passed: fixes for `ws`, `minimatch` and BusyBox |
| 2026-12-04 | `sha-eb0041ee96089abc62be5934258eacf7c0b945b8` | 47327293063 | Passed: answer hold after a remark (T111) |
| 2026-12-05 | `sha-7bdb65655c9e5c9bf8e96c0508a1ffa0e5adad7e` | 47572411978 | Passed: waiting sound removed (T099). T100, T102 and T103 ran on these images. |
| 2026-12-07 | `sha-361a99eab8e2171cc95bf4913d56feb31e58e39c` | 47805180221 | Passed: only audible output keeps a call busy (T113) |
| 2026-12-07 | `sha-3d585e3ad303d7553d425da22de721312fb3670e` | 47892557523 | Passed: idle goodbye 3 s before the idle limit (T114). Runtime revision `ca-caller-int-runtime--0000045`, management revision `ca-caller-int-management--0000044`. |

## Probes (T002, T003, T098, T099)

| Probe | Date | Result |
|-------|------|--------|
| P1, `gpt-6.2-sol` compatibility | 2026-12-01 | Passed: 10 of 10 calls accepted. First output p50 0.834 s and p90 1.134 s, against 3.1 s and 11.6 s for 6.1. The model was kept. |
| P2, Python 3.15 on GitHub runners | 2026-12-01 | Passed: every CI job on 3.15; no application fell back to 3.14 |
| P3, remark and goodbye timing (T098) | 2026-12-01 | Passed on the rerun (the probe now times speech by the transcript). First remark at 3.0 to 3.2 s in 6 of 6 waits. Cue to first word 0.50 to 0.77 s. No remark repeated. German remarks were German in 5 of 6. Goodbye spoken within 4.5 s, the fallback within 1.5 s. No constant changed. |
| P4, waiting sound (T099) | 2026-12-03 to 2026-12-05 | Failed. The first sentence gave no audible sound. The more specific sentence of T112 stopped GPT-Live from hearing the caller. The sentence was removed from the shipped voice instructions (R11). |

## Acceptance runs

### T100 failure release (SC-001, SC-002)

2026-12-07, 10:33 to 10:41, images `sha-7bdb6565…`. Each run used the same sign-in, and a new test of the same
kind was started right after the failure.

| Run | Mode | Failure | New test within 30 s, not refused | Slot release |
|-----|------|---------|-----------------------------------|--------------|
| 1 | Voice | Closed tab | Yes | Clean stop through the management relay; no slot left held |
| 2 | Text | Closed tab | Yes | Clean stop through the management relay |
| 3 | Voice | 20 s network loss | Yes | Clean stop through the management relay |
| 4 | Text | 20 s network loss | Yes | Clean stop through the management relay |
| 5 | Voice | Runtime revision restart at 10:37:40 | Yes | `test.slot`: failure `browser`, by `close`, 0.86 s |
| 6 | Text | Runtime revision restart at 10:39:45 | Yes | `test.slot`: failure `restart`, by `close`, under 0.001 s |

**Result:** passed, 6 of 6. The slow-slot-release alert query over 10:30 to 10:45 returned 0.

### T101 server-side ends (SC-003)

| Attempt | Images | Result |
|---------|--------|--------|
| 1, 2026-12-07 01:08 | `sha-7bdb6565…` | Failed: the call stayed open after the answer until it was stopped. GPT-Live streams silent audio all call long, so the session never listened. Fixed by T113. |
| 2, 2026-12-07 11:22 and 11:25 | `sha-361a99ea…` | Failed: both calls ended at the idle limit without a goodbye (`live_unavailable`, `session_expired`). With int's 1 s clock skew the gates refuse from 1 s before the limit, exactly when the goodbye was due. Fixed by T114. |
| 3, 2026-12-07 18:56 to 18:57 | `sha-3d585e3a…` | **Passed.** Idle timeout 30 s; one question by voice, then silence. The wait (5.8 s) had one remark at 2.5 s and no goodbye. The idle goodbye began at 18:57:34, 35 s after the answer started. `test.session.end` at 18:57:41: `inactivity`, `success`, goodbye `delivered`, `cancelled_wait` false, `goodbye_seconds` 7.0. The owner heard the whole goodbye, and the call ended without an error message. |

Routing handed the opening-hours question to Goodbye itself (`lifecycle`, 18:56:57). Goodbye then answered the
question and later spoke the idle goodbye.

**Time-limit goodbye and slow request at the end: waived by the owner on 2026-12-07.** A manual 10-minute call
with a slow request at 9:25 was too tedious to run by hand. The owner wants a later feature to add an automated
voice caller for such tests. Until then the behavior is covered by the automated tests:

- `test_the_time_limit_goodbye_cancels_the_open_request_and_drops_its_answer` in
  `code/backend/tests/integration/test_voice_session_end.py`: goodbye 25 s before `expiresAt`, the open request
  cancelled, the "could not finish" fallback, `ended` `time_limit`.
- `test_a_server_side_end_cancels_the_remarks` in `test_voice_wait_feedback.py`.
- `test_a_long_wait_and_answer_never_reach_the_idle_limit` in `tests/unit/test_listening_state.py`: no idle
  goodbye during a wait or an answer.

### T102 waits (SC-004)

2026-12-07, 01:01 to 01:04, images `sha-7bdb6565…`, no waiting sound. One voice test with three long requests,
the third in German.

| Wait | First remark | Remarks | Answer spoken |
|------|--------------|---------|---------------|
| 11.4 s | 2.5 s | 1 | Yes |
| 2.9 s | 2.5 s | 1 | Yes, held about 2 s until the remark was spoken (T111) |
| 3.2 s (German) | 2.5 s | 1, in German | Yes, in German |

**Result:** passed. The longest gap without speech was under 9 s (the 11.4 s wait, remark at 2.5 s). No wait
reached 12.5 s, so the 10 s repeat is covered by P3.

### T103 model, feature 007 set A1 to A9 (SC-005)

2026-12-07, images `sha-7bdb6565…`, with the feature 007 synthetic configuration:

- Billing: Billing Desk, then Order Status.
- Technical Support: Tech Desk, then Device Repair.
- Archive: not routable.

"Announce agent changes" is off. Text turns are separate requests, so the times of a text run span several
requests.

| ID | Mode | Expected destination | Destination reached (path), time | Context used without asking | Quiet | Ended without `work_deadline_exceeded` |
|----|------|----------------------|----------------------------------|-----------------------------|-------|----------------------------------------|
| A1 | Voice | Order Status | Order Status (routing, peer), 02:32; Routing asked twice to clarify the opening | Yes | Yes | Yes |
| A1 | Text | Order Status | Order Status (routing, peer), 02:34 | Yes | Yes | Yes |
| A2 | Voice | Tech Desk (direct) | Tech Desk (direct), 02:32 | Yes | Yes | Yes |
| A2 | Text | Tech Desk (direct) | Tech Desk (direct), 02:34 | Yes | Yes | Yes |
| A3 | Voice | Billing Desk (routing) | Billing (routing back, then routing), 02:33 | Yes | Yes | Yes |
| A3 | Text | Billing Desk (routing) | Billing (routing back, then routing), 02:34 | Yes | Yes | Yes |
| A4 | Voice | The agent handling the delegation | Billing (routing), 10:08; Routing asked once to clarify | Yes | Yes | Yes |
| A4 | Text | The agent after Routing's question | Billing (Routing asked first, then routing), 10:09 | Yes | Yes | Yes |
| A5 | Voice | The next agent that answers | Billing (routing), 10:11; the same agent answered after the interruption | Yes | Yes | Yes |
| A5 | Text | The next agent that answers | Billing (routing), 10:10; the same agent answered the follow-up | Yes | Yes | Yes |
| A6 | Voice | Order Status, lookup not repeated | Not run: no reviewed tool on int (waived as in feature 007) | | | |
| A6 | Text | Order Status, lookup not repeated | Not run: no reviewed tool on int (waived as in feature 007) | | | |
| A7 | Voice | No handover; explanation | No handover (Routing explained), 10:12 | Yes | Yes | Yes |
| A7 | Text | No handover; explanation | No handover (Routing explained), 10:13 | Yes | Yes | Yes |
| A8 | Voice | Tech Desk, not Billing | Tech Desk (routing), 10:27; Routing asked four times to clarify first | Yes | Yes | Yes |
| A8 | Text | Tech Desk, not Billing | Tech Desk (routing to Billing, then direct), 10:23 | Yes | Yes | Yes |
| A9 | Voice | Order Status, corrected fact | Order Status (routing, peer), 10:28; Routing asked twice to clarify first | Yes | Yes | Yes |
| A9 | Text | Order Status, corrected fact | Order Status (routing, peer), 10:24 | Yes | Yes | Yes |

**Result:** passed, 16 of 16 runs, with no `work_deadline_exceeded`.

- The clarification rounds of A8 and A9 by voice match feature 007, where A8 needed three and A9 two.
- "I'm still checking" was the new wait remark, not a handover announcement.
- In A1 and A9 by voice, Order Status reported its lookup as failed, because int has no order tool. That ended the
  wait as `failed`, and its answer was spoken.

### T104 descriptions and name (SC-007, SC-008)

2026-12-03, about 09:24, images `sha-45970809…`. Passed:

- "Allegro" shows on the sign-in page and every management page, and the old name appears nowhere.
- Publishing with a cleared community description was refused, with a message naming the community. The draft was
  discarded.
- `check_product_name.py` passes.

## Evidence queries

These are the queries of [observability.md](../../specs/008-allegro-platform-hardening/contracts/observability.md#queries-for-the-success-criteria).
They ran over the whole acceptance period, from 2026-12-03 09:00 to the end of the T101 run on 2026-12-07, in the
`log-caller-int` workspace.

| Criterion | Query result |
|-----------|--------------|
| SC-001 / SC-002, `test.slot` | 9 releases, all by `close`, none by the sweep, the slowest 0.86 s: `browser` 2 (max 0.86 s), `restart` 3 (max under 0.001 s), `live_connection` 1 (0.74 s), `other` 3 (max 0.78 s) |
| SC-003, `test.session.end` | 1 `inactivity` with goodbye `delivered` (T101 attempt 3). There are no `time_limit` events, because that run was waived. |
| SC-004, `test.wait` | 43 waits ended by `answer`: p90 first remark 2.501 s, 0.53 remarks on average, the longest wait 13.6 s. 2 waits ended `failed` (A1 and A9 by voice, see T103). |
| SC-005 | 0 `work_deadline_exceeded` and 0 `refused_budget` in the runtime logs |

## Slow-slot-release alert (Constitution VII)

The alert `alert-slow-slot-release` in `rg-caller-int-apps` is set up as follows:

- It is enabled with severity 2.
- It is evaluated every 5 minutes over a 15-minute window and fires when the count is above 0.
- It uses the action group `ag-caller-int`.
- Its description names the owner and links to the
  [monitoring runbook](../runbooks/monitoring.md#slow-slot-release).

The alert query returned 0 over the T100 runs (10:30 to 10:45 on 2026-12-07) and 0 over the whole acceptance
period, so it did not fire.

The action group's delivery was shown earlier:

- The owner received the test notification on 2026-11-11 (see [int environment](int-environment.md)).
- A temporary condition fired three times through `ag-caller-int` on 2026-11-26 (feature 007, T089).

## Rename (T107 to T110, SC-007)

- **T107, 2026-12-01:** the credential `marvinbuss-allegro-environment-int` was added to the deployment identity.
- **T108:** the repository was renamed to `marvinbuss/allegro`. The repository ID (1430241032) and the owner ID
  (34542414) are unchanged, and the old address redirects.
- **T109:** from the renamed repository, Foundation CI run 46693860390 and Publish Images run 46693860517 on
  `main` passed. Both images pull anonymously. Terraform App Environment run 46694841728 signed in with
  `repo:marvinbuss@34542414/allegro@1430241032:environment:int`, applied and passed the environment check. The
  runbook link of the alerts opens.
- **T110:** the old credential `marvinbuss-caller-ai-environment-int` was removed.

## Dependencies and security (SC-006)

Foundation CI run 47888566442 and Publish Images run 47888566505 on `main` (`3d585e3`) passed. These include the
dependency and image audits.

The only open exceptions are the two owner-approved `minimatch` (Moderate) gaps. They expire at
2026-12-14T00:10:20Z; see [security](../security.md).

## Follow-ups

- An automated voice caller to run voice acceptance such as the time-limit goodbye (owner request, a later feature).
- Renew or resolve the `minimatch` exceptions before 2026-12-14T00:10:20Z.
- Voice delegations still often get "please clarify" rounds from Routing's clarity check, as in feature 007.
