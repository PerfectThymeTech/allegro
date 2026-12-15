---
feature: 123-shared-ui-controls
gate: implement
round: 1
status: answered
---

# Manual verification for T027 and T037

## Q1: Screen-reader speech and focus

**Question:** Which browser and screen reader did you use, and what did you hear and observe for each manual check in light and dark themes?

**Answer:** On 2026-12-15 the maintainer performed the [manual checks](quickstart.md)
on the local fixture at port 56104, revision `07a98f6`, using Chromium
159.0.8154.6 and Windows Narrator 10.0.26100.9711. These are human
observations in both light and dark themes, not inferences from DOM tests.

- **Copy conversation id** announced its name and role. Escape dismissed the
  tooltip and retained focus. Two rapid presses of **Run checks** caused one
  activation and one “Working” announcement without moving focus.
- **Conversations per caller** announced value changes. Focus moved to
  **More conversations** at 2 and **Fewer conversations** at 5.
- **Over limit** updated the count and cleared the error at the limit.
  Narrator issued one warning per overflow crossing, none on further edits
  above the limit. Focus stayed in the field. Switching to dark kept edits.
- **Complete two actions** announced only “Sample preferences saved.” once.
  **Run checks again**, **Save preferences**, then the same save again
  produced one checks announcement and two save announcements, one per
  displayed result. Focus stayed on each trigger.
- Hovering across replacement kept the toast visible. It dismissed silently
  about 3.4 seconds after pointer leave. **Simulate failure** showed only
  the inline error, without a toast or loss of focus.

## Implementation approval after analysis pass 2

Both [pass-one decisions](https://github.com/PerfectThymeTech/allegro/pull/189#issuecomment-7712460882)
are reflected in the plan's supporting artifacts and [tasks](tasks.md).
Pass 2 found no unresolved findings. All 32 requirements and eight success
criteria have task coverage, all 16 checklist items are complete and no
risks were accepted.

**Question:** Do you approve the spec, plan, and tasks for implementation?

**Answer:** @marvinbuss [approved implementation](https://github.com/PerfectThymeTech/allegro/pull/189#issuecomment-7713540704)
of the [spec](spec.md), [plan](plan.md) and [tasks](tasks.md) on 2026-12-14.
