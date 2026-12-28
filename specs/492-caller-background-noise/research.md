# Decisions: background noise

Checked on 2026-12-28 against `main` with #508 and #512, and with a trial script outside the repository.

| # | Decision | Why | Not chosen |
| --- | --- | --- | --- |
| 1 | Mix in the app, in the step that passes the caller's sound on | It already has both sounds, the clock and the listeners. The runtime stays as it is | In the runtime: a new field and a contract for a test feature |
| 2 | Keep the clean voice for all decisions and times | The person's answer. The trial sounds have peaks of 854 (train) to 3,581 (street), and the app takes 256 for speech | A higher limit for speech: soft words would be lost |
| 3 | Sound files made by a script, kept in the repository | The person asked for a script. Files can be listened to, replaced one by one, and need no time at the start | Making them when the app starts: up to 1.6 s each, and nothing to listen to |
| 4 | Equal strength in the files, level set when loading | Another level is one number, not a new file | Levels in the files: a change needs the script and three new files |
| 5 | One fixed reference for normal speech, 26 dB below full scale | Simple and the same in every call. A usual working level for speech, taken from general knowledge and not confirmed with a source | Measuring each voice first: the noise would start late and change |
| 6 | 8 seconds for each sound | Long enough for two passing cars, 384 KB for each file | 30 seconds: 4.3 MB for all |
| 7 | Compare the whole text, without capital letters and outer spaces | The person's answer: no noise for any other text | Looking for words in the text |

## Findings

- **The caller's voice wasn't measured.** This environment has no voice model. Decision 5 is
  therefore an assumption until the first call in `int`.
- **Sound isn't activity in the runtime.** `services/conversation.py` restarts the clock for silence
  when words of the caller were written down, and `services/listening.py` while Allegro is busy. The
  existing test `test_speech_transcript_budget_is_volatile_and_only_verified_user_speech_refreshes_idle`
  covers it.
- **The amount of data doesn't change.** The app already sends a frame every 20 ms, silence included.
- **Trial of the three sounds** (Python 3.15, fixed start value, equal strength of 3,277):

  | Sound | Step from the end to the start | Largest step inside | Time to make |
  | --- | --- | --- | --- |
  | Train | 278 | 5,631 | 0.6 s |
  | Street | 103 | 10,786 | 0.4 s |
  | Office | 193 | 20,993 | 1.6 s |

  This shows that the loop works. Nobody has listened to these sounds.
- **One step takes 0.07 ms** to mix, out of 20 ms.
- **Packaging needs no change.** The image copies the whole `management_app` folder, and Git treats the
  WAV files as binary.
- **#513** changes how runs start calls. No file of this plan belongs to runs.
