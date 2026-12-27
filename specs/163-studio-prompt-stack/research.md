# Decisions — #163

Baseline: `cc7bc0d`; [clarify answers](spec.md#clarifications).

| Decision | Reason and trade-off |
| --- | --- |
| `default_prompts` returns named layers, and `compose` joins them. | The stack, total, preview and publishing check then can't differ. The result of `compose` stays byte for byte the same. |
| A contract test compares the management rule with the runtime's `compose_instructions`. | The runtime is a separate application and can't import management code. An existing test already loads the management module this way. |
| Sizes and the total are calculated on the server from the edit that is sent anyway. | No extra request for counting. The page's own counters would count in the browser, which could differ from the runtime. |
| A text over its own limit stays in the draft and is marked. | Today's edit action accepts it and publishing refuses it; refusing it earlier would be a new rule. |
| Text fields send an edit after 500 ms without typing, or when they lose focus. | Today's 200 ms can send single letters when someone types slowly. Leaving a field sends the text at once, so nothing is lost. |
| The total is the length of the composed text, never the sum of the layers. | Blank lines between layers count, and empty layers are left out. |
| Shared layers come from the version the Studio has loaded. | It is the version that publishing checks the agent against. |
| Links to Channels carry the section in the address, for example `/channels?section=text`. | Channels opens on Voice today. The address needs no storage; an unknown section opens Voice. |
| Unsaved edits survive the way to Channels and back. | Links inside the console keep them on the server today; only a full page load warns. |
| Try in Test Lab reuses the Test agent button with its own label and reason ID. | Same role check and same warning about unsaved changes. The ID must be unique on the page. |
| The bar reads the existing service status once when it appears, in the background. | The server keeps that status for a minute. A failure gives "model unknown" and never holds up the page. |
| Copy uses the clipboard action that Reflex provides. | No new dependency. |
| No new diagram. | Clarified; the two guides describe the order in text. |
