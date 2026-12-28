"""The Insights card of the Conversations page: sentences and actions, without their ids."""

from dataclasses import dataclass
from urllib.parse import quote

import reflex as rx

from management_app.services.conversation_insights import Finding
from management_app.state.evaluation_page import app_state

INSIGHTS = "conversations-insights"


@dataclass(frozen=True, slots=True)
class Insight:
    """One finding as the browser gets it; its position stands for the rest."""

    sentence: str
    shows: bool
    # The Routing agent as part of a link, for users who can open Studio.
    routing: str


class ConversationInsightsState(rx.State):
    insights: list[Insight] = []
    loading: bool = True
    failed: bool = False
    _findings: tuple[Finding, ...] = ()

    async def _read(self, again: bool) -> None:
        """Runs beside the list, which never waits for it."""
        async with self:
            self.insights, self._findings, self.loading, self.failed = [], (), True, False
            session = self.router.session
        sid, token = session.session_id, session.client_token
        try:
            services = app_state()
            result = await services.conversation_insights.read(sid, token, again=again)
            studio = "studio" in services.overview_services.pages(sid, token)
        except Exception:
            result = None
        async with self:
            self.loading = False
            if result is None or result.unknown:
                self.failed = True
                return
            self._findings = result.findings
            self.insights = [
                Insight(
                    finding.sentence,
                    bool(finding.filters),
                    quote(finding.routing, safe="") if studio else "",
                )
                for finding in result.findings
            ]

    @rx.event(background=True)
    async def load(self) -> None:
        await self._read(again=False)

    @rx.event(background=True)
    async def retry(self) -> None:
        await self._read(again=True)
