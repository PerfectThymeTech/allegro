"""Saved targets in the synthetic editor. Keep each page's preconditions server-side."""

from collections.abc import Callable
from functools import partial
from typing import Any, cast

import reflex as rx

from management_app.state.editor_draft import (
    DRAFT_UNAVAILABLE,
    Document,
    EditorServices,
    personal_drafts,
)


def draft_page(content: Callable[[], rx.Component]) -> Callable[[], rx.Component]:
    from management_app.pages.channels import channels_content
    from management_app.pages.community_agent import community_agent_content
    from management_app.pages.settings import settings_content

    if content is channels_content:
        return partial(channels_content, personal=True)
    if content is community_agent_content:
        return partial(community_agent_content, personal=True)
    if content is settings_content:
        return partial(settings_content, personal=True)
    # By name: the legacy console must not import the v2 pages.
    if getattr(content, "__module__", "") in (
        "management_app.pages.releases",
        "management_app.pages.studio",
    ):
        return partial(cast(Callable[..., rx.Component], content), personal=True)
    return content


class DraftState(rx.State):
    markers: list[dict[str, str]] = []
    notice: str = ""
    revision: str = ""
    count_label: str = ""
    result: str = ""
    outdated: bool = False
    _views: dict[str, Document] = {}

    def _summary(self, body: Document) -> None:
        self.markers = [
            {
                "key": change["key"],
                "label": change["label"],
                "byline": f"{change['actor']} · {change['edited_at']}",
            }
            for change in body["changes"]
        ]
        count = len(self.markers)
        self.revision = f"R{body['nextRevision']}" if count else ""
        self.count_label = f" · {count} change" + ("" if count == 1 else "s")
        self.outdated = body["updateRequired"]
        self.notice = "Update required before publishing." if self.outdated else ""

    def _remember(self, page: str, body: Document) -> Document:
        self._views[page] = {key: body[key] for key in ("version", "operation", "liveEtag")}
        self._summary(body)
        return {**body["graph"], "revisionNumber": body["revisionNumber"]}

    def _save(self, page: str, **section: Document) -> Document:
        self.result = ""
        return self._views[page] | {"action": "save"} | section

    async def _services(self) -> EditorServices:
        from management_app.state.settings import SettingsState

        services = (await self.get_state(SettingsState))._services()
        if not personal_drafts(services):
            raise ValueError("draft_host_required")
        return services

    def _current(self, services: EditorServices) -> None:
        """Authorization may end during an await: recheck it before retaining a response."""
        session = self.router.session
        services.guard.authorize(session.session_id, session.client_token)

    @rx.event
    async def refresh(self) -> None:
        session = self.router.session
        try:
            services = await self._services()
            response = await services.request(
                session.session_id, session.client_token, "GET", path="/draft/v1"
            )
            response.raise_for_status()
            self._current(services)
            self._summary(response.json())
        except Exception:
            self._views = {}
            self.markers = []
            self.revision = self.result = self.notice = ""

    @rx.event
    async def open_review(self, page: str) -> Any:
        """Open the user's draft on Releases. Leaving an editor would lose unsaved edits."""
        from management_app.state.draft_review import DraftReviewState
        from management_app.state.releases import ReleasesState

        self.result = ""
        if page == "releases":
            return DraftReviewState.open_mine
        review = await self.get_state(DraftReviewState)
        if page in ("channels", "studio") and await review._unsaved():
            self.result = "You have unsaved edits. Save or reload them before you publish."
            return None
        review._wanted = True
        # A list from an earlier visit would show the page twice, and close the draft again.
        releases = await self.get_state(ReleasesState)
        releases.revisions, releases.loading = [], True
        return rx.redirect("/releases")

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
                self._current(services)
                self._remember(page, response.json())
                return SettingsState.load if page == "settings" else ConfigurationEditorState.load
            if response.status_code == 409:
                self.notice = "Draft changed. Reload before discarding."
            elif response.status_code == 503:
                self.notice = DRAFT_UNAVAILABLE
            else:
                self.notice = "Discard refused. Check dependent changes."
        except Exception:
            self.notice = "Discard unavailable. Reload to check saved changes."
        return None
