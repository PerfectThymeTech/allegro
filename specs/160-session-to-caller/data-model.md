# Data model: Simulated caller from a test session

Nothing here is stored. A saved caller has the existing format of
[#140](../140-simulated-callers-page/spec.md).

## Conversation

Sent by the page with the click, read by the server, never kept.

- The greeting first, then for each caller turn the caller's words and the answers, as **Judge this
  turn** sends them. Empty texts are left out.
- The server cuts it to the last 50 caller turns. It needs at least one caller turn with an answer.
- The page holds at most 256 KiB of conversation text, so an event stays below the 1 MB that Reflex
  accepts.

## WrittenCaller

| Field | From | Rule |
| --- | --- | --- |
| `name`, `summary`, `instructions` | model | limits of `Caller` |
| `persona` | model | the four texts of `Persona`; a suggestion of the form when one fits |
| `limits` | model | `minutes` 1 to 10, `turns` 1 to 50 |
| `successCriteria` | model | limits of `Caller`; what the person wanted to achieve |
| `channel` | server | `voice` for a voice session, otherwise `text` |
| `judges` | server | those that can block a release and fit the channel, as for every new caller |

It is checked with `Caller` before the form opens. Only an empty list of judges is tolerated there:
everything else is still checked, and the form asks for a judge on **Save**, which checks everything.

## Way to the form

In the page state of the callers page on the server: the content and the key of the person who made
it. They have a place of their own, because the page forgets another person's text only when its form
has unsaved changes.

The open form works as for a typed new caller: `draft` is the written content, and `saved` is the
empty new caller with the same judges. So it counts as unsaved, and choosing a judge, **Discard
changes** and **Save** need no special case.

| Event | What happens |
| --- | --- |
| The form for a new caller opens for this editor | The form takes the content; the state forgets it |
| The page has unsaved changes, also of a new caller with the same address | The waiting content triggers the usual question; **Discard changes** opens the form, **Keep editing** removes the content |
| Another person, or no editor role any more | The content is removed |
| The callers can't be read | The content waits for **Try again** on that page |
| Leaving or discarding the form | The text is gone |
| Reload | The text is gone, and an empty new caller is open |
| Short connection loss | The form and its changes stay |
| **Save** | The caller is stored as version 1, and the notice disappears |

Reflex runs the same load event after a reload and after a connection loss. The filled form therefore
remembers the page load that opened it (`performance.timeOrigin` of the browser, as text). After each
load event the page reports its own; a different one empties the form. Typed callers keep today's
behavior.

## Request in Test Lab

`off → ready → writing → form opens`, or `writing → error → writing` with **Try again**. The page
numbers its clicks and sends the number with the conversation.

- `off`: no caller turn with an answer.
- `writing`: a second click does nothing.
- `form opens`: the server keeps the ready caller with the number of its click. The page confirms it
  only while that click still waits; then the server hands the caller over and opens the form.
- `error` comes from the server, or from the page's own clock 30 seconds after the click.
- A new click, a new session, and entering or leaving Test Lab end `writing` and `error` and remove a
  caller that wasn't confirmed; an answer that still arrives is dropped.
