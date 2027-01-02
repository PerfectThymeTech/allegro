# Data — #721

Integrity: A publish goes through the existing store: content, origin with the run, live pointer and the receipt for the audit are written in one conditional batch, only if `liveEtag` is still the live one. The stage computes the address of the run itself.

Transition: Nothing is migrated. Versions without a run stay byte for byte as they are. An older console can't read a version with a run: see *Recovery* in the [plan](plan.md#impact-rollout-and-recovery).

## `VersionOrigin.run` and `DraftOrigin.run` (optional)

| Field | Rule |
| --- | --- |
| `run` | `https://github.com/<repository>/actions/runs/<number>`. Only from the workflow; left out for an import by an editor |

Only editors can read it, as the rest of the origin. The backend never gets it.

## Draft of the workflow

The existing draft of one sign-in, here of the publish access. It exists only between the
import and the publish of one request. If the publish fails, it stays until the next run
replaces it or it expires like any draft. Editors can see it in the list of open
drafts as "GitHub Actions", as any draft, but not change or publish it. The workflow can't open
a draft of a person.

## Audit

| Action | Reason | Written | Version |
| --- | --- | --- | --- |
| `configuration.export` | `version_exported` (as today) | Before the file is returned | The exported one |
| `configuration.check` (new) | `version_checked` (new) | Before the result is returned | The live one it was compared with |
| `draft.import`, `configuration.publish` | As today | In one batch with the change | The live one, the new one |

Actor is the access of the workflow. Export and check have `run-<number>` as correlation;
the publish has the run in the origin of its version. No record has content, name or file.

## Settings of a stage

| Setting | Meaning |
| --- | --- |
| Terraform `app_environment.version_move` (optional) | `repository` and `subject` (the subject with the IDs of owner and repository, as in [platform security](../../docs/runbooks/platform-security.md)). Left out means off |
| `CALLER_VERSION_MOVE` of the console | The repository. Left out means off, and the reviewed fingerprint stays the same. Setting or removing it needs a new one. Needs Console v2 and its stored drafts |
| `MOVE_STAGES` in the workflow file | See the [contract](contracts/move-version.md#workflow) |
