# Quickstart: check the judges

Everything runs locally with in-memory containers and a stand-in for the model. No Azure access is needed.

```bash
cd code/backend
uv run --locked pytest tests/unit/test_judging.py tests/contract/test_judge_endpoint.py tests/contract/test_judge_vector.py \
  tests/contract/test_route_inventory.py
cd ../management
uv run --locked pytest tests/integration/test_judging.py tests/integration/test_evaluation_runs.py \
  tests/contract/test_judge_vector.py tests/unit/test_judges_state.py tests/unit/test_evaluation_models.py \
  tests/integration/test_live_composition.py
uv run --locked pytest tests/browser/test_judges.py
```

| Expect | Proves |
| --- | --- |
| Orders in the caller's text, a reply and a tool result reach the model only inside the data; instructions, format and the empty list of tools stay the same | FR-008, SC-003 |
| Two unusable or late answers give Error; one of them is followed by a valid result | FR-007, SC-002 |
| After a stop in the middle, only the missing results are made up, and none exists twice | FR-010, FR-011, SC-001 |
| A start permit can't judge and a judging permit can't start a session; a changed body, a second use and a person's ID are refused | FR-016 |
| Both rules decide without a model call, also when all slots are taken | FR-005 |
| With all slots taken, a model judge waits and later succeeds | FR-009 |
| An unsaved judge is tried and nothing is stored; the 11th try in a minute is refused | FR-014, FR-015 |
| A try with slow answers ends after 65 seconds with a refusal | SC-004 |
| A finished conversation is scored while its run goes on; one that is gone or shortened gives Error for judges that need the trace | FR-004, FR-009 |
| A Tool use judge stored before this change can still be read | FR-005 |
| Testers read results and get no Try it; people without a role get nothing | FR-012, FR-013 |
| Without the setting no container is opened, no task starts and no permit is signed | FR-017, SC-006 |
| A marker word in instructions, texts and reasons never shows up in logs or audit records | FR-018, SC-005 |

**Undo**: remove the setting, restore the fingerprint from before and restart the app. Then the pull request can be reverted.
