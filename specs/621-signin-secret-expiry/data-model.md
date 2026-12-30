# Data

Nothing is stored. The check reads one field from Entra and compares it with the current time.

| Read from | Field | Used for |
| --- | --- | --- |
| The console's app registration (`management_app_client_id`) | `passwordCredentials`, a list | One entry for each sign-in secret |
| Each entry | `endDateTime`, date and time in UTC | The latest one is compared with now |

Entries also have a name and a `hint`, the first characters of the secret. The check uses and shows neither.

| Latest end date | Result |
| --- | --- |
| More than 14 days away | pass |
| 14 days or fewer away, or in the past | fail |
| List empty or not readable, or an entry without a readable date | fail |
