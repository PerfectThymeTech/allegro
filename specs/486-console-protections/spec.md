# Feature Specification: Protect the console from framing, loaded images and browser text in logs

**Issue**: [#486](https://github.com/PerfectThymeTech/allegro/issues/486), part of [#176](https://github.com/PerfectThymeTech/allegro/issues/176)

**Observed behavior**: Another page can show the console in a frame. An image in
an agent's reply is loaded as soon as the reply appears. An error reported by the
browser is written to the log with its full text, line breaks included.

**Expected behavior**: The console can't be framed, an image in a reply is a link
that loads nothing until a person opens it, and a reported browser error leaves
one fixed log event without any text from the browser.

```sdd-scope
{
  "repair": false,
  "expected": "The console can't be framed, images in replies are links that load nothing by themselves, and a reported browser error leaves one fixed log event.",
  "source": null,
  "impact": {
    "internalOnly": {"value": "no", "fact": "People see a link instead of an image in replies, and browsers refuse to frame the console."},
    "intentChanged": {"value": "yes", "fact": "FR-011 of specs/006-modality-aware-agents allows https images in replies; issue 486 replaces that sentence for the console."},
    "interaction": {"value": "yes", "fact": "An image in a reply becomes a link that a person opens. Nothing else on the pages changes."},
    "interface": {"value": "no", "fact": "Responses get protective headers; no API path, field, status or event contract changes."},
    "data": {"value": "no", "fact": "No stored field or format changes. Stored replies keep their text."},
    "access": {"value": "no", "fact": "Sign-in, roles and sessions are out of scope and stay as they are."},
    "security": {"value": "yes", "fact": "Framing is refused, content of a reply no longer triggers requests, and browser text can't forge log lines."},
    "privacy": {"value": "yes", "fact": "Less data leaves: no image host learns that a reply was read, and no browser text reaches the logs."},
    "breaking": {"value": "no", "fact": "Nothing in the repository or its documentation frames the console."},
    "destructive": {"value": "no", "fact": "Nothing is deleted or overwritten."},
    "irreversible": {"value": "no", "fact": "Reverting the change restores the previous behavior."}
  }
}
```

**Feature Branch**: `copilot/feature-three-small-protections` | **Created**: 2026-12-28 | **Status**: Draft

**Input**: "[Feature]: Console · Three small protections before more people use it"

**Replaces**: for the console only, the sentence of FR-011 in
[`specs/006-modality-aware-agents`](../006-modality-aware-agents/spec.md) that
allows https images. The rest of FR-011 stays valid.

"Both consoles" means the current console and Console v2. "Reply" means the text
of an agent that either console shows, live or in an earlier test.

Acceptance scenarios: framing refused on every kind of response; image in a reply shown as a link in both consoles; browser error with line breaks logged as one fixed event.

## Clarifications

### Session 2026-12-28

- Q: When an image in a reply is itself inside a link, which address does the
  link open? (Q1, FR-005) → A: The address of the link around the image. The text
  is the image's description, or that same address if there is none.
  ([answer](https://github.com/PerfectThymeTech/allegro/pull/487#issuecomment-8146608637),
  decided by Copilot under the
  [standing instruction](https://github.com/PerfectThymeTech/allegro/issues/176#issuecomment-8077649685),
  not a personal decision of the maintainer)

## User Scenarios & Testing

### User Story 1 - The console only at its own address (Priority: P1)

As an editor, I use the console only at its own address and never inside another page.

**Why this priority**: A page around the console could trick an editor into clicks they don't intend.

**Independent Test**: Request each kind of response and check what it says about framing.

**Acceptance Scenarios**:

1. **Given** a page, an API answer, a static file, an error and a redirect of the
   management app, **When** a browser receives it, **Then** it forbids every other
   page to show it in a frame.
2. **Given** a response that already has a content security policy, **When** it is
   sent, **Then** its rules are kept and the rule against framing is added.

### User Story 2 - I decide what my browser opens (Priority: P1)

As a person who tests an agent, I decide myself whether my browser opens an
address from a reply.

**Why this priority**: Loading an image tells its host who reads the reply and when.

**Independent Test**: Show a reply with an image in both consoles and record the browser's requests.

**Acceptance Scenarios**:

1. **Given** a reply with an image that has a description, **When** either console
   shows it, **Then** there is a link with the description, and the browser
   requests nothing from the image's address.
2. **Given** an image without a description, **When** it is shown, **Then** the
   link's text is the image's address.
3. **Given** such a link, **When** the person opens it, **Then** it behaves like
   every other link in a reply.
4. **Given** an image inside a link, **When** it is shown, **Then** there is one
   link to the address of the link around it, with the image's description or, if
   there is none, that same address.

### User Story 3 - A log I can rely on (Priority: P1)

As the operator, I can rely on what the log says.

**Why this priority**: Text from a browser can forge log lines or carry private data.

**Independent Test**: Report a browser error with line breaks and read the log.

**Acceptance Scenarios**:

1. **Given** a browser error whose text has line breaks, **When** the browser
   reports it, **Then** the log has one fixed event and nothing of the text.

### Edge Cases

- An image whose address isn't https: like every other link with such an address,
  its text is shown but can't be opened.
- A description of only spaces counts as none.
- A long address wraps inside the reply, also at a width of 320 px.
- If a link has text next to the image, its text stays and the description is part of it.
- Errors and refusals sent before the console has started forbid framing too.

## Requirements

### Functional Requirements

- **FR-001**: Every response of the management app, including static files, errors
  and redirects, MUST carry `Content-Security-Policy: frame-ancestors 'none'` and
  `X-Frame-Options: DENY`. This MUST also hold for the pages in the released image.
- **FR-002**: If a response already has a content security policy, its rules MUST
  stay in force next to the rule against framing.
- **FR-003**: Both consoles MUST show an image in a reply as a link to the image's
  address. Its text MUST be the description, or the address if there is none.
  The page MUST NOT contain an image element for it, not even a hidden one.
- **FR-004**: The browser MUST NOT request anything for the image until the person
  opens the link, and the link MUST follow the same rules as every other link in a reply.
- **FR-005**: An image inside a link MUST give one link, to the address of the
  link around it. Its text MUST be the image's description, or that same address
  if there is none. The image's own address isn't used.
- **FR-006**: Each error that the browser reports to the application MUST leave
  one log event with a fixed name and fixed values. No text from the browser and
  no text of a reply may be logged.
- **FR-007**: Apart from images in replies, the pages of both consoles MUST look
  and work as before.
- **FR-008**: The security and the management console documentation MUST describe
  the three protections.

Visual decision: the link stands where the image stood, in the flow of the text and with the look of the other links in a reply. No icon, preview or extra label.

Diagram decision: not required

## Success Criteria

### Measurable Outcomes

- **SC-001**: All five kinds of response (page, API answer, static file, error,
  redirect) forbid framing.
- **SC-002**: Showing a reply with an image causes no request to the image's
  address in either console.
- **SC-003**: A reported browser error with line breaks leaves exactly one log
  event, and none of its text is in the log.
- **SC-004**: The existing tests of both consoles pass; only those that expect an
  image in a reply change.

## Assumptions

- No page has to frame the console; the issue excludes it without exception.
- Limits that the platform already applies to reported errors stay. An error it
  drops was not reported to the application, so it leaves no event.
- Out of scope: a complete content security policy, the runtime, roles and
  sessions, and images in other places than replies.
- No new dependency, setting or service.
