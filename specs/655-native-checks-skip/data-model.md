# Data model

Nothing is stored. `Changed files` gives one value, `code`, and these are all cases:

| Event | `code` | Meaning | `native` | Steps |
| --- | --- | --- | --- | --- |
| `pull_request` | `true` | something outside `specs/` changed, or in doubt | runs | complete |
| `pull_request` | `false` | only `specs/` changed | runs | short |
| `merge_group` | `true` | the pull request's CI hasn't tested this code | runs | complete |
| `merge_group` | `false` | the pull request's CI has tested this code | runs | complete |
| `push` | `true` | no green queue run for this commit | runs | complete |
| `push` | `false` | the queue has passed this commit | **skipped** | none |
| `workflow_dispatch` | none | `Changed files` is skipped | runs | complete |
| any other | none | `Changed files` failed without a value | runs | complete |

| Step of `native` | Complete | Short |
| --- | --- | --- |
| Set-up and preparation | yes | yes |
| `ci.py check` | yes | no |
| `ci.py check-specs` | no | yes |
| `ci.py frontend` | yes | yes |
| `ci.py test --only management-core` | yes | no |
| `verify_failure_gate.py` | yes | no |
| `verify_docs.py` | yes | yes |
| Comparison of the contract | yes | yes |

`Project checks`, if everything except `native` is as it must be:

| Result of `native` | `push` with `code=false` | Every other case |
| --- | --- | --- |
| success | green | green |
| skipped | green | red |
| failed, cancelled or missing | red | red |

If `Changed files` failed, `Project checks` is red whatever `native` says.
