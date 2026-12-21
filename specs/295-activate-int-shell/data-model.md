# Release states

One revision binds an immutable management image, shell choice, nonsecret
settings and reviewed fingerprint. No new account, session field or persistent
record. A request cannot change that binding. The table defines the optional
string `application.management_shell` within `app_environment`. The existing
`application.shell_v2` group remains separate; its fields and the derived
environment code follow the [display contract](../127-app-shell-v2/contracts/shell.md).

| Proposed selection | Required inputs | Serving result |
| --- | --- | --- |
| Omitted or `legacy` | Existing review for live mode; ignore display fields when computing it | Legacy export and registry, including on upgrade and rollback. Local mode stays health-only. |
| `v2` | Live `int`, complete validated display, matching v2 review and export | V2 only, with the [existing session and access rules](../127-app-shell-v2/contracts/shell.md). |
| Unknown, wrong target, incomplete or mixed release | None acceptable | Reject the candidate before readiness; do not change the working revision. |

The environment validator still rejects malformed proposed display groups even
when legacy is selected. This is distinct from ignoring stray display values
on an already deployed legacy process. A failed promoted revision requires
restoring the entire previous binding, not changing one field in place.
