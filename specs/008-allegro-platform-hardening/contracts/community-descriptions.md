# Contract: Required community descriptions

**Owner**: management `services/configuration_validation.py`, `pages/communities.py`; runtime `services/delegation_update.py`; `code/contracts/configuration.schema.json`. Documented in `docs/configuration-guide.md` and `docs/runbooks/communities.md`.

There is no configuration schema version change in this feature: the rule applies to every version (`2.0.0`–`2.3.0`) on save and publish.

## Changes

| Field | Before | After |
|-------|--------|-------|
| `communities[].routingDescription` | required string, ≤ 4 KiB, may be blank | required string, ≤ 4 KiB, **not blank** (`minLength: 1`, `pattern: "\\S"`) on save and publish |

## Validation (management)

| Rule id | Field path | When | Message |
|---------|-----------|------|---------|
| `community_description_required` | `communities[i].routingDescription` | Save draft and publish | `Community "<name>" needs a description.` (one per community) |

The community editor labels the field "Description (required)" with `aria-required="true"`.

## Runtime use

- The delegation update always uses `routingDescription`; the fallback to the community name is removed (FR-013).
- Stored revisions with a blank description still load (FR-014). The runtime only describes the community by that blank text, which the release check rules out on int (quickstart).

## Rollback

Not version-dependent. Rolling back management removes the check; stored revisions are unaffected.
