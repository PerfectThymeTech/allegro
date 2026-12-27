---
feature: 318-datasets-audio-cases
gate: analyze
round: 2
status: open
---

# Open questions: approval

The analysis found nothing open. Only the approval is missing. Answer in one pull request
comment, for example `@copilot Q9: A`, or `@copilot Q9: B` followed by the changes you want.

The answers to clarify round 1 are in the [specification](spec.md#clarifications) and in
[the earlier version of this file](https://github.com/PerfectThymeTech/allegro/blob/46fb9c5fbbe425a4cfa2feb598b029d200233b79/specs/318-datasets-audio-cases/questions.md).

## Q9: Implementation approval

**Question:** Do you approve the spec, plan and tasks at `46fb9c5` for implementation, and defer the independent security and privacy reviews to #273, to be done before the evaluation setting is first switched on? Approving also confirms the rollback limit (once a clip has been saved, don't go back to an image from before this change, because it can't read that dataset version) and these agent decisions: Q4 and Q5: `CALLER_EVALUATION_STORAGE` accepts the address of the storage as a second value, which switches audio on, while `enabled` stays without audio (the app doesn't know the address today, and you wanted no new setting); Q6: if audio is switched off or the change is reverted, the operator deletes unused clips by hand within the same 24 hours, with steps in the runbook (the app can't reach the storage then); Q7: the page's state on the server keeps the clip's id, duration and digest, never the audio (otherwise a lost answer could save a case twice); Q8: each turn of a refused import line is checked on its own (otherwise an empty turn hides a secret in another one); Layout: play button at the right edge of the case row, duration beside the name, clip before transcript in the form (fits the existing rows); Upload: the file is sent when it is chosen, two at a time, for at most 4 minutes (the editor learns about a wrong file before typing); Time limits: a clip can be saved for 20 hours and is deleted after 22 to 23 hours if unused (the gap protects a clip that is being saved); Playback: no audit entry for each playback, unlike test recordings (the clips are made up).

Why it matters: Implementation starts automatically once you approve. All checklist items are checked.

**Recommended:** Option A: The analysis found nothing open, and no environment has the evaluation setting on.

| Option | Description |
| --- | --- |
| A | Approve and defer both reviews to #273: start implementation |
| B | Request changes (describe them, or name an agent decision to overturn) |

**What to know before approving**

- **Two findings were rated HIGH by the independent design review**, and MEDIUM by me. Both are
  fixed, and its second pass found nothing new. The first is Q6: the plan left unused clips in
  the storage after audio was switched off. Now deleting them is a required step, but a person
  has to do it. The second is Q7: a lost answer could have looked like a conflict.
- **Not tested yet:** whether the Azure ingress lets a 30 MB request through. Terraform sets no
  limit. #273 tries it in `int`.

**What the deferral means:** the server starts to accept an untrusted file and to store voices,
so an independent security owner and a privacy owner have to review the design. This moves to
#273, before the evaluation setting is first switched on. A maintainer has to make sure that #273
lists both reviews. The [plan](plan.md#review-deferral) has the reasons and the owners. The code
and spec reviews of this pull request and CodeQL aren't deferred.
