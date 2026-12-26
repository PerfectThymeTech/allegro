# Quickstart: check the evaluation module

Run in `code/management`. Everything uses made-up data and in-memory containers.

```powershell
uv run --locked pytest tests/unit/test_evaluation_models.py tests/integration/test_evaluation.py
uv run --locked pytest tests/unit/test_live_settings.py tests/unit/test_azure_clients.py tests/integration/test_live_composition.py tests/contract/test_entrypoint.py
```

From the repository root:

```powershell
uv run --project code/tools --locked pytest code/tools/tests/test_application_settings_contract.py
```

| Expect | Proves |
| --- | --- |
| Each kind saves, reads back every version unchanged and archives | SC-001 |
| Of two saves from one version, one succeeds; the other changes nothing | SC-002 |
| Testers can't change anything; without a role nothing is read | SC-003 |
| Without the setting no evaluation container is opened and the fingerprint is the same | SC-004 |
| An invalid setting stops the start; upgrade and rollback without the setting need no change | FR-008 |
| Switched off, stored items stay untouched; switched on again, they read as before | FR-008 |
| Terraform sets the setting in no environment | FR-008 |
| Reads return the author's name, never the ID; audit records hold no name | FR-011 |
| A failing audit store marks the change as pending; the next change writes the missing record once | FR-007 |

To undo, revert the pull request. No environment has the setting, so no data is left behind.
