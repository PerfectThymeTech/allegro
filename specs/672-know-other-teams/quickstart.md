# Quickstart: check that agents know the other teams

Run the commands from the repository root. In a new environment, run
`uv run --project code/tools --locked python code/tools/scripts/ci.py prepare` once first.

## 1. The runtime

```bash
uv run --directory code/backend --no-sync python -m pytest -q tests/integration/test_know_other_teams.py \
  tests/integration/test_unsure_handover.py tests/unit/test_handover_rules.py \
  tests/unit/test_conversation.py tests/unit/test_observability.py tests/load/test_handover_capacity.py
```

Expected: without a connection between the communities, each of the 4 agents of R16 is told what the other community and
its agents do, in text and in voice. Tech Desk is told the same with the connection. After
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

Then check an unsure agent in the same round, in text and with the platform rules that the revision has stored (Q14).
At Technical Support, ask for something that fits no team clearly, for example "I have a question about something
else, can you help?". Use at most three tries, each with another request.

Expected: in at least one try, the agent hands over to Routing instead of refusing or only asking a question back, and
Routing then finds a team or asks what it is about. If no try does, open a new issue. The acceptance of this issue
stays the call "E2E 09".

The record shows every handover to Routing without a target community, also if the agent named one. So this check can't
tell "not sure" from a named community. What the model is offered, and which communities Routing may then reach, is
proven by `test_unsure_handover.py` in step 1.

Record the results in the pull request or the release record.
