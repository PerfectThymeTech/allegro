# Shell data and lifecycle

No new persistent records. The application selects one immutable view of these
objects at construction; concurrent apps and tests do not mutate module globals.

| Object | Fields and invariants |
| --- | --- |
| Page | Unique `Page.id` and exact canonical `Page.route`; ordered `Page.group`, label, breadcrumb, icon, title stem, card description, access rule, content/load binding, optional `Page.badgeProvider` and `Page.aliases`. Legacy metadata preserves the old ID, route, position, labels, icon and title where they differ. |
| Access rule | `Page.access` is editor, editor-or-tester, or tester plus editor unless the existing reviewed tester-only exception is enabled. Derived from server roles, never from profile text or browser input. |
| Display settings | `Display.code`, `Display.name`, `Display.description`, `Display.tenant` are nonempty, trimmed plain strings as a single optional binding. Code is the uppercase environment name; human name, description and tenant display name are reviewed separately from identifiers. Reject control characters and blank or partial bindings. |
| Session | Existing identity, `Session.roles`, permitted `Session.pages` in registry order, expiry and CSRF fields. Only the v2 profile adds display settings and optional `Session.badges`. No persistence in browser storage. |
| Badge | One per permitted page at most. Plain `Badge.text`, supported count-badge `Badge.variant` and descriptive `Badge.accessibleText`. No cross-session cache. |

Derive both route tables from the [page matrix](spec.md#functional-requirements).
Validate uniqueness within each version: an alias cannot shadow a canonical
path or target another alias. In legacy mode `/settings` and `/communities`
are canonical, not redirects. Preserve login as a separate non-management route.

```mermaid
flowchart TD
    Visit[Visit route] --> Alias{Legacy bookmark in selected version?}
    Alias -->|Yes| Canonical[Replace with fixed canonical path]
    Alias -->|No| Probe[Check session]
    Canonical --> Probe
    Probe -->|Invalid or expired| Login[Sign in without deployment labels]
    Login -->|Successful callback| Visit
    Probe -->|No permitted pages| None[No access and Sign out]
    Probe -->|Page denied| Denied[Shell with Role required]
    Probe -->|Allowed| Page[Shell with existing content]
    Page -->|Sign out or expiry| Login
    Denied -->|Sign out or expiry| Login
```

Do not let an earlier request restore a stale session or title. On extension
refresh the same profile shape. A role change rebuilds links and badges from
the new permission set; it cannot authorize an operation by itself.
