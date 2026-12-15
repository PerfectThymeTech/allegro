# Recording data model

## Ownership and lifetime

| Entity | Required values and invariants |
| --- | --- |
| Availability | Backend setting, default false. No per-user preference. A Test page choice belongs to one start attempt in one tab, never to a profile, cookie or persistent browser store. |
| Recording request | Optional signed extension of a speech permit. Source `test_lab` has no run; `simulated_caller` and `quality_run` require a run ID. Owner is `StartPermit.actor_key` (SHA-256 of UTF-8 tenant ID, NUL, actor ID), the tester or run starter. No display name. |
| Recording | One per admitted recorded voice leg. Immutable v1 ID, environment, owner key, source, optional run ID, conversation ID, leg, published revision ID and number, UTC start. Today `sessionId` identifies the voice conversation and its only leg (1); an agent or generation change is not another leg. No transcript, prompt, tool result or user label. |
| Track | Exactly caller and assistant. Mono 24,000 Hz, PCM16LE before compression. Each has stored byte count, sample count including gaps, observed frame offsets and 20 ms peaks. Both begin at session zero; pad gaps and the shorter side with silence. |
| Commit | One atomic pair of track windows with peak vectors, cumulative sizes, common duration, seek index and state. See [media v1](contracts/media.md). No secondary media index, untracked file or permanent mix. |
| Audit | One management operation ID per attempt, UTC timestamp and `dayBucket`, actor key or fixed anonymous/system actor, action, recording ID **or** run ID and deleted count, outcome, bounded reason and correlation ID. Never persist invalid raw identifiers. No audio, peaks, text, URLs or claims. Use the existing management `call-audit` TTL (`int`: 86,400 s), not audio retention. |

An opaque recording ID is `t_` + 32 random lower-case hex digits, or `r_` +
32 hex run digits + `_` + 32 random hex digits. Run IDs are unique per
environment, assigned by a trusted issuer and never reused. Fixed syntax maps
to `v1/test/<random>` or `v1/run/<run>/<random>` in the configured container;
no caller-supplied paths. The ID is a locator, not authority. Verify the stored
scope, owner, source and IDs against the request before any disclosure. A run
has one starter; never infer ownership from a tester role.

## State transitions

```mermaid
stateDiagram-v2
    [*] --> Unrecorded: no request or policy refuses
    [*] --> Capturing: eligible at ready
    Capturing --> Complete: normal end and final commit
    Capturing --> Incomplete: bound or failure with prefix
    Capturing --> Failed: failure without prefix
    Capturing --> Unrecorded: no exchanged frames
    Complete --> Unreadable: owner deletion or expiry
    Incomplete --> Unreadable: owner deletion or expiry
    Failed --> Unreadable: owner deletion or expiry
    Unreadable --> [*]: object removed
```

- `Capturing` is internal, never a playable finished state. Create on first
  accepted frame, with immutable metadata. A short call flushes a partial
  window. A clean close, including a completed goodbye, can be complete;
  disconnect, cancellation or unconfirmed flush cannot. Preserve sent frames
  on interruption. If a terminal append fails, treat a nonterminal object
  older than the absolute 600 s limit plus 15 s drain as incomplete with its
  committed prefix, failed if empty. If creation itself failed, the terminal
  failure event is the only available evidence; never invent playable bytes.
- Start is the `ready` UTC instant, not last access or upload. At `start +
  2,592,000 s` deny all reads, including later ranges. Explicit deletion
  removes the whole object immediately; deletion of an existing open object
  prevents further appends. No retry may recreate it. Run deletion requires
  quiescence as defined in [management v1](contracts/management.md).
- Audio, timing, peaks and identifying metadata are personal data with the
  same regional boundary and deletion. Only action evidence follows audit
  retention. A future #158 copy requires current playback **and** dataset
  permissions and disclosure of changed access and retention. It never
  changes the original expiry. No copy operation, conversation deletion,
  searchable library or playback screen here.
