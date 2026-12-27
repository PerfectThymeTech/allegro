# Decisions — #168

Baseline: `349caa9`; [clarify decisions](spec.md#clarifications).

| Decision | Rationale | Alternatives considered |
| --- | --- | --- |
| Keep the choices as attributes of the `html` element, set by a script in the head. | It runs before the first paint, like the theme's script, and CSS and all page code can read it. Reflex copies the time component's code into every page, so a variable in it isn't shared. | Reflex's `rx.LocalStorage`: rejected, because it sends its value to the server. |
| Replace refused storage by a stand-in in memory. | Tried in Chrome on 2026-12-27 with the Conversations page. With storage denied, the page shows "Application Error" today; with storage full, its top bar hadn't appeared after 15 seconds. With the stand-in, both open and the theme button works. | Guarding only the new entries: rejected, because Reflex's theme code still fails. A browser that also blocks session storage and cookies can't sign in, before or after this change. |
| Format in the browser and send moments. | One formatter, and the zone stays in the browser (Q1). `Intl` knows clock changes and half-hour zones. | Sending the zone to the server: rejected by FR-011. |
| Name a zone by its place where one name covers several times (Q3). | A short name such as CET is wrong for times on the other side of a clock change. | The short name everywhere: rejected by FR-004. |
| Take the list of zones from `Intl.supportedValuesOf("timeZone")`, plus the current choice if it is missing. | No list to maintain. Browsers can accept an older name that isn't in their own list. | A checked-in list: goes out of date. |
| Add vertical spacing tokens for Compact, and leave `sp-*` as they are. | `sp-*` are used about 260 times in shared components and v2 pages, also for horizontal gaps, dots and the 24 px minimum of targets. A vertical place that is missed only stays roomy. | Shrinking `sp-*`, as the plan comment asked: every horizontal gap and target would need an exception, and a missed one breaks FR-008. |
| Leave the sizes of controls, text and the agent graph alone. | Targets stay at least 24 px, and nothing can be cut off. | Smaller controls: rejected by FR-008. |
| Leave the "last changed" text of the legacy agent page in UTC. | Only the legacy console shows it (FR-013). | — |
