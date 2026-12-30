# How to verify

Run the commands from the repository root. `<ci>` is
`uv run --project code/tools --locked python code/tools/scripts/ci.py`. Run `<ci> prepare`
and `<ci> frontend` once first.

1. The check for fixed waits:
   `uv run --directory code/tools --no-sync python -m pytest -q tests/test_static_checks.py -k fixed_time`
2. One changed file, for example:
   `uv run --directory code/management --no-sync python -m pytest -q tests/browser/test_theme.py`
3. Linters, types and repository checks: `<ci> check`
4. The guide: `uv run --project code/tools --locked python code/tools/scripts/verify_docs.py`

Expected: all pass. A new `page.wait_for_timeout(500)` without its sentence makes the first
one fail and names the file and line.

## With all CPUs busy

Start one busy loop per CPU, then run the changed tests of a file three times in a row:

```bash
load=()
for _ in $(seq "$(nproc)"); do sh -c 'while :; do :; done' & load+=($!); done
for _ in 1 2 3; do
  uv run --directory code/management --no-sync python -m pytest -q <file> -k "<changed tests>" || break
done
kill "${load[@]}"
```

Expected: three passing rounds for each file.
