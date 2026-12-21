# Test Lab view state

One authorized mount owns at most one engine. No schema change. Keep
`TestConsoleState` and the closed 8 KiB `ConsoleSnapshot` metadata contract.
Never bind message inputs, transcript, audio, levels or permits to Reflex.

| Browser-only value | Lifetime and invariants |
| --- | --- |
| `Session.identity`, `Session.mode`, `Session.display` | Attempt epoch, socket, validated session/revision identity, fixed mode (`text` or `speech`), current label, start tick at `ready`, final elapsed time and public outcome. Only matching callbacks may update it. IDs are internal, not labels. |
| `Intent.firstSend`, `Intent.replacement` | One trimmed first send (1–4096 UTF-8 bytes) for the new Text attempt **or** a pending replacement channel. Consume once; discard on cancellation, failure or disposal. Never carry draft text, previous agent, recording choice or conversation ID into a replacement. |
| `Thread.rows`, `Thread.replies` | Ordered caller/agent rows and separate status rows. A row has local identity, speaker, channel, time since admission, label at creation, visible content and completion state. Key text streams by message ID; keep the existing two active reply counters and two recent formatting targets. |
| `Voice.openRow`, `Voice.deadline` | One speaker, unannounced text, earliest start/latest end in milliseconds, last new text tick and one cancellable deadline. Duration uses the time span, not the one-second display delay. No service-side turn ID. |
| `Voice.peaks` | Bounded per-speaker normalized peak summaries (at most 120 bars per clip, compact older bins as necessary) from existing capture/output frames, not stored PCM. Keep only current-session summaries. Discard unmatched samples on teardown; never attach old levels to the next session. |

Count new rows, status, text and existing overhead **before** appending:
128 rows, 256 KiB total, 64 KiB voice transcript, 64 KiB per text reply.
Keep the existing frame/control bounds and overflow stop path. Do not grow
a parallel history for announcements. Backend text remains owner-only for
30 days after the last turn; voice transcripts never leave session scope.
The existing optional recording policy is independent of display state.

## Transitions

| From → to | Guard and effect |
| --- | --- |
| Entry → idle | Authorized fresh mount only. No resume. |
| Idle → connecting → live | Lock immediately on a valid action. Voice permission precedes the ticket. A validated `ready` pins identity and starts the monotonic clock. Unavailable media or denial releases local resources and allows Text without a voice ticket. |
| Live → live | Cancel replacement with no side effects. Only the current mode processes input. Handover changes attribution, not channel or elapsed time. |
| Live → stopping | End or confirm replacement: stop input and media immediately, settle pending displayed words once, disable starts and keep the current socket eligible only for its terminal outcome. |
| Live/stopping → ended | Normal terminal event with complete cleanup: freeze the clock, preserve the reason and bounded read-only view. Only a confirmed pending replacement can proceed without another New session action. Purge before the fresh start. |
| Active → failed or cleanup pending | Preserve actionable errors and existing recovery notices. An active work error is not a terminal event. A missing receipt, timeout or pending cleanup blocks automatic restart; never show successful End. Keep the existing safe retry path, not a timer-based unlock. |
| Any → disposed | On navigation, page hide, sign-out, expiry, loss of authorization or unmount, fence callbacks and stop, cancel deadlines, erase the entire view including announcements and drafts even when already terminal. Preserve the shell's content-free departure notice. |
