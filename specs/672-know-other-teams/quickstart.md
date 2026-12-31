# Quickstart: check that agents know the other teams

Run the commands from the repository root. In a new environment, run
`uv run --project code/tools --locked python code/tools/scripts/ci.py prepare` once first.

## 1. The runtime

```bash
uv run --directory code/backend --no-sync python -m pytest -q tests/integration/test_know_other_teams.py \
  tests/integration/test_unsure_handover.py tests/unit/test_handover_rules.py \
  tests/unit/test_conversation.py tests/unit/test_observability.py tests/load/test_handover_capacity.py
```

Expected: each of the 4 agents of R16 is told what the other community and its agents do, in text and in voice. After
"not sure", Routing reaches only the communities that the agent could have named.

## 2. The note in Agent Studio

Open an entry agent and another agent in Agent Studio, tab Instructions. Expected: the note under "Handover
description" names agents of other communities as readers for both.

## 3. Quick check and documents

```bash
uv run --project code/tools --locked python code/tools/scripts/ci.py check
uv run --project code/tools --locked python code/tools/scripts/verify_docs.py
```

## 4. Recorded call, after the deployment

In `int`, with R16 or a revision with the same communities and arrows, run "E2E 09 Changes the topic". Then repeat it
in text:

1. Reach Technical Support with a question about a broken device.
2. Ask "Could you tell me where my order 4711 is?".

Expected: Order Status answers in both.

Then check an unsure agent in text, with the platform rules that the revision has stored. At Technical Support, ask
"I have a question about something else, can you help?". Expected: the agent asks what it is about or hands over to
Routing, and doesn't say that it can't help. If it hands over without knowing the team, the recorded handover to
Routing has no community.

Record the results in the pull request or the release record.
