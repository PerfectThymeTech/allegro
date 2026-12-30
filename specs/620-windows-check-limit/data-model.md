# Data model

Nothing is stored or migrated. Only what starts a run changes:

| Event | Before | After |
| --- | --- | --- |
| Pull request opened, reopened or with a new commit, also as a draft | complete CI | unchanged |
| Pull request marked ready | complete CI again; cancels one that still runs | nothing; a running one goes on |
| Merge queue, push to `main`, start by hand | complete CI | unchanged |
| 02:17 UTC, or Windows check started by hand | all parts on Windows | preparation, checks, console tests without a browser |
