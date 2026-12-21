# Evidence and decisions

These are review records and bounded CI artifacts, not a new application
store. No caller identities, media, content, secrets, raw plans or state
in reports. Expiry or loss of a required record means no proof.

| Record | Identity and evidence | Authority |
| --- | --- | --- |
| Inactivity | Integrated revision, required run IDs, environment inventory, default/effective values, fresh and existing-state comparisons, unresolved differences | CI and @marvinbuss; unresolved or missing means stop |
| Candidate | Repository, runtime source SHA and immutable image digest from the same publisher receipt, deployment SHA, effective configuration fingerprint, environment, full runtime audience, qualification policy revision | Derived independently in trusted delivery; compare all fields, never a tag alone |
| Full runtime audience | Target runtime identity and fingerprint of the complete reviewed routing scope, including every route and caller group that can reach it | Trusted delivery reconciles reviewed routes with effective routing at plan and apply; no caller identities or dispatch-supplied labels |
| Qualification | One candidate, one protected verification run and attempt, publisher and native job IDs, artifact IDs and digests, completion time, conditions and measurements per [contract](contracts/qualification.md) | Runtime and infrastructure owners; verifier recomputes, never accepts a supplied verdict |
| Authorization | Verified result identity, candidate, environment, full runtime audience, explicit owner decision, dispatch ID, actor and timestamp | @marvinbuss only, after verification, single delivery attempt |
| Apply | Authorization binding when required, saved plan checksum, inputs, prior state identity, target and existing review/expiry metadata | Protected delivery; stale plan or changed inputs require a new review |

An inactive merge never generates a qualification or authorization. For
activation, the sequence is **unverified → verified → authorized → eligible
for reviewed apply**. A candidate or policy change returns to unverified.
A new delivery attempt needs a new decision. No transition deploys anything
automatically. Independent design reviews and separately authorized live
checks are distinct records with owner, revision, target, outcome and link.
