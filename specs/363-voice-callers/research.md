# Research: Console v2 · Simulated callers: voice callers

Checked in the code on 2026-12-28.

| Decision | Reason | Not chosen |
| --- | --- | --- |
| The text model writes the caller's words, the voice model speaks them | The voice model gives no countable answer about goals, and can't be told when to stay silent. The agents' answers are spoken the same way today | The voice model plays the caller alone: natural, but turns, goals and "None" couldn't be kept |
| A new path in the runtime for the caller's side | Only the runtime reaches the voice model and counts its five conversations | A voice session from the management app: a new grant, and it wouldn't count |
| The caller's side is a normal voice conversation without greeting, agent work and record | Limits and cleanup exist and are tested | A second kind of slot |
| One fixed technical name for the caller's side | Admission refuses a second conversation of the same name, so "one voice call at a time" holds with two instances too | A lock in one instance only |
| One optional field in the start permit binds it to the caller | Every start checks it in one place, so a permit works only on its own path | A third kind of permit |
| The model request is made inside the new path | `/v1/evaluation/caller-turn` needs a stored text conversation, which a call doesn't have | Changing its rules for judges and text callers |
| The app plays both sides on one clock | Sound can arrive earlier than it is heard. Interruptions and times only make sense in heard time | Times from the arrival of the sound |
| Mixed sound for Listen in | One stream to play, and overlaps are heard as in the call | Two streams that the browser must keep together |
| Parts appear when they are finished, with the 2-second timer of #156 | The stop time is known then, and no second way to update the page is needed | Words that grow live |

## Findings

- `StartPermit` allows `origin` only for text, in both apps. `simulated_caller` is already an allowed
  origin of voice conversation records.
- A voice conversation lasts at most 600 seconds, as long as the longest caller limit of 10 minutes.
- The runtime starts its goodbye 25 seconds before that limit (`END_LEAD` in `session_end.py`), so a
  call with 10 minutes ends early. The permits of a call are valid for 12 minutes and don't end it.
- The runtime lets a voice connection go after 10 seconds without a message. The clock's constant
  sound keeps Allegro's side open. The caller's side takes no sound, so it needs a regular `ping`.
- The idle clock counts only while a side listens, and `renew_idle` in `admission.py` restarts it. The
  new path can call it every 10 seconds, so no limit of other conversations changes.
- The sound of the voice model has no time, and its words come separately with times that drift by
  seconds. So words can only be placed by order of arrival. That is close only while
  the voice model sends in real time. The last measurement showed that
  (`specs/004-int-environment-setup/research.md`), but older ones there showed a long answer within
  seconds. The runtime passes words on at once and holds back sound, so words would then run ahead.
- A sample of 256 or more counts as speaking, as the runtime does today.
- The voice model sends sound for the whole call, silence with peaks of up to 34 included (measured in
  `int`, R8 of feature 008). So only sound of 256 or more shows that a side has something to say.
- Today every voice session gets constant sound from a microphone. Whether the voice model also speaks
  without any input isn't documented, so the caller's side gets silence.
- `append_context` takes at most 500 bytes per part; `split_reply` splits longer words.
- Without the `recording` field in the permit the runtime makes no recording.
- #318 only stores clips, and #356 hasn't merged. There is no way to send generated speech to reuse.
- #155 and #374 can read the interruptions from the times: a caller's part starts before the agent's
  part stops.
- Whether the voice model speaks the words exactly and in the asked accent can only be tried on the
  real model. The first call in `int` does that, with made-up data, and measures how fast its sound comes.
