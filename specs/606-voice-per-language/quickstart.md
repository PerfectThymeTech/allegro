# Quickstart: Check a fitting voice for each language

## Automatic checks

From the repository root, once in a new environment:

```bash
uv run --project code/tools --locked python code/tools/scripts/ci.py prepare
uv run --project code/tools --locked python code/tools/scripts/ci.py frontend
```

Then the commands in [tasks.md](tasks.md). They need no Azure and no real voice.

| Done when | Shown by |
| --- | --- |
| Without any choice, everything stays as today | T001 and T002: the same voice, instructions and greeting request. T004: the same published version |
| A German call starts with the German voice, an English one doesn't | T001, T003, T006 and T007 |
| A missing voice falls back, and Channels says so | T001 and T009 |

## Calls before the release (FR-018)

After the merge and the deployment to `int`, and before the release, a maintainer with access does
this and links the result in the pull request or the release record.

1. On Channels, choose Nuri for German. Leave "Expected language" on English. Publish.
2. In Test Lab, start five voice tests with "Published language" and five with German. Expected:
   the first five greet in English with today's voice, the other five in German with Nuri.
3. In one German test, go on in English with whole sentences. Expected: the voice stays and speaks
   English.
4. Let a simulated caller with the language German call once. Expected: Nuri answers in German.
5. Open the conversations. Expected: each shows its voice in the first entry.
6. Set "Expected language" to German, publish, and start one test with "Published language".
   Expected: Nuri greets in German. Set it back and publish.
7. If #613 is in this release: every greeting says once that it is an AI, the German ones in German.

The change passes if all ten greetings of step 2 have the expected language and voice. Otherwise
the release waits, or the choices are removed.

A voice that is no longer offered can't be produced in `int`; the automatic tests cover it.
