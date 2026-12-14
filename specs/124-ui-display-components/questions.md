---
feature: 124-ui-display-components
gate: analyze
round: 1
status: answered
---

# Open questions: analyze pass 1

Clarification rounds 1–3 are recorded in [the spec](spec.md#clarifications).
Analysis found one issue. No risks have been accepted. Answer on PR #188
with `@copilot Q1: A` and the reference, or `@copilot Q1: B`. In a live
session, answer in chat. `yes` or `recommended` selects A. This decision
does not approve implementation.

## Q1: Reference for the 52 design icons

**Question:** What should we use to verify the drawings for all 52 icons when the design file named in #176 is missing from the checkout? (U1, HIGH)

Why it matters: FR-013 and T006 require the design's icons, but the names, sizes and screenshots in #124 do not show every shape, so the gallery cannot establish fidelity for the full set.

**Recommended:** Option A: supply the original SVG symbols so T006 and the gallery check can use the same reference without changing FR-013.

| Option | Description |
| --- | --- |
| A | Attach the SVG definitions from `Allegro-Console-Design-v2.html` (lines 667–722) or give an accessible path to them. Record the reference in the research and T006, and compare the gallery with it. |
| B | Permit original drawings for the 52 names. Update FR-013, T006 and the quickstart to check recognizability against available screenshots and the specified grid, strokes, sizes and fill rather than exact paths. Keep FR-016's fallback only for names outside the set. |
| Short | Give another concrete resolution in 10 words or fewer. |

**Answer**: A. [@marvinbuss supplied the 52 original SVG symbols](https://github.com/PerfectThymeTech/allegro/pull/188#issuecomment-7712461953)
for FR-013, T006 and the gallery comparison. FR-016 applies only outside the set.
