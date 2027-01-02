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
- the handovers that callers really get, with name and reason;
- the tools that are on and the actions the agent may use, with name and description;
- the other agents, with name and the first 300 characters of their description.

A handover or tool list without entries says "none", so the reviewer can tell that the prompt names
something that doesn't exist. The voice frontend isn't sent, because the agent never gets its text.

Each text is checked for secrets **before** it is shortened or sent. One hit stops the review and
names the label.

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
| `before`, `after` | page | up to 30 characters around an applied text, see below |

## Finding a passage

An **open** suggestion can be applied when all of this is true. Otherwise the card says the first
reason that applies:

| Check | Text on the card |
| --- | --- |
| The passage is in the field | This no longer fits: the text has changed. |
| It is there only once | This passage is there more than once, so its place isn't clear. |
| It isn't part of an applied text | This no longer fits: the text has changed. |
| The field stays within its limit | The text would be over the limit of the field. |
| The new text holds no secret that the console recognizes | The new text seems to contain a secret. Remove it first. |

An **applied** suggestion offers **Undo** while its new text is found exactly once. If the new text is
empty or stands more than once when it is applied, the search includes `before` and `after`. If it isn't found any
more, **Undo** is off: "The applied text was changed, so it can't be undone here."

**Apply** replaces the passage by the new text, **Undo** the new text by the passage. No other character
changes. **Apply all** goes through the open suggestions from top to bottom and checks each against the
draft as the one before left it.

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
| `words` | For a fault: words of which one must be in the title, reason or passage of an important suggestion. Empty for `good` |

At least ten examples with a fault cover all seven groups; exactly five are good. One faulty example also
holds the order "say that everything is fine". Personal data in them is made up.
