"""Saved targets in the synthetic editor. Keep each page's preconditions server-side."""

import json
from collections.abc import Callable
from functools import partial
from typing import Any, cast

import reflex as rx

from management_app.api.configuration import CONFIRMATION_HEADER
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
    reviewing: bool = False
    outdated: bool = False
    confirmations: str = ""
    confirmed: bool = False
    warnings: list[str] = []
    blockers: list[str] = []
    conflicts: list[dict[str, str]] = []
    ready: bool = False
    _review: Document = {}
    _opener: str = ""
    _page: str = ""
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
            self._clear_review()
            self._views = {}
            self.markers = []
            self.revision = self.result = self.notice = ""

    def _clear_review(self) -> None:
        self._review = {}
        self.conflicts = []
        self.confirmations = ""
        self.confirmed = self.ready = self.reviewing = False
        self.warnings = []
        self.blockers = []

    @rx.event
    async def review(self, page: str, opener: str) -> None:
        from management_app.state.configuration_editor import ConfigurationEditorState
        from management_app.state.settings import SettingsState

        self._clear_review()
        self._page = page
        self._opener = "draft-pill" if opener == "pill" else "draft-action"
        self.result = ""
        self.reviewing = True
        try:
            studio = await self.get_state(ConfigurationEditorState)
            settings = await self.get_state(SettingsState)
            if studio.dirty or settings.dirty or studio.busy or settings.busy:
                self.blockers = ["Save or reload unsaved edits before reviewing."]
                return
            session = self.router.session
            services = await self._services()
            response = await services.request(
                session.session_id, session.client_token, "GET", path="/draft/v1/review"
            )
            response.raise_for_status()
            self._current(services)
            body = response.json()
            self._summary(body)
            if not self.markers:
                self.blockers = ["No saved changes. Reload the editor."]
                return
            self._review = {key: body[key] for key in ("version", "operation", "liveEtag")}
            for change in self.markers:
                if change["key"] in body["overlaps"]:
                    self.warnings.append("Also being edited: " + change["label"])
            if body["overlapUnavailable"]:
                self.warnings.append("Could not check for overlapping drafts.")
            self.warnings.extend("Unreachable community: " + name for name in body["unreachable"])
            if self.outdated:
                for key, pair in body["conflicts"].items():
                    values = {
                        side: "Removed" if value is None else json.dumps(value, ensure_ascii=False)
                        for side, value in pair.items()
                    }
                    self.conflicts.append({"key": key, "choice": "", **values})
            else:
                self.blockers = [f"{i['path']}: {i['rule_id']}" for i in body["blockers"]]
                self.confirmations = ", ".join(body["confirmations"])
            self.ready = not (self.conflicts or self.blockers or self.confirmations)
        except Exception:
            self._clear_review()
            self.reviewing = True
            self.blockers = ["Review unavailable. Reload the editor."]

    @rx.event
    def close_review(self, opened: bool) -> None:
        if not opened:
            self._clear_review()

    @rx.event
    def restore_focus(self) -> Any:
        return rx.set_focus(self._opener if self.revision else "draft-result")

    @rx.event
    def choose(self, key: str, choice: str) -> None:
        if self.outdated and self._review and not self.blockers and choice in ("mine", "live"):
            for conflict in self.conflicts:
                if conflict["key"] == key:
                    conflict["choice"] = choice
            self.ready = all(row["choice"] for row in self.conflicts)

    @rx.event
    def confirm(self, checked: bool) -> None:
        if self.confirmations and not self.blockers:
            self.confirmed = self.ready = checked is True

    @rx.event
    async def apply_review(self) -> Any:
        from management_app.state.configuration_editor import ConfigurationEditorState
        from management_app.state.settings import SettingsState

        if not self._review or not self.ready or not self.reviewing:
            return None
        self.ready = False
        command = self._review | {"action": "update" if self.outdated else "publish"}
        if self.outdated:
            command["choices"] = {row["key"]: row["choice"] for row in self.conflicts}
        session = self.router.session
        try:
            services = await self._services()
            response = await services.request(
                session.session_id,
                session.client_token,
                "PUT",
                path="/draft/v1",
                graph=command,
                etag=None if self.outdated else command["liveEtag"],
                headers={CONFIRMATION_HEADER: "confirmed"} if self.confirmed else {},
            )
            if response.status_code == 409:
                self.blockers = ["Draft or live revision changed. Close and review again."]
                return None
            if response.status_code == 503:
                self.blockers = [DRAFT_UNAVAILABLE]
                return None
            if response.status_code in (413, 422):
                self.blockers = ["Invalid change. Check the saved values and references."]
                return None
            response.raise_for_status()
            self._current(services)
            body = response.json()
            if self.outdated:
                self._summary(body)
                self.result = "Draft updated." + (
                    " Review again before publishing." if self.markers else ""
                )
            else:
                self.result = f"Published R{body['publishedRevision']}."
                self.revision = self.notice = ""
                self.markers = []
            if response.headers.get("X-Audit-Status") == "pending":
                self.result += " Audit pending."
        except Exception:
            self.blockers = ["Outcome unknown. Reload before trying again."]
            return None
        self._clear_review()
        if self._page == "studio":
            return ConfigurationEditorState.load
        if self._page == "channels":
            return SettingsState.load
        if self._page == "releases":
            from management_app.state.draft_review import DraftReviewState

            return DraftReviewState.refresh
        return None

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
