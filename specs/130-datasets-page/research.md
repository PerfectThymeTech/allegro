# Decisions — #130

Baseline: `10c898c`; [human decisions](spec.md#clarifications).

| Decision | Evidence and trade-off |
| --- | --- |
| The page state calls the [evaluation service](../../code/management/management_app/services/evaluation.py) in process. | The issue rules out a new API. The service already checks the role, limits and version on every call. |
| Take the person and roles from the session on every event, as the [Overview](../../code/management/management_app/state/overview.py) does. | A role that ends while the page is open stops working at once. Roles kept in page state would not. |
| Rely on Reflex running one client's events in order, and read the current selection when a read starts. | [Releases](../138-releases-history/research.md) works this way. The last selection always wins without tracking requests. A slow read can delay the next one by the store's two-second limit. |
| After a conflict, load the latest version, keep the dialog open and let the next **Save** start from it. | Nothing has to be typed again, and the editor sees the other change first. A removal closes instead, because the case may have changed. |
| After an unclear save, read the version that the save would have created and compare it with what was sent. | The latest version could already be someone else's later save. The same content means the save worked. If the version doesn't exist, the text stays, and another **Save** starts from the same version, so the store can accept only one of the two. A new dataset keeps its ID between tries for the same reason. |
| Identify a case by its position in the version shown. | Cases have no ID and names can repeat. A version never changes, so the position is exact. |
| Match the expected agent by its stored name. | #119 stores a name, not an ID. A renamed agent therefore reads as no longer in the live revision. |
| Put the ID into the address with `history.replaceState`. | Reflex reads the live query string with every event, so a reload and a copied link work without a navigation. |
| Remember a linked ID in `sessionStorage` from code that runs when the page's script loads, put it back into the address after sign-in, and delete it once the page is shown. | [Sign-in returns](../../code/management/management_app/components/frame.py) accept exact routes only, and page content isn't mounted while signed out. Changing the shared frame is out of scope. The browser journey must prove it. |
| Keep the last count in process memory and reload the session profile when it changes. | The registry's `badge_provider` is synchronous and must not read storage. Each app instance has its own last number, and a restart clears it, as accepted in Q3. |
