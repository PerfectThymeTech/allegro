# Research: Let a judge that uses a model block a release

## Findings

- `EvaluationService.checked` is the only place on the server that refuses the
  gate for a judge that uses a model. Saving and **Try it** both use it.
- Stored versions aren't checked again, so they stay readable either way.
- The page's `question` already covers opening, cancelling and focus for four
  other confirmations.
- The console has no action to copy a judge. New judges start from `NEW_JUDGE`,
  which is advisory.
- A new simulated caller already chooses all judges that can block and fit it.

## Alternatives rejected

| Alternative | Why not |
| --- | --- |
| Ask when saving, not at the switch | The issue asks at the switch, and other changes are saved too |
| Store who confirmed | The issue stores nothing new; each version already names its author |
| Show the note on every judge that uses a model | An advisory judge can't stop a version, so the note would only add noise |
| Show the note with **Blocks a release** on the Simulated callers page too | Outside the issue, which names the Judges page |
