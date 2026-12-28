# Feature Specification: Editor pages ask before a change made a moment ago is lost

**Issue**: [#385](https://github.com/PerfectThymeTech/allegro/issues/385)

**Observed behavior**: Someone types or pastes text in an editor page and
reloads it, closes it or leaves it at once. The page doesn't ask, and the text
is lost, because the page learns about a change only from the server's answer.

**Expected behavior**: The page asks before it discards a change, however short
ago the change was made.

```sdd-scope
{
  "repair": true,
  "expected": "An editor page that asks before discarding unsaved changes also asks when the server has not yet answered the latest change.",
  "source": {
    "kind": "spec",
    "revision": "54f3a8d761340fa50842519456c2dcfa94a44901",
    "reference": "specs/131-judges-library-editor/spec.md#FR-011",
    "authority": "Approved and merged spec of issue 131: mark unsaved changes and ask before anything discards them. FR-014 of specs 140 and 002 asks for the same on the callers page and the configuration editor."
  },
  "impact": {
    "internalOnly": {"value": "yes", "fact": "Only when the browser knows about an unsaved change differs; the existing question is reused."},
    "intentChanged": {"value": "no", "fact": "Specs 131, 140 and 002 already require the question before a change is discarded."},
    "interaction": {"value": "no", "fact": "No question, text, control or look is added; the existing question stops being skipped."},
    "interface": {"value": "no", "fact": "No API, server event or contract changes."},
    "data": {"value": "no", "fact": "Nothing is stored; the browser only compares what a field shows with what the server sent."},
    "access": {"value": "no", "fact": "Sign-in, roles and permissions are untouched."},
    "security": {"value": "no", "fact": "No trust boundary, input or validation changes."},
    "privacy": {"value": "no", "fact": "Typed text is not newly kept, sent or logged."},
    "breaking": {"value": "no", "fact": "Editing, saving and leaving without a change behave as before."},
    "destructive": {"value": "no", "fact": "Nothing is deleted; the repair prevents a loss."},
    "irreversible": {"value": "no", "fact": "Reverting the change restores the previous behavior."}
  }
}
```

**Feature Branch**: `copilot/fix-losing-unsaved-changes`

**Created**: 2026-12-28

**Status**: Draft

**Input**: "[Bug]: Leaving an editor page right after a change can lose it without a question"

**Restores**: FR-011 of [`specs/131-judges-library-editor`](../131-judges-library-editor/spec.md),
FR-014 of [`specs/140-simulated-callers-page`](../140-simulated-callers-page/spec.md)
and FR-014 of [`specs/002-multimodal-agent-management`](../002-multimodal-agent-management/spec.md).

## What was observed

Each page was opened in a real browser while the server's answers were held
back. A text was typed, and the page was left at once.

| Page | Reload | Link to another console page |
| --- | --- | --- |
| Judges | not asked, text lost | not asked, text lost |
| Simulated callers | not asked, text lost | not tried; same question as Judges |
| Agent Studio | not asked, text lost | not asked, **text still there** on return |
| Today's configuration page | not asked, text lost | not asked, **text still there** on return |

Studio's **Test agent** link loads the console anew, like a reload: not asked,
and the text is lost.

## Clarifications

### Session 2026-12-28

Decided by Copilot under the [standing instruction](https://github.com/PerfectThymeTech/allegro/issues/176#issuecomment-8077649685), in [this comment](https://github.com/PerfectThymeTech/allegro/pull/477#issuecomment-8143265202). They aren't personal decisions of the maintainer.

- Q: Should the repair cover every typed field that these pages already protect, and not only the shared text control named in the issue? → A: Yes, all typed fields that count as unsaved changes today on Judges, Simulated callers, Agent Studio and today's configuration page. They share one mark in the browser (Q1, FR-005)
- Q: Should Agent Studio and today's configuration page keep opening other console pages without a question, because the text is still there on return? → A: Yes. Only links that load the console anew ask, with the browser's own question (Q2, FR-002)
- Q: Should the Datasets page stay as it is? → A: Yes (Q3, FR-005)
- Given with the answers, not asked: a page that needs more than the shared mark is left out and named in the pull request. In a trial all four pages worked with the mark alone, so none is left out (FR-005)
- Q: Does a change that the server refused, but that the field still shows, count as unsaved? → A: Yes, because leaving would lose it (agent decision Q4) (FR-003)

## User Scenarios & Testing

### User Story 1 - Leave right after typing (Priority: P1)

As an editor, when I leave a page right after I typed something, I want to be
asked first, so that I don't lose the text by accident.

**Independent Test**: Hold back the server's answer, type, and try to leave.

**Acceptance Scenarios**:

1. **Given** an editor page without changes, **When** the user types into a
   field and reloads or closes the page before the server has answered,
   **Then** the browser asks, and the text is still there if the user stays.
2. **Given** the same on Judges or Simulated callers, **When** the user follows
   a link to another console page, **Then** the page asks its existing question.
3. **Given** the same in Agent Studio or on today's configuration page, **When**
   the user follows such a link, **Then** nobody is asked, and the text is still
   there on return. A link that loads the console anew, such as **Test agent**,
   makes the browser ask.
4. **Given** a change the user has undone, or no change at all, **When** the
   server has answered and the user leaves, **Then** nobody is asked.

### Edge Cases

- The connection is lost after typing: the page keeps asking, because the change
  isn't saved.
- The user reloads, is asked and stays: the text is still there, and the next
  change is sent as usual.
- The text is typed back to the server's value: the page doesn't ask, unless
  something else is unsaved.
- The server refuses a change and the field still shows it: the page keeps
  asking until the field shows the server's value again.
- The field disappears, for example because another item is opened: it no longer
  causes a question.
- A field that isn't part of the page's unsaved changes today, such as the name
  in the **New judge** dialog, doesn't start to cause a question.

## Requirements

### Functional Requirements

- **FR-001**: From the first key or paste until the server has answered, an
  editor page MUST treat the change as unsaved whenever it decides whether to
  ask before leaving. This includes the time before the change is sent.
- **FR-002**: This MUST apply to closing and reloading the page and to following
  a link, wherever the page asks today once the server knows about the change.
  Agent Studio and today's configuration page MUST NOT ask on a link that keeps
  the text.
- **FR-003**: A change on its way MUST stop counting when the server has taken
  it over, when the field shows the server's value again and when the field
  disappears. A change that the server refused and the field still shows keeps
  counting. After the answer, only the server's own knowledge of unsaved
  changes counts. A lost connection MUST NOT end it.
- **FR-004**: The questions, their texts and the look of the pages MUST stay as
  they are.
- **FR-005**: This MUST cover every typed field that counts as an unsaved change
  today on Judges, Simulated callers, Agent Studio and today's configuration
  page. Other fields and pages, Datasets included, MUST NOT start to ask.

## Success Criteria

- **SC-001**: With the server's answer held back, leaving after typing asks every
  time, on one page of today's console and one of Console v2.
- **SC-002**: After the server's answer, reloading without a change doesn't ask on
  the same two pages.

## Assumptions

- "Field" means a field for text or numbers that the browser updates before the
  server answers. Switches and choices are outside the issue.
- Forms that are sent as a whole, such as adding an agent, aren't protected
  today and stay so.
- One browser test covers the repair, with one page of today's console and one
  of Console v2 as its rows. It is ordered by events, not by pauses.

**Visual decision**: nothing visible changes; the browser's and the pages'
existing questions are reused.

Diagram decision: not required
