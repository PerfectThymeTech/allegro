# Evidence and decisions

These are review records and bounded CI artifacts, not a new application
store. No caller identities, media, content, secrets, raw plans or state
in reports. Expiry or loss of a required record means no proof.

| Record | Identity and evidence | Authority |
| --- | --- | --- |
| Inactivity | Integrated revision, required run IDs, environment inventory, default/effective values, fresh and existing-state comparisons, unresolved differences | CI and @marvinbuss; unresolved or missing means stop |
| Activation policy | `.github/records-activation.json`: activation owner's numeric GitHub ID, the accepted production-representative workflow and result schema (empty until plan F4) and, per environment, the reach sources listed in the [plan](plan.md#qualification-and-activation-us2-fr-005009) | @marvinbuss; anchored by merge control on `main` (CODEOWNERS only requests review); any change invalidates evidence and decisions |
| Candidate | Repository, runtime source SHA and immutable image digest from the same publisher receipt (event, ref, commit, run, pushed digest and registry readback digest), deployment SHA, effective configuration fingerprint, environment, full runtime audience, qualification policy revision, return-to-off proof | Derived independently in trusted delivery; compare all fields, never a tag alone |
| Full runtime audience | Target runtime identity and canonical fingerprint of every activation-policy reach source: public access and CIDRs, workload audience, role and principal, permit issuer and key IDs including previous keys, bootstrap network, NSG, routes and DNS, and directory app-role assignments (groups and service principals, including the deployment identity) | Trusted delivery resolves them from plan, state and the existing Graph read at every plan, apply and post-apply check while enabled or enabling; group and principal granularity, no member identities or dispatch-supplied labels |
| Return-to-off proof | The candidate's enabled and off configurations, planned against the same current state, differ only by the runtime setting changing in place; neither deletes, imports, hits `prevent_destroy`, or creates or grants a records resource | The plan-only verification run before authorization, rechecked at the decision's plan; failure refuses activation with `state` |
| Qualification | One candidate, one protected verification run and attempt, publisher and native job IDs, artifact IDs and digests, completion time, conditions and measurements per [contract](contracts/qualification.md), against 3 ms per turn and 0.1 ms per frame | Runtime and infrastructure owners; verifier recomputes, never accepts a supplied verdict |
| Production-representative qualification | The same image digest and configuration fingerprint, the protected run and result format named by the activation policy, completion time and outcome against the same limits | #118's owner defines and separately authorizes the run and adds its verifier with the policy entry (plan F4); #287's gate refuses with `measurements` for an empty entry, an unsupported format or a binding mismatch |
| Authorization | Verified result identity, verified production-representative result identity, candidate, environment, full runtime audience, explicit owner decision, dispatch ID, numeric actor ID and timestamp | @marvinbuss only, after verification, single delivery attempt |
| Apply | Authorization binding when required, derived effective runtime setting, audience fingerprint, saved plan checksum, inputs, prior state identity, target and existing review/expiry metadata, kept in the existing private plan manifest | Protected delivery; stale plan or changed inputs require a new review. The environment is enabled while the runtime's live setting is on (template or any revision with traffic on, or revisions unreadable or inconsistent) or the most recent apply job that reached `terraform apply` recorded on and didn't fully succeed; an absent runtime is not enabled, a failed read counts as on. Each run binds at plan a baseline from earlier runs only: the most recent such job, counted only if it recorded on and fully succeeded. Runs without a current decision use only the baseline, and enabled redeliveries must match it too |

An inactive merge never generates a qualification or authorization. For
activation, the sequence is **unverified → verified → authorized → eligible
for reviewed apply**. A candidate or policy change returns to unverified.
A new delivery attempt needs a new decision; without one, or on an audience
mismatch, delivery derives the runtime setting off. No transition deploys anything
automatically. Independent design reviews and separately authorized live
checks are distinct records with owner, revision, target, outcome and link.
Public records hold only checked-in identifiers, fingerprints, fixed codes,
outcomes and links; resolved principals, assignments and state stay private.
