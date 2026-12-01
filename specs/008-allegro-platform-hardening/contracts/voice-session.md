# Contract: Voice session (runtime ↔ management relay ↔ Test page)

**Owner**: runtime `api/voice.py`, `services/session_end.py`, `services/wait_feedback.py`, `services/modality_defaults.py`; management `adapters/test_session_client.py`, `adapters/relay_frames.py`, `components/live_audio_js.py`, `state/test_console.py`, `services/default_prompts.py`. Documented in `docs/conversation-endpoints.md` and `docs/management-frontend.md`.

## Server control messages

| Message | Change | Fields |
|---------|--------|--------|
| `ended` | **codes widened** | `code`: `stopped` (tester) \| `inactivity` \| `time_limit` \| `ended_by_server`; `cleanupStatus`; optional `correlationId`. The browser's rule "`ended` ⇔ `stopped`" becomes "`ended` ⇔ one of these four codes". |
| `error` | unchanged | Still used for failures and broken connections (FR-023). `cleanupStatus` stays `active`, `complete` or `pending`. |

There is no new message for waits: the waiting sound, if the voice model makes it, is ordinary GPT-Live output audio. The management relay passes the new `ended` codes through unchanged and accepts the old and new runtime during the rollout (management deploys first).

## Test page behavior

| Situation | Shows |
|-----------|-------|
| Waiting sound during a wait | Nothing new. It is played like any assistant audio, and the loudspeaker switch silences it. |
| `ended` `inactivity` | Status row: "The call ended because there was no response." |
| `ended` `time_limit` | Status row: "The call reached its time limit and ended." |
| `ended` `ended_by_server` | Status row: "The call was ended by the service." |
| `error` after a failure | As today, plus: "You can start a new test in a few seconds." |

## GPT-Live usage (runtime)

| Purpose | Event | Content |
|---------|-------|---------|
| Progress remark | `session.commentary.append` with the open `delegation_id` | One cue from a closed list of application-authored guidance: one short sentence, in the conversation's language, different wording from earlier remarks, no results or promises. No caller or model text is copied into it. ≤ 500 bytes. |
| Waiting-sound instruction | voice instructions (shipped default GPT-Live prompt) | The sentence from [research R11](../research.md#r11-waiting-sound-in-the-voice-prompt), byte-equal in runtime and management. The runtime sends nothing else for the sound. |
| Goodbye | `session.commentary.append`, `delegation_id: null` | The Goodbye agent's text, split like the greeting (`split_reply`), each part ≤ 500 bytes |
| Fallback goodbye | `session.commentary.append`, `delegation_id: null` | "End the call now: thank the caller and say goodbye in one short sentence, in the language of the conversation." |
| Closing | caller audio | Not forwarded after `closing` begins. Capture credit continues, so the browser does not stall. |
| End | `session.close` | After the goodbye is delivered or at `closeBy`. A missing `session.closed` within 5 s leads to a local socket close and `released_unconfirmed` ([test-authority.md](test-authority.md)). |
| Keepalive | WebSocket ping | Every 10 s (was 20 s), timeout 5 s |

## Client silence

10 s without any frame from the client (capture audio, `audio.played`, ping or control) ends the voice test as a lost browser connection. Today's browser sends capture frames continuously and pings while muted, so a working page never reaches the limit.

## Server-side end sequence

```mermaid
sequenceDiagram
    autonumber
    participant B as Test page
    participant M as Management relay
    participant R as Runtime
    participant A as Test authority
    participant G as Goodbye agent (text model)
    participant L as GPT-Live
    Note over R: idle limit reached while listening,<br/>or expiresAt − 25 s
    R->>A: begin_closing(reason, closeBy)
    R->>R: cancel an open wait (remarks stop)
    R->>R: stop forwarding caller audio
    R->>R: lifecycle handover → Goodbye (quiet)
    R->>G: write goodbye (reason, history), budget 5 s
    alt goodbye text within 5 s
        G-->>R: goodbye text
        R->>L: commentary.append(goodbye parts)
    else no text after 5 s
        R->>L: commentary.append(fixed goodbye guidance)
    end
    L-->>R: output audio and transcript
    R-->>M: audio
    M-->>B: audio (played, acknowledged)
    Note over R: delivered: output seen and playback drained 0.5 s<br/>or closeBy reached
    R->>L: session.close
    L-->>R: session.closed (or 5 s timeout → local close)
    R->>A: release (verified or released_unconfirmed)
    R-->>M: ended (inactivity | time_limit | ended_by_server)
    M-->>B: ended → status row
```

## Wait sequence

```mermaid
sequenceDiagram
    autonumber
    participant B as Test page
    participant R as Runtime
    participant W as WaitFeedback
    participant T as Text agents
    participant L as GPT-Live
    L-->>R: delegation.created
    R->>T: work (budget 30 s)
    R->>L: thinking.append(quiet note)
    R->>W: start(delegation)
    opt the voice prompt's waiting-sound instruction is followed
        L-->>R: soft wordless sound in the pauses (decided by GPT-Live)
        R-->>B: audio, like any output
    end
    W->>L: +2.5 s commentary(remark cue 1) → first remark
    loop every 10 s while no answer
        W->>L: commentary(next remark cue) when nobody is speaking words
    end
    T-->>R: result
    R->>L: commentary(answer parts)
    L-->>R: answer audio (GPT-Live stops the sound)
    R-->>B: answer audio and transcript
    W->>W: end (answer)
```
