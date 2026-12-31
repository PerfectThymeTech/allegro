# How to verify

Run the commands from the repository root. `<ci>` is
`uv run --project code/tools --locked python code/tools/scripts/ci.py`. Run `<ci> prepare`
and `<ci> frontend` once first.

1. The whole file:
   `uv run --directory code/management --no-sync python -m pytest -q tests/browser/test_test_lab_replay.py`
2. Linters, types and repository checks: `<ci> check`
3. The guide: `uv run --project code/tools --locked python code/tools/scripts/verify_docs.py`
4. No file of the application changed (SC-004):
   `git diff --stat origin/main...HEAD -- code/management/management_app` prints nothing.

Expected: all pass.

## With all CPUs busy

Start one endless loop per CPU, here for 4 CPUs, then run the tests in a row. The loops end by
themselves after 50 minutes at the latest.

```bash
for cpu in 1 2 3 4; do timeout 3000 sh -c 'while :; do :; done' & done
for round in $(seq 20); do
  uv run --directory code/management --no-sync python -m pytest -q \
    tests/browser/test_test_lab_replay.py -k "keyboard_compares or going_back_before" || break
  echo "round $round passed"
done
```

Expected: 20 rounds with 4 passed tests each, or 10 rounds if the time of the session gets short.
Then the same with `seq 3` and `-k voice_session_on`: 3 rounds with 1 passed test each.
