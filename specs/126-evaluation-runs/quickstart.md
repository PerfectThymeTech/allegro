# Quickstart: check the run engine

Everything runs locally with in-memory containers, a fake runtime and a fake clock. No Azure access
is needed.

```bash
cd code/management
uv run --locked pytest tests/integration/test_evaluation_runs.py tests/unit/test_backend_connection.py
uv run --locked pytest tests/unit/test_azure_clients.py tests/integration/test_live_composition.py \
  tests/contract/test_entrypoint.py tests/contract/test_permit_vector.py
cd ../backend
uv run --locked pytest tests/contract/test_permit_vector.py tests/integration/test_record_origins.py \
  tests/contract/test_text_endpoint.py
```

| Expect | Proves |
| --- | --- |
| A run of 200 items never has more than three running, with a different caller each | SC-001, SC-002 |
| [Two people get a slot](../../code/backend/tests/contract/test_text_endpoint.py) while three conversations of a run are open (`test_two_people_get_a_slot_beside_three_conversations_of_a_run`) | SC-003 |
| Cancelling ends waiting items at once, and no turn starts after it returned | SC-004, FR-008 |
| A full runtime makes items wait and try again; after 60 minutes without a start the run stops | FR-005 |
| A conversation that breaks after its first event is never sent again | FR-006, SC-001 |
| After a restart, waiting items continue and running ones fail as `interrupted` | FR-007 |
| Testers read, only editors start and cancel, and everyone else is refused before any read | SC-005 |
| A new live revision stops the run | FR-018 |
| Records of a run have the origin `quality_run`; a permit without the field is unchanged | FR-016 |
| Without the setting no container is opened, no task starts and the fingerprint is the same | SC-006 |

**Undo**: remove the setting, restore the fingerprint from before and restart the app. Then the pull
request can be reverted; stored runs stay unused.
