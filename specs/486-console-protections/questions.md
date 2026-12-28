---
feature: 486-console-protections
gate: clarify
round: 1
status: open
presentation_id: P486-1
---

# Open questions: clarify round 1

The agent paused because this decision needs a human. Answer it from any
device (GitHub web, GitHub Mobile, VS Code, Copilot CLI, or the Copilot app):

- **On the pull request**, add one comment that starts with `@copilot`, for
  example: `@copilot P486-1 Q1: A`.
- **In a live agent session**, answer in chat when the agent asks.

`Q1: yes` accepts the recommendation. A short answer has at most five words.

## Ready

## Q1: Image inside a link

**Question:** When an image in a reply is itself inside a link, which address does the link open? (FR-005)

Why it matters: Such an image has two addresses, its own and that of the link around it, and the issue doesn't say which one the person gets.

**Recommended:** Option A: this is where the link leads today, and its text never names a different address from the one that opens.

| Option | Description |
| --- | --- |
| A | The address of the link around the image. The text is the image's description, or that same address if there is none (today such a link has no text). |
| B | The image's address. The address of the link around it is dropped. |
| C | Both, as two links next to each other. |
| Short | Provide a different short answer (at most 5 words) |

Depends on: none. Covers: [FR-005](spec.md#functional-requirements).
Scope, premises and consequences: images inside a link in a reply, in both
consoles. In every option the browser loads nothing until a link is opened.
A plain image isn't affected: it links to its own address (FR-003).

## Blocked

None.

## Settled

None.

## Record

Decision `image-inside-link-target`, no prerequisites, no earlier evidence.

```json
{"presentation": {"gate": "clarify", "revision": "commit:aa4aff1c443d054b98f7bc9c07d5efb2d5d0c062", "presentation_id": "P486-1", "ready_ids": ["Q1"], "prior_ids": []}}
```
