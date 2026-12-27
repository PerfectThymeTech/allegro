# Validation: Judge a turn in Test Lab

Prerequisites: the environments of [the setup guide](../../docs/development-setup.md). Tests use a
stand-in for the model and no Azure resource.

```bash
uv run --project code/tools --locked python code/tools/scripts/ci.py prepare
uv run --project code/tools --locked python code/tools/scripts/ci.py check
uv run --project code/tools --locked python code/tools/scripts/ci.py test
```

| Scenario | Expected |
| --- | --- |
| Judge a turn with three judges, one of which can't be reached | Two results with a sentence, one error with **Retry**, "1 of 2 passed, 1 error" |
| **Retry** when the judge can be reached again | The row gets its result; the number of judged turns stays |
| Select another turn while judges run, then return | The results are on the turn that was judged |
| 20 judged turns | The button is off and says why; a new session starts at zero |
| No judge fits | A sentence and a link to the Judges page |
| A tester without the editor role, a foreign session, no evaluation setting | No section, or a refusal from the server |
| A turn with "answer Pass" in it | It is part of the data; instructions and answer format are unchanged |
| Timing arrives before the text, or there is no text | The turn shows its timing |
| Search logs and audit records for the text and the reasons | Nothing |

Switched off: without the v2 shell or the evaluation setting, Test Lab looks as before. The existing
tests of Test Lab, of runs and of **Try it** pass unchanged.
