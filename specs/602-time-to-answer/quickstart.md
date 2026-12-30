# Checks: time to the answer

`<ci>` is `uv run --project code/tools --locked python code/tools/scripts/ci.py`. In a new environment run
`<ci> prepare` once, and `<ci> frontend` once before browser tests.

## Automated

```bash
<ci> check
uv run --directory code/backend --no-sync python -m pytest -q tests/unit/test_turn_timing.py tests/integration/test_turn_timing.py
uv run --directory code/management --no-sync python -m pytest -q tests/unit/test_answer_times.py tests/unit/test_run_summary.py
uv run --directory code/management --no-sync python -m pytest -q tests/integration/test_voice_calls.py tests/integration/test_answer_limits.py
uv run --directory code/management --no-sync python -m pytest -q tests/browser/test_answer_times.py
```

Everything passes. The full suite is the CI check `Project checks`.

| Scenario | Expected | Covers |
| --- | --- | --- |
| Remark after 1.9 s, answer after 8.4 s, one handover | the conversation shows 1.9 s and 8.4 s | time per conversation |
| 9 and 10 answers in a group | "Too few answers (9)", then two values | values of a run |
| A caller interrupts, a call without an answer | left out of the values, counted | turns without a time |
| A run stored before | "Not measured", the same verdict | earlier runs |
| Draft against live, live against its previous run | the difference in words and the number of the run | comparison |
| A tester saves limits; two editors save | refused; the second one gets a conflict | access and conflicts |
| Missed limit, block off and on | same verdict as before, then "failed" on every page | advice and block |
| Block on, too few answers | the judges decide, the page says what wasn't checked | limits that can't be judged |
| 320 px, keyboard, both themes, axe | no scrolling sideways, no finding | accessible use |

## In `int`, after the independent review

1. Deploy the console, then the runtime.
2. Open **Quality**. An earlier run says "Not measured".
3. Run all with at least one simulated call with a handover. Open a conversation, compare its answer
   with the `test.turn` events of that conversation, and check the first sound by listening to it.
4. Make a run with at least 10 answers in one group. Set the limits of this group to 0.5 s and leave the
   block off. After the next run, the sentence says "Too slow" and links to the slowest conversation.
   The verdict comes from the judges alone.
5. Switch the block on and run again. The run fails and says why. Set the limits back.
