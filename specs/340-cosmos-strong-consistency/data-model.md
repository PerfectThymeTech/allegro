# Data model: Strong consistency for the data store account

No stored item, container, partition key, index or retention changes.

| Setting | Before | After |
| --- | --- | --- |
| Default level of the account | Session | Strong |
| Level requested by the configuration, configuration-audit and test-authority readers | Strong | Strong |
| Level requested by the recording-audit reader | Session | Strong |
| Level requested by the evaluation-storage reader (#335), if on `main` | Session | Strong |
| Reads that name no level | Session (from the account) | Strong (from the account) |

Rule: no reader asks for more than the account offers.
