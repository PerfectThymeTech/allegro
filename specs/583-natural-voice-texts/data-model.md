# Data model: The voice keeps the caller's language, promises nothing early and reads numbers clearly

No stored field, format, limit or allowed value changes. Only the value that applies when
nothing is stored changes.

| Setting | Nothing stored | Own text stored |
| --- | --- | --- |
| `voiceInstructions` | the new default | unchanged |
| `voicePlatformRules` | the new default | unchanged |
| `textPlatformRules` | today's default with the new language rule | unchanged |

- The default is filled in when a version is read. Published versions aren't rewritten and
  get the new default with the deployment.
- A running conversation keeps the texts it started with.
- An own text replaces the default completely. None of the new rules is added to it.
