---
feature: 586-gpt-live-1-1
gate: analyze
round: 3
status: answered
---

# Implementation approval

The analysis took three passes, and the last one found nothing left to fix. Answer in one pull request comment:
`@copilot Q10: A`. The answered first round is in
[`50cc83f`](https://github.com/PerfectThymeTech/allegro/blob/50cc83fe87383ce688ef113b6a87a930b13f1b27/specs/586-gpt-live-1-1/questions.md).

## Q10: Implementation approval

**Question:** Do you approve the spec, plan and tasks at `7f6c748` for implementation, and defer the platform review of a second voice deployment (its cost, its quota and its allowed deletion) to #273, with you as owner, due before a second voice deployment is added to any environment? Approving also confirms these agent decisions: Look: no mockup and no diagram (no page changes); Q4: the second task also changes the contract test of the settings (otherwise its push fails); Q5: two tests are now named that were missing in the tasks or the quickstart (wording only); Q6: the adapter's hash names the deployment (it stays identical for `gpt-live-1`); Q7: all three models have the same voices (the table of OpenAI names no model); Q8: Terraform refuses an unknown field of a voice deployment (today it drops it without a word); Q9: the text and speech model's deployment can't be called `gpt-live-1` (the runtime refuses it for the text model). It also confirms the fix of F4, the only finding rated HIGH: the third task now writes out the name of every field.

Why it matters:

- **The next plan of `int` shows a note.** It adds, changes and deletes nothing, but says that the voice deployment
  moved from `live` to `live[0]` in the state. Without this move, `gpt-live-1` could never be taken out.
- **Switching is one value in the environment file,** `live_in_use`. The runtime then gets two settings, the deployment
  and its model, and doesn't start with only one of them.
- **Foundry's answer may name the deployment or the model.** The runtime accepts both, because no source says which one
  comes back when they differ.
- **One shipped sentence reads oddly with a later model:** "Only Delegate to the backend does." These are the words of
  the issue. #583 can reword the sentence.
- **Tests can't show how `gpt-live-1.1` behaves.** The runbook asks for a check in the Test Lab after the switch and
  before a release.

The work is five tasks: [the words, the settings, Terraform, the delivery and the scripts](https://github.com/PerfectThymeTech/allegro/blob/7f6c748d520a5ab80650fa45664e58e11f16a66e/specs/586-gpt-live-1-1/tasks.md).

**Recommended:** Option A: no environment gets a value here, so callers notice nothing until you switch.

| Option | Description |
| --- | --- |
| A | Approve: start implementation, and defer the platform review to #273 |
| B | Request changes: describe them, or name an agent decision to overturn |
| C | Do the platform review first, then start implementation |

**Answer:** A, by @marvinbuss in [the reply of 2026-12-30](https://github.com/PerfectThymeTech/allegro/pull/594#issuecomment-8207807986), including Q4 to Q9 and the move in the state. The platform review waits for the change that adds a second voice deployment to an environment (#273).
