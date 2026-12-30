---
feature: 605-fast-routing-model
gate: analyze
round: 4
status: answered
---

# Implementation approval

The analysis took four passes, and the last one found nothing left to fix. No code has changed yet. Answer in one pull
request comment: `@copilot Q8: A`. The answered rounds are
[round 1](https://github.com/PerfectThymeTech/allegro/blob/f33f458a2383944e08b28534ff3a2a1f7abf76bb/specs/605-fast-routing-model/questions.md)
and [round 3](https://github.com/PerfectThymeTech/allegro/blob/7fc46f45cb376325dfa4d2d53ae0be18d4f5910a/specs/605-fast-routing-model/questions.md).

## Q8: Implementation approval

**Question:** Do you approve the spec, plan and tasks at `7fc46f45` for implementation, and defer the platform review of a second text model (its cost, its quota and its allowed deletion) to #273, with you as owner, due before a second text model is added to any environment? Approving also confirms these agent decisions: Look: one choice "Model" below an agent's name and community, no mockup (it uses controls the page already has); Q4: two tests are now named that were missing, a draft with a choice in the Test Lab and the recorded hash of a fast request (both follow from the spec); Q5: two places in the guides are now named, the new setting and choosing "Thorough" before the model is taken out (the spec asks for both); Q6: one link is corrected (your answer to Q7 replaced the rest of Q6).

Why it matters:

- **Two things change in every environment after the merge:** a conversation keeps its connections open, and the log
  gets one entry for each request of an agent. Everything else needs a second text model first, and no environment gets
  one here.
- **The start of a voice call needs nothing more.** The check before the call opens the first connection, and the
  greeting uses it, also with Welcome on "Fast".
- **Read `connection_reused` at the first handover of a conversation.** After a wait in vain, a second connection is
  open. Later handovers then show `true`, although they also lost 50 ms.
- **Tests can't show how much time this saves.** The real service isn't measured yet. The log in `int` will show it.

The work is seven tasks: [the setting, the field, Agent Studio, Terraform, the delivery, the connections and the log](https://github.com/PerfectThymeTech/allegro/blob/7fc46f45cb376325dfa4d2d53ae0be18d4f5910a/specs/605-fast-routing-model/tasks.md).

**Recommended:** Option A: every agent keeps the present model until you add a second one and choose "Fast".

| Option | Description |
| --- | --- |
| A | Approve: start implementation, and defer the platform review to #273 |
| B | Request changes: describe them, or name an agent decision to overturn |
| C | Do the platform review first, then start implementation |
