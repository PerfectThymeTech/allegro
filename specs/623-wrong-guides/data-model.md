# Data model: Correct the guides that are wrong today

No stored data, setting or right changes. The guides describe these existing rights:

| Store | Runtime | Management | Exists where |
| --- | --- | --- | --- |
| Recordings, container `recordings` | Create and extend | List, read and delete | Recordings are set up |
| Conversation records | Read, create and replace | No direct access | Conversation records are stored |

Sources: `code/infra/terraform/app_environment/recordings.tf` and
`code/infra/terraform/modules/data-store/main.tf`.
