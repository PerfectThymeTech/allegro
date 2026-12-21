"""Saved targets in the synthetic editor. Keep each page's preconditions server-side."""

from collections.abc import Callable
from functools import partial
from typing import Any

import reflex as rx

from management_app.state.editor_draft import Document, personal_drafts


def draft_page(content: Callable[[], rx.Component]) -> Callable[[], rx.Component]:
    from management_app.pages.community_agent import community_agent_content
    from management_app.pages.settings import settings_content

    if content is community_agent_content:
        return partial(community_agent_content, personal=True)
    if content is settings_content:
        return partial(settings_content, personal=True)
    return content


class DraftState(rx.State):
    markers: list[dict[str, str]] = []
    notice: str = ""
    _views: dict[str, Document] = {}

    def _remember(self, page: str, body: Document) -> Document:
        self._views[page] = {key: body[key] for key in ("version", "operation", "liveEtag")}
        self.markers = [
            {"key": change["key"], "label": change["label"]} for change in body["changes"]
        ]
        self.notice = "Update required before publishing." if body["updateRequired"] else ""
        return {**body["graph"], "revisionNumber": body["revisionNumber"]}

    def _save(self, page: str, **section: Document) -> Document:
        return self._views[page] | {"action": "save"} | section

    @rx.event
    async def discard(self, page: str, target: str) -> Any:
        from management_app.state.configuration_editor import ConfigurationEditorState
        from management_app.state.settings import SettingsState

        if page not in self._views or (
            target != "all" and not any(m["key"] == target for m in self.markers)
        ):
            return None
        try:
            editor = (
                await self.get_state(SettingsState)
                if page == "settings"
                else await self.get_state(ConfigurationEditorState)
            )
            services = editor._services()
            if not personal_drafts(services) or editor.busy or editor.dirty:
                self.notice = "Save or reload unsaved edits before discarding."
                return None
            session = self.router.session
            response = await services.request(
                session.session_id,
                session.client_token,
                "PUT",
                path="/draft/v1",
                graph=self._views[page]
                | {"action": "discard", "target": target, "confirm": target},
            )
            if response.status_code == 200:
                self._remember(page, response.json())
                return SettingsState.load if page == "settings" else ConfigurationEditorState.load
            if response.status_code == 409:
                self.notice = "Draft changed. Reload before discarding."
            else:
                self.notice = "Discard refused. Check dependent changes."
        except Exception:
            self.notice = "Discard unavailable. Reload to check saved changes."
        return None
