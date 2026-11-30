# Data Model: Allegro Platform Hardening

**Feature**: [spec.md](spec.md) | **Research**: [research.md](research.md)

Everything here is bounded metadata, never conversation content, except where a field is marked as configuration text. Field names are the stored (alias) names.

## Test authority (runtime, Cosmos `browser-test-authority-v1`)

Schema version **1.1.0** (was 1.0.0). The runtime reads 1.0.0 and 1.1.0 and writes 1.1.0 (R15).

| Field | Type | Change | Rule |
|-------|------|--------|------|
| `schemaVersion` | `"1.0.0"` \| `"1.1.0"` | widened | |
| `owners` | map of owner id → UTC time | **new**, default `{}` | At most 16 entries. An owner writes its own entry every 10 s while it owns a slot and removes it when it owns none. Entries older than 1 hour are pruned on any write. |
| `slots` | list of test slots | unchanged | At most 5 |

## Test slot

| Field | Type | Change | Rule |
|-------|------|--------|------|
| `phase` | `starting` \| `active` \| `closing` \| `ending` \| `cleanup_pending` | **`closing` added** | See the state diagram |
| `lastUserAt` | UTC time \| null | **meaning widened** | The idle clock start: the caller's last speech or the last change from busy to listening, or a busy renewal (R8). `idleExpiresAt = min(lastUserAt + idleSeconds, expiresAt)` stays the invariant. |
| `closing` | object \| null | **new** | Present only in phase `closing`, and kept through `ending` and `cleanup_pending` for the record |
| `closing.reason` | `inactivity` \| `time_limit` \| `other` | new | |
| `closing.startedAt` | UTC time | new | ≥ `readyAt` |
| `closing.closeBy` | UTC time | new | `startedAt < closeBy ≤ expiresAt`. For `inactivity`: `closeBy ≤ idleExpiresAt + 15 s` at the moment closing began. For `time_limit`: `closeBy = expiresAt − 1 s`. For `other`: `closeBy ≤ min(expiresAt, authExpiresAt) − 1 s`. |
| `fencedAt` | UTC time \| null | **new** | Set when the slot enters `ending`; required when `terminalFence` is true |

**Deadline checks**: in phase `closing`, admission gates use `closeBy` instead of `idleExpiresAt` and refuse every new attempt except the goodbye's model attempt and the GPT-Live session already bound.

**Invariant changes**: `terminalFence` stays true exactly in `ending` and `cleanup_pending`. `closing` is not terminal: the GPT-Live session keeps running for the goodbye.

## Cleanup evidence

| Field | Type | Change | Rule |
|-------|------|--------|------|
| `kind` | `no_external_attempt` \| `work_disposed` \| `speech_session_closed` \| `released_unconfirmed` | **`released_unconfirmed` added** | |
| `unconfirmed` | list of `live` \| `model` | **new**, only with `released_unconfirmed` | Not empty. `live` means GPT-Live did not confirm `session.closed` within 5 s and the runtime closed the socket. `model` means a model attempt was still unsettled at the close deadline and was cancelled locally. |
| `closure` | closure receipt \| null | unchanged | Null for `released_unconfirmed` when `live` is unconfirmed |

`released_unconfirmed` is accepted by `admission.release` and by the sweep, and only after the local disposal of every unconfirmed resource (`disposalRef`). The unsettled attempts are marked settled with a `released-unconfirmed-` settlement reference, so the attempt watermarks still match (FR-016).

## Slot state

```mermaid
stateDiagram-v2
    [*] --> starting: reserve (permit)
    starting --> active: ready
    starting --> ending: start failed
    active --> closing: idle limit / time limit / other server reason (voice, connection works)
    active --> ending: tester stops / failure / restart / broken connection
    closing --> ending: goodbye delivered, or closeBy reached
    closing --> ending: failure during the goodbye
    ending --> cleanup_pending: evidence written
    ending --> [*]: released (verified or released_unconfirmed)
    cleanup_pending --> [*]: released
    note right of ending
        fencedAt set; the sweep releases any slot
        fenced 20 s ago (R7.2)
    end note
    note left of active
        owner heartbeat older than 20 s:
        the sweep fences and releases (R7.3)
    end note
```

## Voice session (runtime, in memory)

| Entity | Fields | Rules |
|--------|--------|-------|
| **Listening state** | `busy` (bool), `busySince`, `lastOutputAt`, `lastRenewalAt` | Busy while a delegation is in flight, GPT-Live output arrived in the last 0.5 s (background sound included), browser playback is pending, or a greeting or goodbye is being produced. Busy → listening calls `renew_idle`. While busy, `renew_idle` runs every 10 s. |
| **Server-side end** | `reason`, `startedAt`, `closeBy`, `goodbye` (`delivered` \| `fallback` \| `not_delivered`), `cancelledWait` (bool) | One per session at most. Created by `begin_closing`. Reported in `test.session.end` and in the `ended` message. |
| **Wait with feedback** | `delegationId`, `startedAt`, `remarks` (0–10), `lastRemarkAt`, `cueIndex`, `endReason` (`answer` \| `failed` \| `cancelled` \| `budget` \| `closing`) | One per open delegation. Remarks at 2.5 s and then every 10 s after the last remark or agent progress report. Ends on the first answer output or one of the end reasons. Reported in `test.wait`. The waiting sound is not tracked: it comes only from the voice prompt (R11). |

## Voice prompt

The shipped voice instructions (the GPT-Live prompt) get one sentence at their end, the waiting-sound instruction of [research R11](research.md#r11-waiting-sound-in-the-voice-prompt). It is byte-equal in `services/modality_defaults.py` (runtime) and `services/default_prompts.py` (management). There is no setting.

## Configuration (management)

No schema version change. One rule:

| Field | Type | Change | Rule |
|-------|------|--------|------|
| `communities[].routingDescription` | string, ≤ 4 KiB | **non-blank required** on save and publish, in every version | Empty or only whitespace fails with `community_description_required`, naming the community (FR-012). Revisions already stored load unchanged (FR-014). |

## Dependency record (documentation)

`docs/library-decisions.md`, section "Versions kept below the latest":

| Column | Content |
|--------|---------|
| Ecosystem | Python, frontend, image, action, Node, Terraform, provider, Python runtime |
| Package | Name |
| Kept | Version kept |
| Latest | Latest version on the review date |
| Reason | Why it cannot move (for example "no cp315 wheel") |
| Revisit | The event or date that triggers a new attempt |

## Security exception

- **Dependencies**: entries in `code/dependency-mirror-gaps.yaml`, with the existing schema: ecosystem, package, version, advisory, fixed version, owner, reason, verified and expiry dates.
- **Code and secret scanning findings**: rows in `docs/security.md` ("Feature 008 security review"): alert, severity, reason, risk, owner, review date.
