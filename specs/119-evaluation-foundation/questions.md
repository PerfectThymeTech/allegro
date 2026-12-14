---
feature: 119-evaluation-foundation
gate: analyze
round: 3
status: answered
---

# Answered questions: analysis pass 3

[Maintainer answers](https://github.com/PerfectThymeTech/allegro/pull/183#issuecomment-7711910395):
Q1 B and Q2 A, recorded in [clarifications](spec.md#clarifications).
The following questions are historical; no approval or risk acceptance.

[Pass 2 answer](https://github.com/PerfectThymeTech/allegro/pull/183#issuecomment-7711178403)
recorded in [clarifications](spec.md#clarifications). The public matrix and
catalogue confirm both Global Standard pins for Sweden Central and the token
ceilings. Luna is primary. Sol requires a demonstrated quality deficit and
[reviewed comparison](research.md#quality-comparison), never automatic failover.
No live results, implementation approval or risk acceptance.

## Q1: Owner evidence for Luna

**Question:** Can the platform owner confirm Luna capacity, private access and provider handling before approval, or should FR-023 move those checks to a later gate? (C1, CRITICAL)

Why it matters: C1 reappeared after remediation because public availability
does not establish what this subscription can deploy or how long providers
may retain identifiable text. The [pass 1 condition](https://github.com/PerfectThymeTech/allegro/pull/183#issuecomment-7710774005)
still blocks approval. Principle I's realtime quota clause does not itself
impose that timing on this stored-text transformation.

**Recommended:** Option A: confirm feasibility now with a dated, non-sensitive owner reference. Keep live tests and jurisdictional sign-off at their later gates.

| Option | Description |
| --- | --- |
| A | Provide a dated, non-sensitive owner reference confirming Luna eligibility and applicable limits, usable TPM/RPM for workload and protected CI, English detection and PII headroom, private endpoints and managed identity support for both services, processing and storage geography, monitoring and deletion terms compatible with the remaining lifetime. Recompute sizing and repeat analysis. |
| B | Explicitly revise FR-023 for this non-realtime step: require owner confirmation before any deployment, including protected CI, instead of before implementation approval. Block deployment without it. Retain all private-access tests, quality, real-data and production gates. Recheck the revised design before seeking approval. |
| C | Keep FR-023 unchanged and wait for the owner reference. |

See [evidence by stage](research.md#evidence-by-decision-point).
No Sol allocation is needed to decide Luna feasibility. Recheck evidence
for Sol if a switch is proposed. None of these answers authorizes deployment.

## Q2: Maximum case input

**Question:** What size limits should apply to case names and expected results in addition to the 64 KiB conversation limit? (U2, HIGH)

Why it matters: FR-009 caps only turns or transcripts. Without bounds for
`Case.name` and `Case.expectedResult`, the [largest request](research.md#sizing-by-model)
and the maximum-size quality fixture in T028 are undefined. A model token
ceiling is not a save-time limit.

**Recommended:** Option A: separate UTF-8 byte limits preserve the full conversation allowance and give editors a precise error.

| Option | Description |
| --- | --- |
| A | Cap the case name at 256 bytes and expected result at 4,096 bytes, separately from the 64 KiB turns/transcript. |
| B | Allow a shared 4,352-byte budget for name and expected result, separate from the conversation. |
| Short | Specify different byte limits for both fields. |

Apply the chosen bounds to draft writes and publication, reject excess
without echo or truncation (FR-010), then update the contract, field rules,
multibyte boundary tests and sizing. These are proposals, not current limits.

On [PR #183](https://github.com/PerfectThymeTech/allegro/pull/183), comment
`@copilot Q1: A — <dated owner reference>, Q2: A` or give your choices.
Implementation approval and coding-agent selection remain separate.
