# Quickstart: verify the wait before the automatic acknowledgement

Run steps 1 and 2 from `code/backend` in the prepared
[development environment](../../docs/development-setup.md). They run offline with a stand-in for
the voice service.

1. The regression. Before the fix, the start has no `acknowledgement_delay_ms`:

   ```bash
   uv run --no-sync python -m pytest -q tests/integration/test_acknowledgement_delay.py -k asks_for_the_wait
   ```

2. All tests of voice starts:

   ```bash
   uv run --no-sync python -m pytest -q tests/integration/test_acknowledgement_delay.py tests/integration/test_live_second_attempt.py tests/integration/test_live_second_attempt_limits.py tests/contract/test_gpt_live.py tests/unit/test_admission.py tests/unit/test_observability.py
   ```

3. The checks, from the repository root:

   ```bash
   uv run --project code/tools --locked python code/tools/scripts/ci.py check
   uv run --project code/tools --locked python code/tools/scripts/verify_docs.py
   ```

## After the deployment to `int`

1. Make one voice call and search the log for `test.live.acknowledgement_delay`.

   | Result | Meaning |
   | --- | --- |
   | No entry, and no `test.live.second_attempt` | Azure confirmed the 0.8 seconds |
   | `unconfirmed` | The call began, but Azure didn't confirm the time. Only the recordings show whether it works |
   | `refused` | Azure doesn't know the setting. Calls work as before, and the announcements stay |
   | No entry, but `test.live.second_attempt` for every call | Azure probably refuses it in a form that the runtime doesn't recognize |

2. Unless it was refused, record the usual 20 callers with "Quiet update on delegation" on and
   compare with SC-004 and SC-005. If the calls are too quiet, repeat with the switch off.
