"""The selected conversation: its row, its id and its timeline, read on the server."""

from typing import TYPE_CHECKING

import reflex as rx

from management_app.state.conversation_timeline import Timeline

if TYPE_CHECKING:
    from management_app.state.conversations import ConversationsServices, Detail

PANEL = "conversation-panel"
NOTHING = Timeline("", "", "", "", "", 0, 0, [])


class ConversationPanel(rx.State, mixin=True):
    selected: str = ""
    # "none", "loading", "shown", "gone" or "failed".
    panel: str = "none"
    # Only after the role check of the read that asked for it.
    conversation_id: str = ""
    # "copied" or "refused", for the id that is shown now.
    copy_result: str = ""
    timeline: Timeline = NOTHING
    # The id behind each listed row, by a key that this tab never uses twice.
    _ids: dict[str, str] = {}
    _next_key: int = 0
    _chosen: str = ""
    # Opened from the other part of a switched conversation, so it needs no row.
    _linked: bool = False
    # A tab reads one record at a time. The newest selection waits and drops a late answer.
    _asked: int = 0
    _panel_reading: bool = False

    if TYPE_CHECKING:

        def _connection(self) -> tuple[ConversationsServices, str, str]: ...

    def _empty_panel(self, panel: str) -> None:
        """Forget what is shown, and the answer that is still on its way."""
        self._asked += 1
        self.panel, self.conversation_id, self.timeline = panel, "", NOTHING
        self.copy_result = ""

    def _ask(self) -> bool:
        """Clear the panel for a new read. Whether the caller has to do it, as none is running."""
        self._empty_panel("loading")
        if self._panel_reading:
            return False
        self._panel_reading = True
        return True

    def _list(self, ids: list[str]) -> None:
        self._ids = self._ids | {str(self._next_key + n): key for n, key in enumerate(ids)}
        self._next_key += len(ids)

    def _mark_chosen(self) -> None:
        self.selected = next((row for row, key in self._ids.items() if key == self._chosen), "")

    def _keep_selection(self) -> None:
        """Mark the selected conversation in the new rows, or clear it if it isn't there."""
        if not self._chosen:
            return
        self._mark_chosen()
        if not self.selected and not self._linked:
            self._chosen = ""
            self._empty_panel("none")

    @rx.event(background=True)
    async def select(self, key: str) -> None:
        """Read one listed conversation; a key of a replaced row changes nothing."""
        async with self:
            if key not in self._ids:
                return
            # The browser never sees the new row with the previous timeline.
            self.selected, self._chosen, self._linked = key, self._ids[key], False
            reads = self._ask()
        if reads:
            await self._read_chosen()

    @rx.event(background=True)
    async def open_other(self) -> None:
        """Read the other part of a conversation that switched, even if no row lists it."""
        async with self:
            other = next((entry.link for entry in self.timeline.entries if entry.link), "")
            if not other:
                return
            self._chosen, self._linked = other, True
            self._mark_chosen()
            reads = self._ask()
        if reads:
            await self._read_chosen()

    @rx.event(background=True)
    async def read_again(self) -> None:
        async with self:
            reads = bool(self._chosen) and self._ask()
        if reads:
            await self._read_chosen()

    @rx.event
    def show_copy_result(self, answer: list[str]) -> None:
        """Say whether the browser copied the id, unless another selection came in between."""
        conversation_id, result = answer
        if conversation_id == self.conversation_id:
            self.copy_result = result

    async def _read_chosen(self) -> None:
        try:
            while await self._read_latest():
                pass
        except BaseException:
            async with self:
                self._panel_reading = False
            raise

    async def _read_latest(self) -> bool:
        """Read the newest selection. Whether another one replaced it and has to be read too."""
        async with self:
            asked, chosen = self._asked, self._chosen
            if not chosen:
                self._panel_reading = False
                return False
        detail: Detail | None = None
        try:
            async with self:
                services, sid, token = self._connection()
            detail = await services.detail(sid, token, chosen)
        except Exception:
            detail = None
        async with self:
            if asked != self._asked:
                return True
            self._panel_reading = False
            self.panel = "failed" if detail is None else detail.state
            if detail is not None:
                self.conversation_id = detail.record_id
                self.timeline = detail.timeline or NOTHING
            return False
