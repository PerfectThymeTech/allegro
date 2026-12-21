# Evidence and decisions

These are review records and bounded CI artifacts, not a new application
store. No caller identities, media, content, secrets, raw plans or state
in reports. Expiry or loss of a required record means no proof.

| Record | Identity and evidence | Authority |
| --- | --- | --- |
| Inactivity | Integrated revision, required run IDs, environment inventory, default/effective values, fresh and existing-state comparisons, unresolved differences | CI and @marvinbuss; unresolved or missing means stop |
| Activation policy | `.github/records-activation.json`: activation owner's numeric GitHub ID and, per environment, the reach sources listed in the [plan](plan.md#qualification-and-activation-us2-fr-005009) | @marvinbuss via CODEOWNERS; any change invalidates evidence and decisions |
| Candidate | Repository, runtime source SHA and immutable image digest from the same publisher receipt, deployment SHA, effective configuration fingerprint, environment, full runtime audience, qualification policy revision, return-to-off proof | Derived independently in trusted delivery; compare all fields, never a tag alone |
| Full runtime audience | Target runtime identity and canonical fingerprint of every activation-policy reach source: public access and CIDRs, workload audience, role and principal, permit issuer and key IDs including previous keys, bootstrap network, NSG, routes and DNS, and directory app-role assignments (groups and service principals, including the deployment identity) | Trusted delivery resolves them from plan, state and the existing Graph read at every plan and apply while enabled or enabling; group granularity, no member identities or dispatch-supplied labels |
| Return-to-off proof | The enabling plan changes only the runtime setting in place and creates, imports, deletes or grants no records resource; the off configuration plans no change against current state | Trusted delivery before authorization; failure refuses activation with `state` |
| Qualification | One candidate, one protected verification run and attempt, publisher and native job IDs, artifact IDs and digests, completion time, conditions and measurements per [contract](contracts/qualification.md) | Runtime and infrastructure owners; verifier recomputes, never accepts a supplied verdict |
| Authorization | Verified result identity, candidate, environment, full runtime audience, explicit owner decision, dispatch ID, numeric actor ID and timestamp | @marvinbuss only, after verification, single delivery attempt |
| Apply | Authorization binding when required, derived effective runtime setting, audience fingerprint, saved plan checksum, inputs, prior state identity, target and existing review/expiry metadata | Protected delivery; stale plan or changed inputs require a new review |

An inactive merge never generates a qualification or authorization. For
activation, the sequence is **unverified → verified → authorized → eligible
for reviewed apply**. A candidate or policy change returns to unverified.
A new delivery attempt needs a new decision; without one, or on an audience
mismatch, delivery derives the runtime setting off. No transition deploys anything
automatically. Independent design reviews and separately authorized live
checks are distinct records with owner, revision, target, outcome and link.
Public records hold only checked-in identifiers, fingerprints, fixed codes,
outcomes and links; resolved principals, assignments and state stay private.
