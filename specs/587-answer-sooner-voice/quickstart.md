# Quickstart: verify the sooner answer

Run the commands from the repository root in the prepared
[development environment](../../docs/development-setup.md). They use synthetic data only.

1. Direct handovers, in voice and text, and the limit with 200 agents:

   ```bash
   uv run --directory code/backend --no-sync python -m pytest -q tests/unit/test_handover_rules.py tests/integration/test_handover_paths.py tests/integration/test_handover_boundaries.py tests/load/test_handover_capacity.py
   ```

2. The first sentence, with interruptions, failures, tools and handovers:

   ```bash
   uv run --directory code/backend --no-sync python -m pytest -q tests/unit/test_speech_parts.py tests/integration/test_early_answer.py tests/integration/test_answer_delivery.py tests/integration/test_voice_wait_feedback.py
   ```

3. The logged times:

   ```bash
   uv run --directory code/backend --no-sync python -m pytest -q tests/unit/test_turn_timing.py tests/unit/test_observability.py tests/integration/test_turn_timing.py
   ```

4. The console:

   ```bash
   uv run --directory code/management --no-sync python -m pytest -q tests/unit/test_handover_rows.py
   ```

5. The repository check:

   ```bash
   uv run --project code/tools --locked python code/tools/scripts/ci.py check
   ```

Expected: all pass. The tests for SC-001 and SC-002 fail without the change.

## In `int`, after the deployment

1. Run a Test Lab check of the handovers and compare it with the last one before the change.
2. Make 20 simulated calls like those of 30 December.
3. Compare `test.turn` with that day: half of the answers with agents came after more than
   4.3 s, and one in ten after more than 9.4 s. The fields are in
   [the contract](contracts/turn-log-fields.md).
4. Look at `pause_seconds`. A clear gap is the reason for a follow-up that speaks sentence by
   sentence.
5. Listen to at least three calls: nothing is said twice, and no remark comes after the first
   sentence.
