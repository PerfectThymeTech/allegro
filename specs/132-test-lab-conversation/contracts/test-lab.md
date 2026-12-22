# Candidate `/test` UI and event contract

Applies only to the isolated v2 binding. No new request, event, role or
storage contract. See [view state](../data-model.md) and [existing endpoints](../../../docs/conversation-endpoints.md).

## Controls and admission

- Preserve the shell's current Test Lab link, role denial and `/configuration/test`
  redirect. The server requires editor **and** tester, or tester with
  `TESTER_ONLY_TESTS`, for entry, control events, recording availability,
  `POST /v1/console/tickets`, the `/v1/console/sessions` socket and data calls.
  Keep origin, CSRF, session and permit checks. No workload credential in the browser.
- Idle shows Not started, Message, mic and New session. A valid trimmed send
  starts Text; send its pending message once on `ready`. The greeting remains
  a separate reply. Enter sends, Shift+Enter inserts a newline, and Space
  in Message inserts a space. Ignore composing keystrokes and repeated shortcuts.
  Never open the mic for Text or submit text in Voice.
- New session offers Text or Voice. For an active test confirm before any
  teardown. Cancel/Escape restores focus and the existing test. Confirm
  queues only the choice; wait for complete cleanup. For Voice use a fresh
  deliberate mic/start gesture after cleanup for browser permission, not
  automatic capture from an asynchronous callback.
- Show the existing recording choice and disclosure before requesting the
  microphone when available, including direct starts. Use the existing
  availability probe while idle; hide on failure, default off, lock during
  startup and reset between attempts. Only the verified decision describes
  recording. See [recording policy](../../../docs/configuration-guide.md#optional-test-recording).
- In Voice the large mic toggles listening; microphone mute reflects its
  inverse. Space outside interactive controls invokes the available mic action
  only. Independent pressed-state controls flush capture or silence playback
  locally, preserving credit accounting and transcripts. Retain fail-safe
  stops for queued unsafe capture. Audio devices opens by keyboard next to
  the mic, supports Escape/focus return and system defaults.

## Validated events → presentation

| Input | Visible and accessible result |
| --- | --- |
| `ready`, `agent.changed` | Live channel and elapsed time from admission. Use only an already authorized display name for the pinned revision and current agent, else “Agent”. Clear stale attribution immediately. No ID, directory request or handover row. |
| Accepted text submit, `text.delta`, `text.completed`, `text.formatted` | Announce the submitted caller row once. Accumulate reply text including the final chunk; announce once at completion. Replace content silently with the validated allowlisted tree (`createElement`, `textContent`, HTTPS only); retain plain text on invalid formatting. |
| `transcript.delta` | Extend only the current speaker's open row. Close it once at 1,000 ms since the last new text, before appending a different speaker or on session end, whichever comes first. Later words open a fresh row. Never replay the closed prefix. See below. |
| Capture/playback frames | Summarize levels locally by direction, before playback gain, without retaining audio. Use #128 decorative bars and visible duration, no replay. No invented levels when unavailable. |
| Progress, condensation, rules and terminal reasons | Distinct notices, not conversation turns. Preserve service goodbye, failure and slot-recovery messages. No sensitive diagnostics or provider details. |

Measure gaps by monotonic arrival time. Check expiry before accepting more
words even if a timer ran late. Re-arm only for new text, not empty updates,
audio, status or handover. Close by detaching the open row and cancelling
its deadline before announcing; callbacks check mount, session, row and
deadline. A second close is a no-op. This is not evidence of consent,
history, recognition finality or an action. Suppress output on disposal.

Use one polite completion region separate from the non-live streaming
thread. Avoid double announcements from a live ancestor, elapsed time,
waveforms, rerenders or formatting. Keep focus and the reader's scroll
anchor; follow only if already at bottom. Keep bar, thread and composer in
order with **Behind the scenes** on the right, below at ≤1180 px. Trace
and Session are keyboard tabs with empty panels. Use shell Menu below
768 px, visible focus, reduced motion and WCAG 2.2 AA in both themes.
