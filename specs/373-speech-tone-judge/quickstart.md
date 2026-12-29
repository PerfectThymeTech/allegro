# Quickstart: Console v2 · Judges: speech and tone

Every check uses stand-ins. None asks a real model.

```bash
uv run --project code/tools --locked python code/tools/scripts/ci.py prepare
(cd code/backend && uv run --locked pytest tests/contract/test_listen_endpoint.py)
(cd code/management && uv run --locked pytest tests/integration/test_speech_judge.py \
  tests/unit/test_agent_sound.py tests/unit/test_judges_state.py tests/browser/test_judges.py)
uv run --project code/tools --locked python code/tools/scripts/ci.py check
```

| Expect | Proves |
| --- | --- |
| Without identity, permit or an allowed size nothing of the body is read | FR-012, condition of the approval |
| The model gets the sound only as sound, and the instructions only from the runtime and the editor | FR-005, FR-010 |
| Nonsense, a late answer and a wrong form are never a score | FR-006, FR-008 |
| A long call and a silent agent are "Not applicable"; a fourth waiting call and a late model are Error | FR-007 to FR-009 |
| After the run no sound is left, and no log has a word of it | FR-009, FR-013, SC-003, SC-004 |
| The verdict is the same with and without the judge | FR-003, SC-002 |
| Without a speech model the run ends without a result of this judge, and the page says why | FR-011 |

After the maintainer has deployed the speech model in `int` and the review of Q2 is done: add the judge to a
voice caller, start a run with it and one short and one long call, and read both scores.

## Undo

Switch the evaluation setting off before a console from before this feature runs. The runtime can go back
at any time.
