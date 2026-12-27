# Contract: read the content of one test

`GET /v2/runtime/test-revisions/{id}`, management, next to
`GET /v2/runtime/configuration`, which stays as it is.

**Caller**: only the runtime's workload identity. No person, no other service.
No query parameter and no body.

**Answer** `200`: the same document shape as `GET /v2/runtime/configuration`,
including `policyHash`, with `Cache-Control: no-store`. No layout, credential
reference, author name, title or release note. At most 512 KiB.

| Case | Answer |
| --- | --- |
| Id of a published revision or an unexpired copy | 200 |
| Anything else: unknown, expired, deleted, a draft | 404 `test_revision_not_found` |
| No or wrong identity | 401 or 403 |
| Parameter or body present | 422 |
| Store unavailable or stored content invalid | 503 |
| Too slow | 504 |

**The runtime refuses the session** when the answer isn't a complete 200, a redirect,
or larger than allowed, when the id or `policyHash` differs from the permit, when it
can't recompute the hash, or when no community is enabled. It never uses the live
revision instead. All of this counts toward the ten-second start limit.

Compatibility: the endpoint is new. An old runtime never calls it. A new runtime
against an old management gets 404 and refuses the session; an old management never
signs a permit that needs it.
