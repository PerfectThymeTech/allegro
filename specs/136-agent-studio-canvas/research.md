# Decisions — #136

Baseline: `ad5b2fb`; [human decisions](spec.md#clarifications).

| Decision | Reason and trade-off |
| --- | --- |
| Separate v2 canvas component, shared view hook. | The legacy canvas must stay unchanged, but saved positions and collapse behavior must match. Sharing only the logic avoids flags in the rendering code. |
| Keep today's item sizes, ids and layout. | Positions saved in the browser stay valid when the shell changes in either direction. |
| Reuse the existing forms and events as they are. | Validation, conflicts and publishing are proven and tested; #150 redesigns the inspector content later. |
| Derive extra card fields in `graph_view.py`. | All of them come from the configuration the page already loads, so no request or stored value is added. |
| Drawer as a plain panel, not a modal dialog. | The forms open their own confirmation dialogs, which a native modal would block. The drawer moves and returns focus itself. |
| No new diagram. | Clarified; the text in `docs/management-frontend.md` describes the page. |
