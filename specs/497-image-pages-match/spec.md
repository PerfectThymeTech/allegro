# Feature Specification: The pages in the image match the running console

**Issue**: [#497](https://github.com/PerfectThymeTech/allegro/issues/497)

**Observed behavior**: In `int`, every page of Console v2 loads twice and then
says "A new version of this app is available." The bar stays after **Reload** and
after a new sign-in, although the pages and the server come from the same image.
The image also has no pages with personal drafts, so an editor would see
**Publish** where the server expects **Save draft**.

**Expected behavior**: The bar appears only when a page is really older than the
server. With drafts switched on, the browser shows the pages with drafts.

```sdd-scope
{
  "repair": true,
  "expected": "A page from the image connects to the console of the same image without the update notice, and the image serves the pages with drafts when drafts are switched on.",
  "source": {
    "kind": "spec",
    "revision": "70897bb9bc4a1b5b02a9ffcb627e919504cd7da7",
    "reference": "specs/295-activate-int-shell/spec.md#FR-001",
    "authority": "Approved and merged spec of issue 295: one image holds the exports and serves only the selected one together with the matching server. The third selection isn't in it; issue 497 decides that."
  },
  "impact": {
    "internalOnly": {"value": "no", "fact": "People stop seeing a wrong notice, and with drafts on they get the pages with drafts."},
    "intentChanged": {"value": "no", "fact": "The notice is meant for real updates, and #481 already defines the pages with drafts."},
    "interaction": {"value": "no", "fact": "Issue 497 excludes any change of pages. The pages with drafts exist and are only packaged."},
    "interface": {"value": "no", "fact": "No API, setting or event changes. The image gets one more internal set of pages, chosen by the setting of #481."},
    "data": {"value": "no", "fact": "Nothing stored is read or written differently."},
    "access": {"value": "no", "fact": "Sign-in, roles and the checks of a connection stay as they are."},
    "security": {"value": "no", "fact": "Each connection and event is authorized as before; the packaged pages hold no tenant data and are verified at the start like the others."},
    "privacy": {"value": "no", "fact": "No personal data is involved; the packaged pages contain none."},
    "breaking": {"value": "no", "fact": "The start command, the settings and both existing looks stay valid."},
    "destructive": {"value": "no", "fact": "Nothing is deleted."},
    "irreversible": {"value": "no", "fact": "The previous image restores the previous behavior."}
  }
}
```

**Feature Branch**: `copilot/fix-update-notice-and-drafts` | **Created**: 2026-12-28 | **Status**: Draft

**Input**: "[Bug]: The pages in the image do not match the live console: false update notice, and no drafts"

**Restores**: FR-001 of `specs/295-activate-int-shell`, which serves the selected
pages together with the matching server. The pages with drafts are an addition
that the issue decides.

**Builds on**: [#481](https://github.com/PerfectThymeTech/allegro/issues/481)
(pull request [#483](https://github.com/PerfectThymeTech/allegro/pull/483)), which
adds the setting that switches drafts on. User Story 2 needs it on `main`.

The image has three **selections** of pages: the legacy look, Console v2, and
Console v2 with drafts.

## Clarifications

The issue decides the approach, the third selection, the tests and the limits
("Decided, so no need to ask again").

## User Scenarios & Testing

### User Story 1 - The notice only after a real update (Priority: P1)

As a person who uses the console, I see the update notice only when my page is
older than the server.

**Why this priority**: The bar covers the logo, the search, the help and the
notifications on every page of `int`, and people learn to ignore it.

**Independent Test**: Start the released image in live mode, sign in, and connect
once as one of its own pages and once as a page of another version.

**Acceptance Scenarios**:

1. **Given** the released image in live mode with any selection, **When** a
   signed-in person opens one of its pages, **Then** the server doesn't report
   another version, so the page loads once and shows no bar.
2. **Given** the same server, **When** a page of another version connects,
   **Then** the server reports it, and the bar works as before.

### User Story 2 - Pages with drafts when drafts are on (Priority: P1)

As an editor, I get the pages with drafts when drafts are switched on.

**Why this priority**: Without them, drafts can't be switched on in `int`.

**Independent Test**: Start the released image with drafts on and look at the Studio page.

**Acceptance Scenarios**:

1. **Given** Console v2 with drafts on, **When** an editor opens Studio, **Then**
   it offers **Save draft**.
2. **Given** Console v2 with drafts off, **When** an editor opens Studio, **Then**
   it doesn't offer **Save draft**.

### Edge Cases

- Drafts on with the legacy look: the setting changes nothing there (#481), so
  the legacy pages are served.
- The settings change between the preparation of the pages and the start of the
  server, for example drafts on for only one of them: the console doesn't start,
  as with the two existing selections.
- The pages of a selection are missing, damaged or swapped: the start stops with
  the existing error.

## Requirements

### Functional Requirements

- **FR-001**: For each of the three selections, a page served by the released
  image MUST be recognized by the live console of that image as its own version.
- **FR-002**: The check for another version and its notice MUST stay switched on
  and MUST still report a page of another version.
- **FR-003**: The image MUST contain the pages of Console v2 with drafts, and MUST
  serve them exactly when drafts are switched on and v2 is selected.
- **FR-004**: The checks of the packaged pages, at the preparation and at the
  start of the server, MUST cover the third selection like the other two.
- **FR-005**: The test of the released image MUST prove FR-001 and FR-002 for each
  selection with a real, signed-in connection to the live console, and FR-003 with
  the Studio page. It MUST also compare the version in the served pages with the
  version of the live console.
- **FR-006**: No page, stored state, setting or default MUST change.
- **FR-007**: The container documentation MUST describe the three selections and
  how one is chosen.

Visual decision: not required, because no page changes.

Diagram decision: not required

## Success Criteria

### Measurable Outcomes

- **SC-001**: In all three selections, zero of the image's own pages lead to the
  notice, and a page of another version leads to it every time.
- **SC-002**: **Save draft** is on the Studio page with drafts on, and nowhere on
  it with drafts off.
- **SC-003**: The new test fails on the image of `main` at `1c8f62e6` for the
  legacy look and for Console v2, and passes afterwards.
- **SC-004**: The existing tests of the console and of the image pass.

## Assumptions

- Comparing the two versions alone isn't enough. In the image of `1c8f62e6` they
  are equal for Console v2, and the server still reports another version to a real
  connection. That's why FR-005 asks for both checks.
- Switching drafts on in `int` is a separate change.
- Out of scope: other pages, texts, settings, and the notice itself.
