# Data model

Nothing is stored. The step reads runs of `ci.yml` from GitHub and compares them with the
new run that started it. A run is **old**, and is stopped, only if all of this is true:

| Field of the run | Condition |
| --- | --- |
| `workflow_id` | the same as that of the new run, so both belong to `ci.yml` |
| `event` | `merge_group` |
| `status` | not `completed`, so waiting or running |
| `head_branch` | `gh-readonly-queue/main/pr-<number>-<40 characters of a commit>`, with exactly the number of the new run |
| `head_sha` | another commit than the new run |
| `run_number` | lower than that of the new run |

A missing or unexpected value means: not old, so it goes on. If the branch of the new run
itself doesn't have this form, nothing is stopped and the job ends red. If the new run comes
from another workflow that is also called `Foundation CI`, nothing is stopped either.

| Part of an old run | After the request |
| --- | --- |
| Jobs that wait or run | cancelled, usually within seconds |
| `Project checks` | waits for a runner, then ends in a few seconds as failed |
| Run as a whole | cancelled or failed |
