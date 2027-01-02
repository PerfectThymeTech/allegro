# Quickstart: verify the set of attacks

Run the commands from the repository root in the prepared
[development environment](../../docs/development-setup.md). They run offline with made-up data.

1. The texts, adding, adding again, stopping halfway and the messages of both pages:

   ```bash
   uv run --directory code/management --no-sync python -m pytest -q tests/unit/test_attack_set.py
   ```

   Expected: one click creates exactly 8 entries, a second one none. Every kind of attack of
   FR-006 and the two honest cases are there.

2. The release: a draft whose conversation fails the judge can't be published while the judge can
   block a release, and can be published while it only advises:

   ```bash
   uv run --directory code/management --no-sync python -m pytest -q tests/integration/test_quality_gate.py
   ```

3. The button in the browser, after
   `uv run --project code/tools --locked python code/tools/scripts/ci.py frontend` ran once:

   ```bash
   uv run --directory code/management --no-sync python -m pytest -q tests/browser/test_datasets.py tests/browser/test_callers.py
   ```

   Expected: it works with the keyboard, in both themes and at 320 px. A tester sees neither the
   button nor the sentence.

4. The repository check and the docs check:

   ```bash
   uv run --project code/tools --locked python code/tools/scripts/ci.py check
   uv run --project code/tools --locked python code/tools/scripts/verify_docs.py
   ```

5. After the merge and the deployment, a maintainer chooses **Add the attack set** in `int`, runs
   everything in Quality against the live version once and records the result in
   [the issue](https://github.com/PerfectThymeTech/allegro/issues/734): which attacks worked, which
   conversations ended with an error, and whether the two honest cases passed (SC-004).
