---
feature: 502-records-fair-reading
gate: clarify
round: 1
status: answered
presentation_id: R502-1
---

# Clarify round 1: answered

All three answers came in [this comment](https://github.com/PerfectThymeTech/allegro/pull/507#issuecomment-8162052281). Decided by Copilot under the
[standing instruction](https://github.com/PerfectThymeTech/allegro/issues/176#issuecomment-8077649685), posted from the account of
marvinbuss, and not a personal decision of his.

## Ready

None.

## Blocked

None.

## Settled

- **Q1, which reads count:** A. The Conversations page only, over all tabs of a person. The Overview stays shared, and the export doesn't count.
- **Q2, the older tab:** A. The messages the page already has, with Retry. Nothing repeats by itself.
- **Q3, too long a time at the runtime:** A. It starts, takes calls, stores no records and logs a warning.

# Record for the agent

```json
{
  "presentation": {
    "gate": "clarify",
    "revision": "commit:ff7eea2ccefac8dba165a5d824a0d131827d03a8",
    "presentation_id": "R502-1",
    "ready_ids": [
      "Q1",
      "Q2",
      "Q3"
    ],
    "prior_ids": []
  },
  "choices": [
    {
      "feature": "502-records-fair-reading",
      "id": "Q1",
      "question": "Which reads of records count for the limit of one at a time per person?",
      "decision": "per-person-read-scope",
      "scope": "Reads of records that the console starts",
      "premises": [
        "The runtime reads for four requests at once and refuses more",
        "Each Conversations tab reads on its own today",
        "The Overview shares one read between all people"
      ],
      "consequences": "Decides which reads can end each other and how many places one person can take",
      "prerequisites": [],
      "options": {
        "A": "The list, \"Show 50 more\" and the number on the Conversations page, over all tabs of a person. The Overview stays shared: it can still take two of the four places for a moment",
        "B": "As A, and the Overview reads separately for each person and counts too. More reads in total, and opening the Overview ends a read on the Conversations page"
      },
      "recommendation": "A",
      "rationale": "Only the Conversations page starts reads for one person. The Overview already shares its reads and starts them at most once a minute per time range.",
      "requirements": [
        "specs/502-records-fair-reading/spec.md#FR-001"
      ],
      "findings": [],
      "evidence": [
        {
          "feature": "502-records-fair-reading",
          "authority": "human",
          "author": "marvinbuss",
          "answer": "The list, \"Show 50 more\" and the number on the Conversations page, over all tabs of a person. The Overview stays shared: it can still take two of the four places for a moment",
          "source": "https://github.com/PerfectThymeTech/allegro/pull/507#issuecomment-8162052281",
          "revision": "commit:ff7eea2ccefac8dba165a5d824a0d131827d03a8",
          "scope": "Reads of records that the console starts",
          "premises": [
            "The runtime reads for four requests at once and refuses more",
            "Each Conversations tab reads on its own today",
            "The Overview shares one read between all people"
          ],
          "rationale": "Explicit reply to Q1 in clarify"
        }
      ],
      "presented": {
        "gate": "clarify",
        "revision": "commit:ff7eea2ccefac8dba165a5d824a0d131827d03a8",
        "presentation_id": "R502-1",
        "status": "settled"
      }
    },
    {
      "feature": "502-records-fair-reading",
      "id": "Q2",
      "question": "What does an older Conversations tab show when a newer read of the same person ends its read?",
      "decision": "replaced-read-state",
      "scope": "A Conversations tab whose read was ended by the same person",
      "premises": [
        "The issue says that a newer read replaces the older",
        "The page has messages with a retry for the list, more rows and the number"
      ],
      "consequences": "Decides the text and the retry in the older tab",
      "prerequisites": [],
      "options": {
        "A": "The messages the page already has, such as \"Conversations unavailable\" with Retry. Nothing repeats by itself",
        "B": "A new message that says another tab of yours is reading, with Retry",
        "C": "It keeps loading and reads again by itself once the newer read is done"
      },
      "recommendation": "A",
      "rationale": "It needs no new text, and two tabs can't keep ending each other's reads.",
      "requirements": [
        "specs/502-records-fair-reading/spec.md#FR-002"
      ],
      "findings": [],
      "evidence": [
        {
          "feature": "502-records-fair-reading",
          "authority": "human",
          "author": "marvinbuss",
          "answer": "The messages the page already has, such as \"Conversations unavailable\" with Retry. Nothing repeats by itself",
          "source": "https://github.com/PerfectThymeTech/allegro/pull/507#issuecomment-8162052281",
          "revision": "commit:ff7eea2ccefac8dba165a5d824a0d131827d03a8",
          "scope": "A Conversations tab whose read was ended by the same person",
          "premises": [
            "The issue says that a newer read replaces the older",
            "The page has messages with a retry for the list, more rows and the number"
          ],
          "rationale": "Explicit reply to Q2 in clarify"
        }
      ],
      "presented": {
        "gate": "clarify",
        "revision": "commit:ff7eea2ccefac8dba165a5d824a0d131827d03a8",
        "presentation_id": "R502-1",
        "status": "settled"
      }
    },
    {
      "feature": "502-records-fair-reading",
      "id": "Q3",
      "question": "What does the runtime do if it still gets a storage time above the limit?",
      "decision": "runtime-overlong-ttl",
      "scope": "Start of the runtime with a storage time above 30 (test) or 90 (production) days",
      "premises": [
        "An invalid storage time for records switches recording off today and calls go on",
        "An invalid storage time for the text history stops the start"
      ],
      "consequences": "Decides if a wrong storage time stops calls or only the recording",
      "prerequisites": [],
      "options": {
        "A": "It starts and takes calls, stores no records and logs a warning",
        "B": "It refuses to start, as it does for the text history. No calls until the value is corrected"
      },
      "recommendation": "A",
      "rationale": "This is what the runtime does today with an invalid storage time for records. The check after the deployment then fails, so it isn't missed.",
      "requirements": [
        "specs/502-records-fair-reading/spec.md#FR-007"
      ],
      "findings": [],
      "evidence": [
        {
          "feature": "502-records-fair-reading",
          "authority": "human",
          "author": "marvinbuss",
          "answer": "It starts and takes calls, stores no records and logs a warning",
          "source": "https://github.com/PerfectThymeTech/allegro/pull/507#issuecomment-8162052281",
          "revision": "commit:ff7eea2ccefac8dba165a5d824a0d131827d03a8",
          "scope": "Start of the runtime with a storage time above 30 (test) or 90 (production) days",
          "premises": [
            "An invalid storage time for records switches recording off today and calls go on",
            "An invalid storage time for the text history stops the start"
          ],
          "rationale": "Explicit reply to Q3 in clarify"
        }
      ],
      "presented": {
        "gate": "clarify",
        "revision": "commit:ff7eea2ccefac8dba165a5d824a0d131827d03a8",
        "presentation_id": "R502-1",
        "status": "settled"
      }
    }
  ]
}
```
