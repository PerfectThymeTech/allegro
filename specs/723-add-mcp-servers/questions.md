---
feature: 723-add-mcp-servers
gate: clarify
round: 1
status: answered
presentation_id: M723A
---

# Open questions: clarify round 1

**Answered** by @marvinbuss in [this comment](https://github.com/PerfectThymeTech/allegro/pull/725#issuecomment-8302775520) on 2 January 2027: Q1: A, Q2: A, Q3: A, Q4: A. The text below is the list as it was asked.

Four decisions were open. Nothing was built yet:

- To accept every recommendation: `@copilot M723A Q1: A, Q2: A, Q3: A, Q4: A`
- Or change single letters. A short answer of up to five words works too, such as `Q3: 24,000 characters`.
- Questions that you leave out stay open.

The [spec](https://github.com/PerfectThymeTech/allegro/blob/43e3bf9959c0c590df66b10953ddebdd41ed2365/specs/723-add-mcp-servers/spec.md) has the whole behavior. Three points there are my own reading, so please say if one is wrong:

- "Too many tools" means more than 128, the most that one agent can have today.
- The address of a saved server can't be changed. An editor adds the new one and removes the old one.
- The *Save* step says that the inputs, which can contain what a caller said, go to this server.

## Ready

## Q1: Tools without a mark

**Question:** May an editor allow a tool if the server doesn't say whether it only reads?

Why it matters: marks are optional, so some servers say nothing. A wrong guess could let an agent change data.

**Recommended:** Option A: the confirmation by the editor exists for this case, and a tool marked as changing stays closed. The console can't verify the confirmation.

| Option | Description |
| --- | --- |
| A | Yes. The list says that the server doesn't tell, and the editor confirms it. Such a tool can be tried only after the confirmation |
| B | No. Only tools that the server marks as only reading can be allowed or tried |
| Short | Another answer of up to five words |

Depends on: none. Covers: [FR-002, FR-007, FR-008](https://github.com/PerfectThymeTech/allegro/blob/43e3bf9959c0c590df66b10953ddebdd41ed2365/specs/723-add-mcp-servers/spec.md#functional-requirements).
Scope: Tools of public servers without a mark.
Known facts: A mark is only a claim of the server. Microsoft Learn marks all three tools as only reading.
Consequences: A makes more servers usable and relies on the editor; B is stricter and excludes servers without marks.

## Q2: The description that an agent reads

**Question:** Which description of a tool should an agent get?

Why it matters: an agent needs one to know when to use a tool, but the text comes from outside and can try to steer the agent.

**Recommended:** Option A: the editor sees the whole text before allowing it, and any later change stops the calls. It needs no extra field.

| Option | Description |
| --- | --- |
| A | The server's text, exactly as the editor allowed it, marked as text from outside |
| B | A text that the editor writes. The server's text never reaches an agent |
| C | The server's text as a suggestion that the editor can change before saving |
| Short | Another answer of up to five words |

Depends on: none. Covers: [FR-012, FR-014](https://github.com/PerfectThymeTech/allegro/blob/43e3bf9959c0c590df66b10953ddebdd41ed2365/specs/723-add-mcp-servers/spec.md#functional-requirements).
Scope: Descriptions of allowed tools.
Known facts: Today an agent gets only a generated name, no description. The text of Microsoft Learn contains sentences such as Always use this tool.
Consequences: A is the least work and keeps a small risk of steering; B is the safest and needs writing for each tool; C adds a field and a second text to compare.

## Q3: Size of a result

**Question:** How much of a result should an agent get before it is cut?

Why it matters: a longer result gives the agent more to read, which costs time and money in a call. A shorter one can miss the answer.

**Recommended:** Option A: about 4,000 tokens. The list of hits is cut at its end, so the first hits stay.

| Option | Description |
| --- | --- |
| A | 16,000 characters |
| B | 32,000 characters |
| C | 64,000 characters |
| Short | Another answer of up to five words |

Depends on: none. Covers: [FR-013](https://github.com/PerfectThymeTech/allegro/blob/43e3bf9959c0c590df66b10953ddebdd41ed2365/specs/723-add-mcp-servers/spec.md#functional-requirements).
Scope: Every result of a tool, in calls, text and Try it.
Known facts: Four searches on Microsoft Learn on 2 January returned 22,000 to 43,000 characters. Two whole pages had 51,000 and 244,000 characters.
Consequences: With A all four searches were longer and would be cut, with B two of four, with C none; whole pages are often cut with A and B.

## Q4: Turning the setting off

**Question:** If the setting is turned off later, should published tools from such servers stop too?

Why it matters: the issue only says that the button goes away. Agents may already use these tools then.

**Recommended:** Option A: one setting then stops everything that came in this way, for example if the changed security rule turns out to be a problem.

| Option | Description |
| --- | --- |
| A | Yes. Every call is refused, and the list says Off |
| B | No. Only adding and allowing stops, and published tools go on working |
| Short | Another answer of up to five words |

Depends on: none. Covers: [FR-011, FR-016](https://github.com/PerfectThymeTech/allegro/blob/43e3bf9959c0c590df66b10953ddebdd41ed2365/specs/723-add-mcp-servers/spec.md#functional-requirements).
Scope: Environments in which the setting was on before.
Known facts: A manager can still block a single tool or server. The setting changes with a deployment.
Consequences: A stops agents from using these tools at once; B keeps them working and needs a block for each one.

## Blocked

None.

## Settled

All by @marvinbuss in [this comment](https://github.com/PerfectThymeTech/allegro/pull/725#issuecomment-8302775520):

- Q1: A. A tool without a mark can be allowed and tried after the editor confirms that it only reads.
- Q2: A. The agent gets the server's text as the editor allowed it, marked as text from outside.
- Q3: A. 16,000 characters.
- Q4: A. Turning the setting off also refuses every call of published tools.

## Record of this list

<details>
<summary>For the agent that reads the answers</summary>

```json
{
 "presentation": {
  "gate": "clarify",
  "revision": "commit:43e3bf9959c0c590df66b10953ddebdd41ed2365",
  "presentation_id": "M723A",
  "ready_ids": [
   "Q1",
   "Q2",
   "Q3",
   "Q4"
  ],
  "prior_ids": []
 },
 "choices": [
  {
   "feature": "723-add-mcp-servers",
   "id": "Q1",
   "question": "May an editor allow a tool if the server doesn't say whether it only reads?",
   "decision": "whether unmarked tools can be allowed",
   "scope": "Tools of public servers without a mark",
   "premises": [
    "A mark is only a claim of the server",
    "Microsoft Learn marks all three tools as only reading"
   ],
   "consequences": "A makes more servers usable and relies on the editor; B is stricter and excludes servers without marks",
   "prerequisites": [],
   "options": {
    "A": "Yes. The list says that the server doesn't tell, and the editor confirms it. Such a tool can be tried only after the confirmation",
    "B": "No. Only tools that the server marks as only reading can be allowed or tried"
   },
   "recommendation": "A",
   "rationale": "the confirmation by the editor exists for this case, and a tool marked as changing stays closed. The console can't verify the confirmation.",
   "requirements": [
    "https://github.com/PerfectThymeTech/allegro/blob/43e3bf9959c0c590df66b10953ddebdd41ed2365/specs/723-add-mcp-servers/spec.md#functional-requirements"
   ],
   "findings": [],
   "evidence": [],
   "presented": {
    "gate": "clarify",
    "revision": "commit:43e3bf9959c0c590df66b10953ddebdd41ed2365",
    "presentation_id": "M723A",
    "status": "ready"
   }
  },
  {
   "feature": "723-add-mcp-servers",
   "id": "Q2",
   "question": "Which description of a tool should an agent get?",
   "decision": "source of the tool description for agents",
   "scope": "Descriptions of allowed tools",
   "premises": [
    "Today an agent gets only a generated name, no description",
    "The text of Microsoft Learn contains sentences such as Always use this tool"
   ],
   "consequences": "A is the least work and keeps a small risk of steering; B is the safest and needs writing for each tool; C adds a field and a second text to compare",
   "prerequisites": [],
   "options": {
    "A": "The server's text, exactly as the editor allowed it, marked as text from outside",
    "B": "A text that the editor writes. The server's text never reaches an agent",
    "C": "The server's text as a suggestion that the editor can change before saving"
   },
   "recommendation": "A",
   "rationale": "the editor sees the whole text before allowing it, and any later change stops the calls. It needs no extra field.",
   "requirements": [
    "https://github.com/PerfectThymeTech/allegro/blob/43e3bf9959c0c590df66b10953ddebdd41ed2365/specs/723-add-mcp-servers/spec.md#functional-requirements"
   ],
   "findings": [],
   "evidence": [],
   "presented": {
    "gate": "clarify",
    "revision": "commit:43e3bf9959c0c590df66b10953ddebdd41ed2365",
    "presentation_id": "M723A",
    "status": "ready"
   }
  },
  {
   "feature": "723-add-mcp-servers",
   "id": "Q3",
   "question": "How much of a result should an agent get before it is cut?",
   "decision": "maximum result size for agents",
   "scope": "Every result of a tool, in calls, text and Try it",
   "premises": [
    "Four searches on Microsoft Learn on 2 January returned 22,000 to 43,000 characters",
    "Two whole pages had 51,000 and 244,000 characters"
   ],
   "consequences": "With A all four searches were longer and would be cut, with B two of four, with C none; whole pages are often cut with A and B",
   "prerequisites": [],
   "options": {
    "A": "16,000 characters",
    "B": "32,000 characters",
    "C": "64,000 characters"
   },
   "recommendation": "A",
   "rationale": "about 4,000 tokens. The list of hits is cut at its end, so the first hits stay.",
   "requirements": [
    "https://github.com/PerfectThymeTech/allegro/blob/43e3bf9959c0c590df66b10953ddebdd41ed2365/specs/723-add-mcp-servers/spec.md#functional-requirements"
   ],
   "findings": [],
   "evidence": [],
   "presented": {
    "gate": "clarify",
    "revision": "commit:43e3bf9959c0c590df66b10953ddebdd41ed2365",
    "presentation_id": "M723A",
    "status": "ready"
   }
  },
  {
   "feature": "723-add-mcp-servers",
   "id": "Q4",
   "question": "If the setting is turned off later, should published tools from such servers stop too?",
   "decision": "effect of the setting on published tools",
   "scope": "Environments in which the setting was on before",
   "premises": [
    "A manager can still block a single tool or server",
    "The setting changes with a deployment"
   ],
   "consequences": "A stops agents from using these tools at once; B keeps them working and needs a block for each one",
   "prerequisites": [],
   "options": {
    "A": "Yes. Every call is refused, and the list says Off",
    "B": "No. Only adding and allowing stops, and published tools go on working"
   },
   "recommendation": "A",
   "rationale": "one setting then stops everything that came in this way, for example if the changed security rule turns out to be a problem.",
   "requirements": [
    "https://github.com/PerfectThymeTech/allegro/blob/43e3bf9959c0c590df66b10953ddebdd41ed2365/specs/723-add-mcp-servers/spec.md#functional-requirements"
   ],
   "findings": [],
   "evidence": [],
   "presented": {
    "gate": "clarify",
    "revision": "commit:43e3bf9959c0c590df66b10953ddebdd41ed2365",
    "presentation_id": "M723A",
    "status": "ready"
   }
  }
 ]
}
```

</details>
