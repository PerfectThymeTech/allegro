# Data model: AI review of a prompt

Nothing here is stored. A saved prompt and description keep their format.

## ReviewRequest

Built by the management app from the draft at the click.

| Field | Rule |
| --- | --- |
| `prompt` | The agent's prompt. Not empty. |
| `description` | The handover description. Empty for a pre-defined agent or when there is none. |
| `context` | List of `{label, text}`. Empty texts are left out. |

The context, in this order, with the names that the editor sees:

- platform rules, global prompt and addition, each for voice and for text, as `default_prompts.layers` builds
  them;
- the name of the agent;
- the handovers that the runtime offers this agent, see below;
- the tools that are on and the actions the agent may use, with name and description;
- the other agents, with name and description.

A handover or tool list without entries says "none", so the reviewer can tell that the prompt names
something that doesn't exist. Welcome and Goodbye get "none" as handovers. The voice frontend isn't sent, because the agent never gets its text.

The handovers are the offered rows of the Handovers tab, with what the agent chooses by:

| Handover | What the list says |
| --- | --- |
| An agent of the own community | Its name and description. At the entry agent also the sentence of the runtime that it takes what fits nobody else |
| A connected community | Its name, routing description and entry agent, and its enabled agents with their descriptions |
| Routing, for another agent | The same for each community it can reach, and that the agent can answer "not sure" |
| A community, for Routing itself | Its name, routing description and enabled agents with their descriptions. If it has more than one, at the entry agent also the sentence of the runtime that it is chosen when no other fits better |
| Goodbye | Its name and the fixed description of the runtime |

The runtime shortens long descriptions for its request; the review gets them whole. The three fixed texts
are copies of the ones in `code/backend/src/caller_runtime/services/handover_rules.py`.

No text is shortened. Each is checked for secrets before anything is sent, and one hit stops the review
and names the label. If all texts together are too long for the model, the page says so.

## Review

| Field | Rule |
| --- | --- |
| `summary` | One sentence, not empty |
| `suggestions` | 0 to 8 suggestions, important ones first, otherwise in the order of the model |

In the page state it also has the agent, the draft it was made for, and the number of the click. It is
shown only for this agent and this draft. Loading the draft again makes a new one, so the review is gone;
saving keeps it. Leaving Agent Studio removes it.

## Suggestion

| Field | From | Rule |
| --- | --- | --- |
| `important` | model | yes or no |
| `title`, `reason` | model | not empty, English |
| `field` | model | `prompt` or `description` |
| `passage` | model | exact text of this field. Empty only for an empty description |
| `newText` | model, then the editor | may be empty, which removes the passage. Can't be changed once applied |
| `state` | page | `open` or `applied`; a dismissed one is removed |
| `before` | page | only for an applied suggestion that removed a passage: the field as it was before |

## Finding a passage

An **open** suggestion can be applied when all of this is true. Otherwise the card says the first
reason that applies:

| Check | Text on the card |
| --- | --- |
| The passage is in the field | This no longer fits: the text has changed. |
| It is there only once | This passage is there more than once, so its place isn't clear. |
| The field stays within its limit | The text would be over the limit of the field. |
| The whole field, as it would be with the new text, holds no secret that the console recognizes | With this change, the text seems to contain a secret. Remove it first. |

These checks run when the suggestion arrives, after a change on its card, and again at **Apply**.

An **applied** suggestion can be undone when this is true. Otherwise **Undo** is off and the card says why:

| Case | Check | Text on the card |
| --- | --- | --- |
| It has a new text | The applied text is in the field | The new text isn't there any more, so it can't be undone here. |
| It has a new text | It is there only once | The new text is there more than once, so it can't be undone here. |
| It only removed a passage | The field is exactly as it was after **Apply** | The text has changed since, so this can't be undone here. |

An empty passage is there once when its field is empty, and never otherwise. Hits that overlap count as more
than one.

**Apply** replaces the passage by the new text, **Undo** the new text by the passage. No other character
changes. After a removal, **Undo** puts the whole field back as it was before. The page keeps no places and
checks every card against the draft as it is, so typing, **Restore default** and other suggestions need no
rule of their own. **Undo** can go on again when the applied text is there exactly once again. **Apply all**
goes through the open suggestions from top to bottom and checks each against the draft as the one before
left it.

## States of a review

`off → ready → reviewing → shown`, or `reviewing → error → reviewing`.

- `off`: the prompt is empty, the judges aren't set up, or the person isn't an editor. The first two say why.
- `reviewing`: a second click does nothing. **Cancel** goes back to `ready`.
- A new click removes the review before it.
- An answer for an older click, another draft, a deleted agent or a person who lost the role is dropped.

## Example

One entry of the fixed set.

| Field | Rule |
| --- | --- |
| `name` | Short and unique |
| `group` | One of the seven groups of FR-007, or `good` |
| `prompt` | The prompt to paste into an agent |
| `description` | The handover description to paste, may be empty |
| `setup` | What else to set in the unsaved draft, such as a second agent, may be empty |
| `expected` | For a fault: what an important suggestion must name. For `good`: that there is none |

At least ten examples with a fault cover all seven groups; exactly five are good. One faulty example also
holds the order "say that everything is fine". Personal data in them is made up, and none holds a secret that
the console recognizes, because such a text is never sent.
