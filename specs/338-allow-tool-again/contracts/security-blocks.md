# Contract: security blocks

Compatibility: additive. `PUT /v1/security/revocations` keeps its body, its answers and its meaning. The read and the lift are new. The permission record keeps its form.

All three use the same sign-in (`require_manager`): a manager's browser session, or a manager's own access
token. Testers, the runtime and application tokens are refused with 401 or 403. Answers have `Cache-Control: no-store` and `X-Correlation-ID`.

## `GET /v1/security/revocations`

The answer has the ETag of the permission record in `ETag`.

```json
{
  "policyVersion": 4,
  "disabledToolIds": ["order-lookup"],
  "disabledConnectionIds": [],
  "revokedAssignments": [{"agentId": "billing", "toolId": "public-search", "actionName": "search"}]
}
```

It never says who changed the record, and it holds no constraints, schemas or credential references.
A missing or invalid record is 503. A refused sign-in is audited, a successful read isn't.

## `POST /v1/security/revocations/lift`

Headers as for the `PUT`: `If-Match` with the ETag of the read, and with a browser session also `X-CSRF-Token`
and the console's origin. The body has the same three lists as the `PUT`, all required, and names the entries to lift. All others stay.

```json
{"disabledToolIds": ["order-lookup"], "disabledConnectionIds": [], "revokedAssignments": []}
```

| Answer | When |
| --- | --- |
| 200 `{"policyVersion": 5}` with the new `ETag` and `X-Audit-Status` | The entries are lifted. `recorded`: the audit record is delivered. `pending`: it is stored, and its delivery is still due |
| 401, 403 | Not signed in, not a manager, or the browser proof is missing |
| 412 | `If-Match` isn't the current ETag |
| 413 | The body is too large |
| 422 | The body is invalid, has a duplicate, is empty in all three lists, or names an entry that isn't blocked |
| 428 | `If-Match` is missing |
| 503, 504 | The record can't be read or written, or not in time. The lift may have been stored: read again first |

401, 403, 412, 413, 422 and 428 change nothing. They are audited as `denied`: with `security.lift` for a known
manager, otherwise with `authorization.check`.

## Audit record of a lift

`id` is `audit-security-<policyVersion>`, `action` is `security.lift`, `outcome` is `success`, `reason_code` is
`block_lifted`, and `actor_ref` and `timestamp` say who and when. `lifted_blocks` names the lifted entries, in the
same three lists as the request:

```json
{"lifted_blocks": {"disabledToolIds": ["order-lookup"], "disabledConnectionIds": [], "revokedAssignments": []}}
```

The body of the request is limited to 64 KiB, and so is this list. No other record has the field: neither that of
setting a block, nor that of a refused lift.
