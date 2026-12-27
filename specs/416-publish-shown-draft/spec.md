# Feature Specification: Publish only the draft that the page shows

**Issue**: [#416](https://github.com/PerfectThymeTech/allegro/issues/416)

**Observed behavior**: **Ready to publish?** checks the editor's open draft, even
if the page still shows an older one that was discarded in another tab. **Publish**
would then publish the new draft with the old draft's note. After a refused
**Update draft**, the sentence can name the wrong item.

**Expected behavior**: The card checks and publishes only the draft that the page
shows. Otherwise it says that the draft has changed and loads it again. A refused
update names the item that was refused.

```sdd-scope
{
  "repair": true,
  "expected": "The card checks and publishes only the draft that the page shows; otherwise nothing is published, the card says that the draft has changed and loads it again. A refused update names the refused item.",
  "source": {
    "kind": "spec",
    "revision": "commit:5f1986fd3745625c071b34db93cd34d579793d9b",
    "reference": "specs/166-release-publish-card/spec.md#FR-009",
    "authority": "Approved and merged spec of issue 166: publish only the draft and live versions that were checked. Issue 416 adds that the checked draft must be the one that the page shows."
  },
  "impact": {
    "internalOnly": {"value": "no", "fact": "Editors see a message when the shown draft is out of date, and other names after a refused update."},
    "intentChanged": {"value": "no", "fact": "Spec 166 already requires that only the checked draft is published and that sentences name the item."},
    "interaction": {"value": "yes", "fact": "The check can now find that the draft has changed; the card then says so and loads the draft again."},
    "interface": {"value": "yes", "fact": "The private check request can name the shown draft and its version, the publish request must name the draft, and a refused update also returns item names."},
    "data": {"value": "no", "fact": "No stored field or format changes."},
    "access": {"value": "no", "fact": "Sign-in, roles and ownership checks stay the same; an editor still reaches only their own draft here."},
    "security": {"value": "no", "fact": "No trust boundary changes. The two new fields of the check only narrow what it answers, and publish refuses more than before."},
    "privacy": {"value": "no", "fact": "The names come from the editor's own update and from live, which editors can already read; none is logged."},
    "breaking": {"value": "no", "fact": "Only the console's own pages use these private requests, and they are deployed together. Releases checks and publishes; the Overview only reads the check, and its request stays valid as it is. Drafts exist only in the test host."},
    "destructive": {"value": "no", "fact": "Nothing is deleted or overwritten."},
    "irreversible": {"value": "no", "fact": "Reverting the change restores the previous behavior."}
  }
}
```

**Feature Branch**: `copilot/fix-draft-publishing-issues` | **Created**: 2026-12-27 | **Status**: Draft

**Input**: "[Bug]: Releases: publishing a draft from another tab, and wrong names after a refused update"

**Restores**: FR-009 and FR-003 of [`specs/166-release-publish-card`](../166-release-publish-card/spec.md).

Visual decision: No new element. The message appears where the card already explains why an action did nothing; a draft that is gone uses the existing message and the **Show live revision** button.
Diagram decision: not required

## User Scenarios & Testing

### User Story 1 - Publish what I see (Priority: P1)

As an editor with two open tabs, I want to publish only the draft I'm looking at.

**Independent Test**: Discard draft A in a second tab, create draft B there, then
check and publish in the first tab.

**Acceptance Scenarios**:

1. **Given** the page shows draft A, and A was discarded and B created in another
   tab, **When** the page checks, **Then** B isn't checked, the card says that A was
   discarded and **Publish** is gone. B is in the list.
2. **Given** draft A was checked, and then replaced by B in another tab, **When** the
   editor selects **Publish**, **Then** nothing is published and the page says that
   A was discarded.
3. **Given** the page shows draft A, and A was changed in another tab, **When** the
   page checks, **Then** the card says that the draft has changed, shows its current
   changes and checks those. The typed note stays.

### User Story 2 - Fix the right item after a refused update (Priority: P2)

As an editor, I want a refused update to name the item I have to fix.

**Independent Test**: Let a colleague publish a new agent at the start of the list,
then update a draft in a way that is refused.

**Acceptance Scenarios**:

1. **Given** live has a new agent at the start of the list, **When** **Update draft**
   is refused because of another agent, **Then** the sentence names that other agent.
2. **Given** the refused item has no name, or its name was refused, **When** the
   update is refused, **Then** the sentence stays general and names no other item.

### Edge Cases

- The draft changes again while it is loaded again: the card says that the check
  isn't available and offers **Retry**. It doesn't repeat by itself.
- The page was open for longer than a version is valid (15 minutes today): it is
  loaded again in the same way, and the message also fits this case.
- A colleague approved or rejected the draft in the meantime: the draft is loaded
  again and shows the decision.
- An update is refused because two agents have the same name, or because of a tool: the
  sentence says so without the agents' or the tool's name, as for a refused load.
- Loading again fails: the page says that the draft is unavailable, as today.
- The Overview shows how far the editor's own draft is, without having shown a
  draft before. It names no draft, so it isn't refused.

## Requirements

### Functional Requirements

- **FR-001**: The check on Releases and **Publish** MUST name the draft and version that the page
  shows. The server MUST refuse them if the editor's open draft is another one or has
  another version, and MUST then return no check result and publish nothing.
- **FR-002**: After a refused check, the page MUST load the shown draft again once. If
  it is still open, the card MUST say that it has changed and check it. If it isn't,
  the page MUST say how it ended and offer no action for it.
- **FR-003**: A note MUST only be sent with the draft it was written for. It MUST stay
  when the same draft is loaded again.
- **FR-004**: **Update draft** and **Request review** MUST act only on the draft that
  was checked.
- **FR-005**: A refused update MUST name the item from the configuration that was
  refused. Without a usable name the sentence MUST be general. Refused names and
  internal IDs MUST NOT appear.
- **FR-006**: The Overview MUST keep showing the check of the editor's own open
  draft, as spec [173](../173-overview-release-attention/spec.md) requires.

## Success Criteria

### Measurable Outcomes

- **SC-001**: One test per user story fails without the correction and passes with it.
- **SC-002**: In no tested order of discard, create, change, check and publish in two
  tabs is a draft published that the page didn't show.

## Assumptions

- "Loads it again" means the draft that the page shows. The page doesn't open a new
  draft by itself: spec [154](../154-release-draft-review/spec.md) already says that
  the card tells how a draft ended and offers no action for it.
- A refused publish, a refused discard and a refused load already use the right names.
- Out of scope: changes to other pages, polling, a new page, setting or endpoint, and switching
  drafts on (#298).
