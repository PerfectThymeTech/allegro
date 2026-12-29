# Research: Console v2 · Judges: speech and tone

## Decisions

**1. One new operation instead of a bigger one for judges.** The existing operation takes 1 MB of JSON
and reads it before it checks the permit. Sound needs 19.2 MB. A separate path lets the larger limit apply
only to sound, and lets every check come before the body is read.
*Rejected*: sound as text in JSON (a third larger, and parsed in memory); a WebSocket (more states to test).

**2. 16,000 samples a second.** The model takes audio files of at most 20 MB
([Microsoft Learn](https://learn.microsoft.com/en-us/azure/foundry/openai/audio-completions-quickstart),
updated 2026-12-16). Ten minutes with 24,000 samples a second and 16 bits are 28.8 MB, with 16,000 they are
19.2 MB. Speech keeps what matters for clarity up to 8 kHz.
*Rejected*: a compressed format, because it needs a new dependency; a shorter limit, because the issue
decided 10 minutes.

**3. Conversion without a dependency.** A short low-pass filter and two of three samples, in plain Python.
Silence is skipped quickly. It must be much faster than the call itself, because it runs on the same event
loop. The ledger records the measured time.

**4. The permit is opened before the body.** For the other judges the permit and the hash of the body are
checked together after reading. Here the signature, purpose, time and first use are checked first, then
the size and the free place, then the body is read, and its hash is compared at the end.

**5. Strict check in the runtime.** The documentation of the speech model names no strict answer format,
so none is requested. The answer must be one JSON object with exactly the two fields. A code fence around
it is removed, because it doesn't change the meaning.

**6. Sound waits in the app that made the call.** The issue decided memory only. Three waiting calls and
the one that is going on are 4 × 19.2 = 77 MB, and at most about 90 MB with the reserve that Python keeps
while a buffer grows. The sound is sent in pieces, so sending needs no second copy.

**7. No model is decided when the run starts.** A run then never waits for this judge, and needs no new
kind of result.

## Not verified

- How the real model answers, how fast it is and what a call costs. No environment has it (#520).
- Whether the ingress of Container Apps passes 19.2 MB within the time. No limit is documented. A refusal
  there gives Error and no wrong score. The first run in `int` checks it with a long call.
