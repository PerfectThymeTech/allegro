---
feature: 119-evaluation-foundation
gate: analyze
round: 2
status: open
---

# Open questions: analysis pass 2

[Maintainer decisions](https://github.com/PerfectThymeTech/allegro/pull/183#issuecomment-7710774005):
Q1 A with GPT-6.2 as an unverified target, Q2–Q6 A. See
[clarifications](spec.md#clarifications). C1 still needs evidence, not another
model selection. No approval or accepted risk.

## Q1: Regional processing evidence

**Question:** What dated platform-owner evidence verifies regional Standard GPT-6.2 in Sweden Central and independent English Azure AI Language PII processing? (C1, CRITICAL)

Why it matters: C1 reappeared after remediation. The target is settled,
but the [demand calculation](research.md#gpt-62-sizing-pending-verification)
is not a quota or deployment guarantee. FR-023 blocks approval without:

- Exact deployable GPT-6.2 model, version, SKU and Sweden Central availability.
- Usable TPM/RPM, context and output limits, and English Language PII capacity.
- Private endpoint and managed identity access for both services, processing
  and storage residency, and provider retention terms consistent with the
  remaining lifetime of each input.

**Recommended:** Option A when evidence is available. Until then keep approval blocked; no other model, region or deployment type is authorized.

| Option | Description |
| --- | --- |
| A | Supply a dated, non-sensitive platform-owner reference covering the above. Verify it, update research and plan, recompute throughput and repeat analysis. |
| B | Evidence is missing or insufficient. Keep C1 open and wait for the platform owner. |

On [PR #183](https://github.com/PerfectThymeTech/allegro/pull/183), comment
`@copilot Q1: A — <dated evidence reference>` when ready. An option letter
alone cannot close this finding. Implementation requires separate maintainer
approval after a clean analysis pass.
