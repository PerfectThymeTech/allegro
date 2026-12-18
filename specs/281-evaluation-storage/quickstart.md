# Offline verification: empty evaluation storage

These are required checks **after** scope approval and implementation.
The mixed baseline is not evidence of a passing storage-only candidate.
Use [prepared tools](../../docs/development-setup.md) and pinned providers;
mock every provider and override remote state and external lookups.
No live plan, apply, identity command, data-plane operation or credentials.

## Provisioning proof matrix

| Fixture | Expected result | Requirement |
| --- | --- | --- |
| Current `int`, first introduction | Exactly the [seven additions](data-model.md); verify types, scopes, location, encryption, network and DNS, not just counts. Only the endpoint is appended to the manifest. | FR-023, FR-034, SC-009 |
| Omitted, null, standalone module and unconfigured environment | No evaluation resources, role definitions, policies or output changes. Original five Cosmos containers, TTLs, assignments, settings and fingerprint unchanged. | FR-034, FR-037, SC-018 |
| Empty object, invalid name/type, state or environment collision, unsupported region, extra keys, old workload inputs | Reject before mutation with a setting path, no values. No route, digest, model, workload or client binding. | FR-034, FR-036, SC-018 |
| Explicit role request for any evaluation container; inspection of both resource graphs | Reject role request. No new principal, data permission, key, secret, lifecycle, automatic expiration, job, policy, admission, image or application change. | FR-023, FR-036, SC-009 |
| Repeat, upgrade from base and mock rollback | Same inputs repeat with no drift. Preserve addresses, network and access. Unknown inventory, replacement, removal, existing duties or a wider boundary blocks routine handling. No destructive operation. | FR-037, SC-018, SC-020 |
| Mixed or uncertain plan, inherited access, missing isolation or cost limit, changed inputs | Reject routine classification. Record the reason without sensitive data and return for review. No silent approval or partial application. | FR-037, FR-038, SC-020 |

## Commands and evidence

Run from the repository root with local dependencies already prepared:

```text
uv run --project code/tools --no-sync python code/tools/scripts/validate_environment.py
uv run --project code/tools --no-sync python code/tools/scripts/check_terraform_structure.py
uv run --project code/tools --no-sync python code/tools/scripts/verify_terraform.py check
uv run --project code/tools --no-sync python code/tools/scripts/ci.py check
uv run --project code/tools --no-sync python code/tools/scripts/verify_docs.py
```

Require formatting, validation, mock tests with no skipped cases, the
configuration scan, tooling tests, working links and rendered diagrams.
Keep all existing CI jobs, including application, image, dependency, secret
and identity checks. On Windows the configured `--no-scan` hook is not
evidence for the required CI scan.

Compare the proposed diff with the exact main revision using Git and
mocked plan resource addresses. Check the maintained docs (FR-038) for
selection, ownership, failure, rollback and the storage-only boundary.
Record revisions, checks and non-sensitive outcomes in ledger history.
Require independent PR reviews and human merge. Never record raw state,
plans, credentials or private review material. No qualification, user
activation or broader application completion follows from these checks.
