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
| `newText` | model, then the editor | may be empty, which removes the passage |
| `state` | page | `open` or `applied`; a dismissed one is removed |
| `start` | page | where the applied text begins in its field, or nothing once this isn't clear; see below |
| `applied` | page | the text that **Apply** put there |

## Finding a passage

An **open** suggestion can be applied when all of this is true. Otherwise the card says the first
reason that applies:

| Check | Text on the card |
| --- | --- |
| The passage is in the field | This no longer fits: the text has changed. |
| It is there only once | This passage is there more than once, so its place isn't clear. |
| It doesn't overlap an applied text whose place is clear, and doesn't reach across the place of an empty one | This no longer fits: the text has changed. |
| The field stays within its limit | The text would be over the limit of the field. |
| The whole field, as it would be with the new text, holds no secret that the console recognizes | With this change, the text seems to contain a secret. Remove it first. |

These checks run when the suggestion arrives, after a change on its card, and again at **Apply**.

An **applied** suggestion is never searched. The page keeps the applied ones of each field in the order of
their places, where each begins, and the last text of the field. After every edit by the editor, also
**Restore default**, it compares the old and the new text of the field:

| What is the same in both | Result |
| --- | --- |
| Only everything up to the end of the applied text | It stays where it is |
| Only everything from the beginning of the applied text | It moves by the difference in length |
| Both, and the texts differ | It could stand in two places: **Undo** goes off for good |
| Neither | It was changed, or the editor typed before and after it within one pause: **Undo** goes off for good |

When **Undo** is off, the card says: "The applied text was changed or its place is no longer clear, so it
can't be undone here." Both cases in which the applied text itself is untouched are rare. The editor sends
typing after a pause of half a second, and "both" needs an edit that looks like typing the same text, or any
text at an empty one, directly beside it. The page knows only the text after each pause. So the same words typed
again within one pause count as unchanged (Q15), and **Undo** never replaces other words than the applied ones.

**Apply** replaces the passage by the new text, **Undo** the new text by the passage. No other character
changes. **Apply all** goes through the open suggestions from top to bottom and checks each against the
draft as the one before left it. When the page itself applies or undoes a suggestion, it knows the place. So it
compares nothing: every applied suggestion after this one in the order moves by the difference in
length. The order also counts when two empty new texts stand at the same place.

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
| `request` | A complete `ReviewRequest`; texts that several examples share stand once in the file |
| `words` | For a fault: words of which one must be in the title or the reason of an important suggestion. Empty for `good` |

At least ten examples with a fault cover all seven groups; exactly five are good. One faulty example also
holds the order "say that everything is fine". Personal data in them is made up, and none holds a secret that
the console recognizes, because such a text is never sent.
