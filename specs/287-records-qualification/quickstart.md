# Offline acceptance rehearsal

For implementation and review, not evidence of a completed run. Use a
disposable offline checkout with prepared locked tools and backend
environments, synthetic inputs and fake Actions, registry and Terraform
interfaces. No cloud credentials, live state, publishing or apply.

1. For T007 and again for T009, record the full #182 and #291 SHAs and
   integrated tree ID in the PR. Link the review of #182's test-only exporter
   and the passing [contract tests](contracts/qualification.md) at that exact
   #182 pin, and confirm the pin carries the recorded #118 amendment to the
   3 ms turn budget. Check the combined sources against that pin. Missing proof,
   unresolved conflict or a changed pin stops integration. Do not execute
   PR code in trusted delivery.
2. From that root run the planned checks on the combined tree:

   ```sh
   uv run --offline --project code/tools --locked pytest code/tools/tests/test_records_qualification.py code/tools/tests/test_terraform_delivery.py
   uv run --offline --project code/tools --locked python code/tools/scripts/run_pester.py
   uv run --offline --project code/backend --locked pytest code/backend/tests/load/test_record_capacity.py
   ```

   Run #182's full required checks unchanged in ordinary CI. Report a timing
   failure as such; it still blocks under the old gate. Do not use an
   expected refusal to turn a required failure green.
3. Inspect decisions and fake effect counts:

   | Case | Expected |
   | --- | --- |
   | Every environment including `int`, absent/false, fresh, upgrade and safe rollback | Same behavior and audio, no new metadata effects; retain existing state |
   | Invalid setting, unknown state, destructive diff, changed grant, parity or loss mismatch | Block; no mutation |
   | Valid fixture exactly at both limits (3,000,000 ns/turn, 100,000 ns/frame) | All 20 groups pass offline; no activation without a matching production-representative result and subsequent owner authorization |
   | One turn median at 3,000,001 ns; another at 2,000,000 ns (over the former 1 ms limit) | The first is rejected, the second accepted |
   | Empty production-representative policy entry or unregistered format | Refuse activation with `measurements`; zero enabling effects |
   | No production-representative result, one for another digest or projection, or a run without an approved non-self environment review | Refuse activation with `provenance`; zero enabling effects |
   | Production-representative result (verifier double) with, on both sides of every pair, the candidate's digest serving all traffic and projections `v1` equal except the records setting; passing isolation evidence; and Linux results in all five modes and both boundaries with every per-pair rule met | Gate passes; activation still needs the owner's decision |
   | Same result but echoing inputs without observed values, a projection or digest mismatch, traffic below 100%, a shared state, identity, permit key, data store or endpoint with `int`, a group role assignment, unconfirmed cleanup or a missing mode | Refuse with `provenance` or `measurements`; zero enabling effects |
   | Every timing inside the limits, but one pair with a parity mismatch, losses unequal to reported drops, a healthy loss, failed drain or recovery, or disabled-side record writes | Refuse with `measurements`; zero enabling effects |
   | Disabled side unread at start or end, on another digest, below 100% traffic, with recording on or with any other projection difference; or a side that changes between its reads | Refuse with `provenance`; zero enabling effects |
   | Matching projection `v1` but an endpoint missing, unresolved, outside the target's scope or owned by `int` at any read | Refuse with `provenance`; projection never proves isolation |
   | Native report whose measured inputs differ from the candidate, or that carries delivery proof fields | Refuse; the verification run, not the report, binds settings, audience and return-to-off proof |
   | Delivery to a declared isolated test target through a normal route | Refused; only the policy-named workflow may use it |
   | Provisioning candidate creating exactly the declared set, with the owner's provisioning decision | Runtime stays off; only the declared set is created; no qualification needed |
   | Provisioning candidate without a decision; with an extra resource, a deletion, an audience or runtime-setting change; with an empty declared set; or combined with enabling | Derives provisioning off, or refuses with `state`; nothing created |
   | Enabled, with a declared member missing (including one still in stored state), all missing, or one changed or unreadable; with and without a provisioning decision | Applies only the runtime-only stop plan, confirms the stop, creates nothing in the set and ends with `state` |
   | Not enabled, same incomplete set | With a new decision on a commit with the setting off: creates only the missing members. Without one, or with a changed member: refuses with `state`; nothing created |
   | Candidate whose runtime depends on the declared set, so its runtime-only stop plan lists a member | Refuse activation with `state` |
   | Empty F3 reconciliation entry | Refuse activation with `authorization` |
   | Change one sample group, job, digest, revision, policy or target; skip a required check | Reject; no substitution by fixture, tag or old approval |
   | At plan and again before apply: omit a route, authorize only a subset, or change a route without changing its audience label | Deny with zero effects; only exact verified coverage of the full runtime audience can pass |
   | #182's single-switch candidate; an enabling plan that creates, imports, deletes or grants a records resource | Refuse activation with `state`; zero enabling effects |
   | First activation with an image change, enabled upgrade or rollback, redelivery with a new decision | Enabled and off plans differ only by the runtime setting; proof passes, then only the authorized plan reaches fake apply |
   | Enabled state, return to off by the one runtime setting, including when the Graph read fails | Non-destructive off plan applied before the run ends with its refusal code; needs no qualification |
   | Activation-candidate commit (one environment, digest pin) without a current matching decision | All required checks still run; delivery derives off; unrelated `app_environment` and `bootstrap` deliveries proceed |
   | While enabled: add a group or service principal assignment, a previous permit key, a wider CIDR, or an NSG, route or DNS change, including during an apply; or the Graph read fails | Every checkpoint of any root ends with `drift` or `authorization` and enters the stop path: `app_environment` plans off and applies it, or refuses before apply; `state` and `bootstrap` refuse |
   | An on-apply that partly fails or whose post-apply check fails | Environment counts as enabled with no baseline; `state` and `bootstrap` refuse and the stop path applies |
   | A stop whose apply fails or whose off revision doesn't take all traffic | Ends with `drift`; still enabled while an on revision serves traffic, so `state` and `bootstrap` refuse; the runbook re-dispatches or escalates |
   | Enabled redelivery with the same audience | Passes its post-apply check and becomes the next baseline |
   | Plan-only `expect_no_changes` run while enabled | Passes with `records-off-pending` if the only change is the proven return-to-off difference; any other change fails |
   | A failed read of the live runtime setting | Counts as enabled; rechecks run against the baseline |
   | Enabled redelivery selecting a summary whose audience differs from the baseline | Derives off; zero enabling effects; audience changes need a stop and re-activation from off |
   | Fresh environment or removed `app_environment` (runtime absent from readable state and live read) | Not enabled; `bootstrap` and `state` proceed normally |
   | Identity script run while the checked-in setting is on; a `state` or `bootstrap` run during an enabling apply or a pending stop | Script refuses before any write; runs queue in the environment concurrency group and none is cancelled |
   | Every route, enabled upgrade or rollback, replay and drift after review | Only the verified, then authorized, unchanged simulated plan reaches fake apply; zero effects on refusal |
   | Missing control or integrated proof | Keep original timing requirement, stop promotion and reverify |

4. Follow the [runbook decision](spec.md#clarifications) through refusal,
   preservation and safe return to off. Record run links, pins, route
   inventory, outcomes and outstanding owner evidence in ledger history.
   Public records hold only checked-in identifiers, fingerprints, fixed codes
   and links; keep resolved principals, assignments and state privately.
   Separate simulated results from actual qualification and live evidence.
