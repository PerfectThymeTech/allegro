# Decisions: #162

Baseline: `1a070a2e`; [clarify answers](spec.md#clarifications). The xyflow facts
were read in the source of the pinned version 12.12.0.

| Decision | Reason and rejected alternative |
| --- | --- |
| The view and the open outline are Reflex client state of the page, passed to the bar and the canvas. | A trial render showed that one value and its setter bind to both `segmented` and the canvas. The outline then starts closed on each visit. Server state would send view settings to the server. |
| `segmented` stays unchanged. The page's view control wraps its Voice and Text buttons in a tooltip. | #162 limits shared edits. A tooltip option in the shared control would change it for one caller. |
| The canvas carries the chosen view, each card carries its additions, and style rules fade the rest. | No card is rebuilt, so the measured sizes from #377 and the focus stay. Changing the data of 200 cards on each switch was rejected. |
| Fading has its own look, not the look of disabled agents. | A disabled agent with the addition must not read as faded (SC-001). Lower opacity for the whole card would fail the contrast rule for names. |
| The canvas is wrapped in xyflow's provider, with the toolbar before the cards. | The viewport functions work there, and the keyboard reaches the toolbar first. Inside the graph it would come after up to 200 agents. |
| Only the toolbar and the minimap follow the zoom level. | The cards aren't drawn again while zooming (SC-002). |
| A zoom step starts from the shown, rounded percentage. | 44 percent becomes 54, also after the wheel or a fit. Rounding to the next multiple of 10 would not be a step of 10 points. |
| A button at its limit is marked disabled but stays focusable. | A natively disabled button can drop the keyboard focus. |
| `+`, `-`, `0` and `F` are read on the canvas region. | They can't fire elsewhere and don't collide with `Ctrl K` of #360. |
| Zoom, fit and jumps are never animated. | This meets reduced motion without a second path, and quick presses always start from the final level. |
| The editor's own moves are marked: pointer, wheel and pinch by their event; toolbar, keys and minimap by their handler. | xyflow reports automatic moves without an event. Without the mark, an automatic fit would be saved as the editor's choice. |
| xyflow's `MiniMap` shows the communities; agents are left out by style. | It already draws the visible part and supports dragging; a click centers that point. An own minimap was rejected. |
| The minimap hides by a container query on the canvas. | The outline and the inspector make the canvas smaller too, so the window width is the wrong measure. |
| The view has its own storage key for each user next to the card positions. | The limit of 400 card entries can't remove it, and the shared storage code stays unchanged. |
| No new diagram. | Clarified (Q2). |

Two points can only be confirmed in the running page and are part of T002: a
click on the empty canvas gives it the focus, and the first fit works
inside the provider. If one fails, the canvas sets the focus or fits itself; the
behavior in the spec stays the same.
