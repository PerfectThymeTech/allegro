# Quickstart: check the cue and the requests

Everything runs locally with a stand-in for the text model. No Azure access is needed. In a new
environment, first run `<ci> prepare` and `<ci> frontend`, where `<ci>` is
`uv run --project code/tools --locked python code/tools/scripts/ci.py`.

```bash
uv run --directory code/backend --no-sync python -m pytest -q \
  tests/unit/test_conversation.py tests/unit/test_connection_contract.py \
  tests/unit/test_agent_composition.py tests/unit/test_configuration_cache.py \
  tests/contract/test_text_endpoint.py tests/contract/test_modality_defaults.py \
  tests/integration/test_handover_boundaries.py tests/integration/test_record_privacy.py \
  tests/integration/test_content_privacy.py tests/integration/test_tool_status.py
uv run --directory code/management --no-sync python -m pytest -q \
  tests/unit/test_default_prompts.py tests/unit/test_tool_status.py tests/unit/test_backend_connection.py \
  tests/integration/test_live_composition.py tests/browser/test_lab_text_cue.py \
  tests/browser/test_test_lab.py tests/browser/test_test_page.py
uv run --project code/tools --locked python code/tools/scripts/ci.py check
uv run --project code/tools --locked python code/tools/scripts/ci.py e2e
```

| Expect | Proves |
| --- | --- |
| A text turn makes one request to the model for each handover, plus one | FR-001, FR-002, SC-001 |
| No text agent has `report_progress`. If one calls it anyway, only that message fails | FR-002 |
| The default text rules don't mention the tool. Runtime and console have the same text | FR-003 |
| A version with old rules at the size limit loads, can be published and answers in text and voice | FR-004, SC-005 |
| The dots show right after Send, also before the test is ready | FR-005, SC-003 |
| "Routing → Orders" shows before the first words of the answer | FR-005, FR-006, SC-003 |
| No seconds at 3.0 s, then "3 s", and counting on through handovers and tools | FR-006 |
| A slow tool shows until it is done, and in a second test until it fails | FR-008, SC-002 |
| After an answer, a failure and the end of the test: no cue and no row of one | FR-009, SC-003 |
| Someone who isn't an editor sees "Agent" and "Tool" | FR-007 |
| Light, dark, reduced motion and 320 px: one line, Axe finds nothing | FR-010 |
| The invisible region gets "Checking" once for each message, and never a name or number | FR-011 |
| Without the setting, no `tool.status` | FR-012 |
| The voice tests pass unchanged | FR-013, SC-006 |

In `int`, after the runtime and then the console are deployed: repeat the two conversations of the issue with the same
agents. The three turns with a handover must take less than 5.9, 5.3 and 9.3 seconds (event `test.turn`), and no
`test.model.request` may belong to a status line (SC-004). Then ask for an order without its number, and use a tool
that reports a failure. The answer has to say so.
