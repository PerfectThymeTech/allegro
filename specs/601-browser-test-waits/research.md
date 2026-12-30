# Decisions

| Topic | Decision | Why | Rejected |
| --- | --- | --- | --- |
| Proof that nothing happens | A later event on the same way, or the page's clock | The order is certain there, however slow the machine is | A longer fixed time: slower, and still a guess |
| An event on another way | Not used as proof | It can overtake the unwanted one | An answer over HTTP as proof for a message on the open connection |
| Clock of the page | `page.clock` of Playwright, only where the page itself has a timer | Other tests here use it already | A clock for everything: it doesn't move the server or the network |
| Loops that check a condition | One helper with a pause (Q2) | The test collects these values itself, so the browser has no condition to wait for | Three loops, each with its own sentence |
| Form of the sentence | A comment that starts with `# Fixed time:` directly above the call | The check can tell a reason from any other comment | Any comment: two of the 21 places would pass today |
| Place of the check | The repository checks in `code/tools/tests` | They already read source files, need no browser and run in CI | A rule of the linter: it would need a plugin |
| Proof under load | The changed tests, three rounds, in parts (Q1) | Later runs of CI and of the merge queue add to it | Ten rounds: out of proportion |

## What is known and what isn't

- With all 4 CPUs busy, 24 of the 59 cases with a fixed wait took 390 seconds. Three rounds
  take about 50 minutes, so they need more than one session.
- The events in the plan come from reading the application and the tests. They have not been
  tried yet.
