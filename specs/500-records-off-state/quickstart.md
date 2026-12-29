# How to verify

Run everything from the repository root.

1. Runtime, client and insights:

   ```bash
   uv run --project code/backend --locked python -m pytest -q \
     code/backend/tests/contract/test_record_reads.py \
     code/backend/tests/contract/test_record_schema.py \
     code/backend/tests/contract/test_record_aggregates.py \
     code/backend/tests/contract/test_record_live.py
   uv run --project code/management --locked python -m pytest -q \
     code/management/tests/contract/test_record_client.py \
     code/management/tests/unit/test_conversation_insights.py
   ```

2. Pages:

   ```bash
   uv run --project code/management --locked python -m pytest -q \
     code/management/tests/unit/test_live_now.py \
     code/management/tests/unit/test_overview_kpis.py \
     code/management/tests/unit/test_overview_kpis_state.py \
     code/management/tests/unit/test_conversations_state.py \
     code/management/tests/browser/test_overview.py \
     code/management/tests/browser/test_overview_kpis.py \
     code/management/tests/browser/test_conversations.py
   ```

3. Repository checks:

   ```bash
   uv run --project code/tools --locked python code/tools/scripts/ci.py check
   ```

4. In a browser, with the test console and records switched off, open Overview and
   Conversations in both themes and at 320 px. Each shows one empty state and no **Retry**.
   Switch records on: the Overview gets its cards back within about a minute.
