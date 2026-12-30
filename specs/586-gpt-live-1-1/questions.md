---
feature: 586-gpt-live-1-1
gate: clarify
round: 1
status: answered
presentation_id: P586C1
---

# Clarify round 1: answered

Presentation ID: **P586C1**

All three questions were answered by @marvinbuss in [the reply of 2026-12-30](https://github.com/PerfectThymeTech/allegro/pull/594#issuecomment-8207382402).
The reply names no presentation ID. Its full sentences were used, and P586C1 is the only list ever posted.

## Ready

None.

## Blocked

None.

## Settled

## Q1: Reply timing

**Question:** Does Foundry accept the field `speech_eagerness`, so that Reply timing stays in this feature?

Why it matters: The issue asks to try the field first. I can't: this session has no sign-in to Azure, and the model
account of `int` accepts only its private network.

**How to try it.** Copy `common.py` and `live_instructions_append.py` from `code/tools/scripts/probes/` to `/tmp/probes`
in the runtime container of `int`, as for the [earlier probes](../007-shared-conversation-history/quickstart.md#1-probes-int-synthetic-content).
Run both commands there. Each one makes one short voice session with made-up content. Remove the files afterwards.

```sh
cd /tmp/probes
/app/.venv/bin/python live_instructions_append.py --runs 1
/app/.venv/bin/python -c "import live_instructions_append as p; s=p.start_event; p.start_event=lambda i,v: {'type':'session.start','session':s(i,v)['session']|{'speech_eagerness':'low'}}; raise SystemExit(p.main(['--runs','1']))"
```

Look at the first line of each result. The first command is the comparison without the field and must not show `error`.
If the second one shows `passed` or `failed`, the session started: **accepted**. If it shows `error` with the code
`live_provider_error`, `live_not_started` or one that starts with `live_error.`, it's **refused**. With any other error, or
if the first command fails too, the result says nothing; send me the lines. I checked the second command here only with `--preview`, without a call.

**Recommended:** Option C, but only if you don't want to try it now. The better answer is A or B from the two commands: it's what the issue asks for. `yes` takes the setting out of this feature.

| Option | Description |
| --- | --- |
| A | Accepted: I ran the probe, and Reply timing stays in this feature |
| B | Refused: I ran the probe, and Reply timing is left out |
| C | Not tried: Reply timing moves to its own issue, to be tried once gpt-live-1.1 is in int |
| Short | At most 5 words |

**Answer:** C. Not tried, because nothing is run by hand in the container of `int`. FR-013 to FR-017 leave this feature.

Depends on: none. Covers: FR-013 to FR-017 in the [spec](spec.md#functional-requirements).

## Q2: Removing an old voice model

**Question:** May the protected delivery delete a voice deployment that is not in use?

Why it matters: An environment has room for two voice models. Without a deletion, both places stay taken after the
first switch. A deleted deployment can be created again, but there's no quick way back to it until then.

**Recommended:** Option A: otherwise `gpt-live-1.2` couldn't follow later without changing the delivery again. The speech model already works this way (#520).

| Option | Description |
| --- | --- |
| A | Yes, if it is in use neither before nor after that deployment |
| B | No, every deletion stays blocked and both deployments remain |
| Short | At most 5 words |

**Answer:** A, but only one that is in use neither before nor after the deployment.

Depends on: none. Covers: FR-008 in the [spec](spec.md#functional-requirements).

## Q3: Default texts of earlier releases

**Question:** Which stored voice texts count as shipped, so that the runtime puts in the words for the model?

Why it matters: Publishing always stores the voice text, also the default one. After #583, a workflow that was published
earlier contains a default text that is no longer the current one. An own text stays unchanged in both cases; the
documents say which words to change in it.

**Recommended:** Option A: with B, such a workflow would keep the command of `gpt-live-1` until somebody publishes it again.

| Option | Description |
| --- | --- |
| A | The current shipped text and those of earlier releases |
| B | Only the current shipped text |
| Short | At most 5 words |

**Answer:** A: the current shipped text and those of earlier releases.

Depends on: none. Covers: FR-010 and FR-011 in the [spec](spec.md#functional-requirements).

## Superseded

None.

## Record for the agent

```json
{
  "presentation": {
    "gate": "clarify",
    "revision": "commit:9f4ec96c946eb77ec18a51336168e5fb5116d27b",
    "presentation_id": "P586C1",
    "ready_ids": [
      "Q1",
      "Q2",
      "Q3"
    ],
    "prior_ids": []
  },
  "choices": [
    {
      "feature": "586-gpt-live-1-1",
      "prerequisites": [],
      "findings": [],
      "evidence": [
        {
          "feature": "586-gpt-live-1-1",
          "authority": "human",
          "author": "@marvinbuss",
          "answer": "Not tried: Reply timing moves to its own issue, to be tried once gpt-live-1.1 is in int",
          "source": "https://github.com/PerfectThymeTech/allegro/pull/594#issuecomment-8207382402",
          "revision": "commit:9f4ec96c946eb77ec18a51336168e5fb5116d27b",
          "scope": "User Story 3 and FR-013 to FR-017",
          "premises": [
            "The Foundry page does not list the field and says that unknown fields are refused",
            "This session has no Azure sign-in, so a person must run the probe",
            "int has only gpt-live-1 today, so the result covers only that model"
          ],
          "rationale": "Full sentence for Q1 in the reply; it names no presentation ID, and P586C1 is the only list ever posted"
        }
      ],
      "id": "Q1",
      "question": "Does Foundry accept the field speech_eagerness, so that Reply timing stays in this feature?",
      "scope": "User Story 3 and FR-013 to FR-017",
      "premises": [
        "The Foundry page does not list the field and says that unknown fields are refused",
        "This session has no Azure sign-in, so a person must run the probe",
        "int has only gpt-live-1 today, so the result covers only that model"
      ],
      "consequences": "Decides whether the setting and its new field in published versions are planned and built here",
      "options": {
        "A": "Accepted: I ran the probe, and Reply timing stays in this feature",
        "B": "Refused: I ran the probe, and Reply timing is left out",
        "C": "Not tried: Reply timing moves to its own issue, to be tried once gpt-live-1.1 is in int",
        "Short": "At most 5 words"
      },
      "recommendation": "C",
      "rationale": "C applies only if the probe is not run now. It keeps the switch of the model from waiting, and nothing is built on an unproven field",
      "requirements": [
        "spec.md#functional-requirements"
      ]
    },
    {
      "feature": "586-gpt-live-1-1",
      "prerequisites": [],
      "findings": [],
      "evidence": [
        {
          "feature": "586-gpt-live-1-1",
          "authority": "human",
          "author": "@marvinbuss",
          "answer": "Yes, if it is in use neither before nor after that deployment",
          "source": "https://github.com/PerfectThymeTech/allegro/pull/594#issuecomment-8207382402",
          "revision": "commit:9f4ec96c946eb77ec18a51336168e5fb5116d27b",
          "scope": "FR-008 and the edge case of removing a voice model",
          "premises": [
            "Today the delivery blocks every deletion of a voice deployment",
            "The optional speech model may already be deleted this way (#520)"
          ],
          "rationale": "Full sentence for Q2 in the reply; it names no presentation ID, and P586C1 is the only list ever posted"
        }
      ],
      "id": "Q2",
      "question": "May the protected delivery delete a voice deployment that is not in use?",
      "scope": "FR-008 and the edge case of removing a voice model",
      "premises": [
        "Today the delivery blocks every deletion of a voice deployment",
        "The optional speech model may already be deleted this way (#520)"
      ],
      "consequences": "Decides whether an old voice model can be removed, and its place used for the next one, through the normal delivery",
      "options": {
        "A": "Yes, if it is in use neither before nor after that deployment",
        "B": "No, every deletion stays blocked and both deployments remain",
        "Short": "At most 5 words"
      },
      "recommendation": "A",
      "rationale": "Otherwise both places stay taken after one switch, and gpt-live-1.2 could not follow without changing the delivery again",
      "requirements": [
        "spec.md#functional-requirements"
      ]
    },
    {
      "feature": "586-gpt-live-1-1",
      "prerequisites": [],
      "findings": [],
      "evidence": [
        {
          "feature": "586-gpt-live-1-1",
          "authority": "human",
          "author": "@marvinbuss",
          "answer": "The current shipped text and those of earlier releases",
          "source": "https://github.com/PerfectThymeTech/allegro/pull/594#issuecomment-8207382402",
          "revision": "commit:9f4ec96c946eb77ec18a51336168e5fb5116d27b",
          "scope": "FR-010 and FR-011",
          "premises": [
            "Every published version contains a copy of the voice text, also when nobody changed it",
            "#583 is about to change the shipped text"
          ],
          "rationale": "Full sentence for Q3 in the reply; it names no presentation ID, and P586C1 is the only list ever posted"
        }
      ],
      "id": "Q3",
      "question": "Which stored voice texts count as shipped, so that the runtime puts in the words for the model?",
      "scope": "FR-010 and FR-011",
      "premises": [
        "Every published version contains a copy of the voice text, also when nobody changed it",
        "#583 is about to change the shipped text"
      ],
      "consequences": "Decides whether a published workflow with an older default text gets the right words after a switch",
      "options": {
        "A": "The current shipped text and those of earlier releases",
        "B": "Only the current shipped text",
        "Short": "At most 5 words"
      },
      "recommendation": "A",
      "rationale": "With B, a workflow published before #583 would keep the command of gpt-live-1 until somebody publishes it again",
      "requirements": [
        "spec.md#functional-requirements"
      ]
    }
  ]
}
```
