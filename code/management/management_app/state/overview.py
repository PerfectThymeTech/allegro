"""Overview state: the live revision and the user's draft, read on the server."""

import asyncio
from collections.abc import AsyncIterator, Awaitable, Callable
from dataclasses import dataclass, field
from typing import Any, Final, NamedTuple

import reflex as rx
from fastapi import FastAPI, HTTPException, Request
from reflex_base.registry import RegistrationContext

from management_app import security
from management_app.page_registry import V2
from management_app.reflex_security import ReflexEventGuard
from management_app.services import attention
from management_app.services.attention import REACHABILITY, VOICE, Check, Unreachable
from management_app.services.graph_view import unreachable
from management_app.state.overview_traffic import keep_focus

LOADING = "Loading live revision"
LIVE_UNAVAILABLE: Final = "Live revision can't be read"
DRAFT_UNREAD: Final = "Your draft can't be read"
NO_DRAFT: Final = "You have no draft."
UNNAMED: Final = "Unnamed community"
RELEASE_CARD: Final = "overview-release"
ATTENTION_CARD: Final = "overview-attention"
# The two parts of the Release card, each with a read of its own.
LIVE: Final = "live"
DRAFT: Final = "draft"
READ_SECONDS = 10
AGENT_READ_SECONDS = 2


class LiveRevision(NamedTuple):
    # None when nothing was ever published.
    number: int | None
    live: bool
    # The names of the live communities that callers can't reach, for editors only.
    unreachable: tuple[str, ...] = ()


class Drafts(NamedTuple):
    """The user's own draft in words, and of the other drafts only their number."""

    revision: str = ""
    changes: str = ""
    result: str = ""
    colleagues: int = 0
    # The names of the communities that callers can't reach in the user's own draft.
    unreachable: tuple[str, ...] = ()


class DatasetAgents(NamedTuple):
    choices: list[str]
    missing: set[str]


@dataclass(frozen=True, slots=True)
class OverviewServices:
    """Authorize and project live configuration reads for console pages."""

    guard: ReflexEventGuard = field(repr=False)
    test_role: str | None
    read_active: Callable[[], Awaitable[tuple[dict[str, Any], str] | None]] = field(repr=False)

    def authorize(self, sid: str, token: str) -> bool:
        return self._roles(sid, token)[0]

    def pages(self, sid: str, token: str) -> list[str]:
        """The pages of Console v2 that the user may open."""
        editor, tester = self._roles(sid, token)
        return V2.allowed_pages(
            editor=editor, tester=tester, tester_only_tests=security.TESTER_ONLY_TESTS
        )

    def _roles(self, sid: str, token: str) -> tuple[bool, bool]:
        identity = self.guard.identity
        headers = self.guard.request_headers(sid, token, mutation=False)
        request = Request(
            {
                "type": "http",
                "headers": [
                    (name.lower().encode("ascii"), value.encode("ascii"))
                    for name, value in headers.items()
                ],
            }
        )
        roles = identity.browser_session(request, mutation=False).principal.roles
        editor = identity.policy.manager_role in roles
        tester = self.test_role is not None and self.test_role in roles
        if not editor and not tester:
            raise HTTPException(403, "permission_denied")
        return editor, tester

    async def live_revision(self, sid: str, token: str) -> LiveRevision:
        self.authorize(sid, token)
        async with asyncio.timeout(READ_SECONDS):
            publication = await self.read_active()
        editor = self.authorize(sid, token)
        if publication is None:
            return LiveRevision(None, False)
        document = publication[0]
        names = {row["communityId"]: row["name"] for row in document["communities"]}
        return LiveRevision(
            int(document["revisionNumber"]),
            any(community["enabled"] is True for community in document["communities"]),
            tuple(names[key] or UNNAMED for key in unreachable(document)) if editor else (),
        )

    async def dataset_agents(self, sid: str, token: str, expected: set[str]) -> DatasetAgents:
        """Return only missing stored names for testers; editors also get the available choices."""
        editor = self.authorize(sid, token)
        if not editor and not expected:
            return DatasetAgents([], set())
        async with asyncio.timeout(AGENT_READ_SECONDS):
            publication = await self.read_active()
        if publication is None:
            return DatasetAgents([], set())
        names: list[str] = [agent["name"] for agent in publication[0]["agents"]]
        return DatasetAgents(names if editor else [], expected.difference(names))


def _draft_services() -> Any:
    """The services of the drafts, or None when this host has no drafts per user."""
    from management_app.state.editor_draft import personal_drafts

    api = RegistrationContext.ensure_context().app.api_transformer
    services = getattr(getattr(api, "state", None), "editor_services", None)
    return services if personal_drafts(services) else None


async def _read_drafts(services: Any, sid: str, token: str) -> Drafts:
    from management_app.services.issue_wording import item_names
    from management_app.state.release_card import check_result, counted

    async def read(path: str) -> Any:
        response = await services.request(sid, token, "GET", path=path)
        response.raise_for_status()
        services.guard.authorize(sid, token)
        return response.json()

    async with asyncio.timeout(READ_SECONDS):
        rows = (await read("/draft/v1/drafts"))["drafts"]
        others = sum(not row["mine"] for row in rows)
        body = await read("/draft/v1/review") if len(rows) > others else None
    if body is None or not body["changes"]:
        return Drafts(colleagues=others)
    names = item_names(body["graph"], body["blockers"])
    return Drafts(
        f"R{body['nextRevision']}",
        counted(len(body["changes"]), "change"),
        check_result(body),
        others,
        tuple(names.get(f"communities:{key}") or UNNAMED for key in body["unreachable"]),
    )


async def _answer(read: Awaitable[Any]) -> Any:
    """What the read returns, or None when it fails. Nothing of the error is logged."""
    try:
        return await read
    except Exception:
        return None


def _reachability(found: dict[str, Any], *, drafts: bool) -> Check | None:
    """The user's own draft, else the live revision; None while its read isn't done."""
    draft = found.get(DRAFT)
    if drafts and not (draft and not draft.revision):
        if DRAFT not in found:
            return None
        names = draft and Unreachable(draft.unreachable, "In your draft")
    elif LIVE not in found:
        return None
    else:
        live = found[LIVE]
        names = live and Unreachable(live.unreachable, "Live")
    return attention.checked(REACHABILITY, names)


async def _read(page: Any, *, announce: bool) -> AsyncIterator[Any]:
    """Read both parts of the Release card at once and show each as soon as it is there.

    The same answers tell whether communities can't be reached, which has a time limit.

    `page` is the state of a background event. Only its newest read writes.
    """
    async with page:
        page._newest += 1
        number = page._newest
        session = page.router.session
        who = (session.session_id, session.client_token)
        try:
            services = page._services()
            page._pages = services.pages(*who)
            page.can_release = "releases" in page._pages
            drafts = _draft_services() if page.can_release else None
        except Exception:
            page._clear()
            page._show(LIVE, None)
            page._pages = None
            page._draw(attention.Card([], error=attention.UNAVAILABLE), announce=announce)
            return
        page.has_drafts = drafts is not None
        if announce:
            page._clear(loading=True)
            page._look(REACHABILITY, Check(), announce=True)
        else:
            page._look(REACHABILITY, page._checks.get(REACHABILITY, Check()), announce=False)
    reads = {LIVE: services.live_revision(*who)}
    if drafts is not None:
        reads[DRAFT] = _read_drafts(drafts, *who)
    parts = {asyncio.create_task(_answer(read)): part for part, read in reads.items()}
    limit = asyncio.create_task(attention.limit())
    pending = {limit, *parts}
    found: dict[str, Any] = {}
    try:
        while pending - {limit}:
            done, pending = await asyncio.wait(pending, return_when=asyncio.FIRST_COMPLETED)
            answers = {parts[task]: task.result() for task in done if task in parts}
            found |= answers
            check = _reachability(found, drafts=drafts is not None)
            async with page:
                if page._newest != number:
                    return
                if check is None and limit in done:
                    check = page._late(REACHABILITY)
                losing = [RELEASE_CARD] if page._losing(answers) else []
                if check and page._loses(REACHABILITY, check):
                    losing.append(ATTENTION_CARD)
            if losing:
                yield rx.call_script(keep_focus(*losing))
            async with page:
                if page._newest != number:
                    return
                for part, answer in answers.items():
                    page._show(part, answer)
                if check:
                    page._look(REACHABILITY, check, announce=announce)
                if not pending - {limit}:
                    page.announcement = page._said() if announce else ""
    finally:
        for task in (limit, *parts):
            task.cancel()


class OverviewState(rx.State):
    headline: str = LOADING
    live: str = ""
    live_error: str = ""
    live_loading: bool = True
    # Whether this user can have a draft here at all.
    has_drafts: bool = False
    draft: str = ""
    changes: str = ""
    result: str = ""
    colleagues: str = ""
    draft_error: str = ""
    draft_loading: bool = False
    can_release: bool = False
    announcement: str = ""
    attention_items: list[dict[str, str]] = []
    attention_loading: bool = True
    attention_error: str = ""
    # Whether a check that the user could act on has failed or is late.
    attention_incomplete: bool = False
    attention_said: str = ""
    _checks: dict[str, Check] = {}
    # The pages that the user may open; None until the server has read the roles.
    _pages: list[str] | None = None
    _newest: int = 0

    def _services(self) -> OverviewServices:
        api = RegistrationContext.ensure_context().app.api_transformer
        services = getattr(getattr(api, "state", None), "overview_services", None)
        if not isinstance(api, FastAPI) or not isinstance(services, OverviewServices):
            raise RuntimeError("overview_unavailable")
        return services

    def _clear(self, *, loading: bool = False) -> None:
        self.headline = LOADING
        self.live = self.live_error = self.announcement = ""
        self.draft = self.changes = self.result = self.colleagues = self.draft_error = ""
        if not loading:
            self.has_drafts = self.can_release = False
        self.live_loading = loading
        self.draft_loading = loading and self.has_drafts

    def _losing(self, answers: dict[str, Any]) -> bool:
        """Whether a button of the card disappears with these answers."""
        found = answers.get(DRAFT)
        return bool(
            (self.live_error and answers.get(LIVE))
            or (self.draft_error and found)
            or (DRAFT in answers and bool(self.draft) != bool(found and found.revision))
        )

    def _show(self, part: str, found: Any) -> None:
        """Show what one read has found; None is a failed read."""
        if part == LIVE:
            self.live_loading = False
            self.live_error = "" if found else LIVE_UNAVAILABLE
            if found is None:
                self.headline, self.live = LIVE_UNAVAILABLE, ""
            elif found.live:
                self.headline = f"Live on revision R{found.number}"
                self.live = f"R{found.number} live"
            else:
                self.headline, self.live = "Nothing is live yet", "Nothing live"
            return
        self.draft_loading = False
        self.draft_error = "" if found else DRAFT_UNREAD
        found = found or Drafts()
        self.draft = f"Draft {found.revision}" if found.revision else ""
        self.changes, self.result = found.changes, found.result
        self.colleagues = {0: "", 1: "1 colleague has a draft"}.get(
            found.colleagues, f"{found.colleagues} colleagues have drafts"
        )

    def _said(self) -> str:
        said = [self.live or self.live_error]
        if self.draft:
            said.append(f"{self.draft}, {self.changes}, {self.result}")
        elif self.has_drafts:
            said.append(self.draft_error or NO_DRAFT.rstrip("."))
        if self.colleagues:
            said.append(self.colleagues)
        return f"Release: {'. '.join(said)}."

    def _refresh_attention_pages(self, sid: str, token: str) -> None:
        try:
            self._pages = self._services().pages(sid, token)
        except HTTPException, RuntimeError:
            self._pages = []
        self._checks = {
            key: check for key, check in self._checks.items() if self._permits_check(key)
        }

    def _permits_check(self, key: str) -> bool:
        return attention.RULES[key].page in (self._pages or ())

    def _look(self, key: str, check: Check | None, *, announce: bool) -> None:
        """Keep the state of one check and show what follows from all of them."""
        if check is not None and self._permits_check(key):
            self._checks = {**self._checks, key: check}
        if self._pages is not None:
            self._draw(attention.card(self._pages, self._checks), announce=announce)

    def _late(self, key: str) -> Check:
        return self._checks.get(key, Check())._replace(problem=attention.LATE)

    def _loses(self, key: str, check: Check | None) -> bool:
        """Whether a button of Needs attention disappears with this check."""
        if self._pages is None:
            return False
        checks = self._checks if check is None else {**self._checks, key: check}
        card = attention.card(self._pages, checks)
        retry = self.attention_incomplete or bool(self.attention_error)
        kept = {item["key"] for item in card.items}
        return (retry and not card.incomplete and not card.error) or any(
            item["key"] not in kept for item in self.attention_items
        )

    def _draw(self, card: attention.Card, *, announce: bool) -> None:
        self.attention_items, self.attention_loading = card.items, card.loading
        self.attention_error, self.attention_incomplete = card.error, card.incomplete
        said = [item["title"] for item in card.items]
        if card.error or card.incomplete:
            said.append(card.error or "Some checks are unavailable")
        self.attention_said = (
            f"Needs attention: {'. '.join(said or ['Nothing needs attention'])}."
            if announce and not card.loading
            else ""
        )

    # In the background, so that a slow read cannot hold up Service health.
    @rx.event(background=True)
    async def load(self) -> AsyncIterator[Any]:
        async for sent in _read(self, announce=True):
            yield sent

    @rx.event(background=True)
    async def refresh(self) -> AsyncIterator[Any]:
        """Read again without an announcement; the last values stay until then."""
        async for sent in _read(self, announce=False):
            yield sent

    @rx.event
    def retry(self) -> list[Any]:
        """Read again, and check the status again if that is what has failed."""
        # Imported here, because the status hands its answer over to this module.
        from management_app.state.status import StatusState

        voice = self._checks.get(VOICE, Check()).problem == attention.FAILED
        again = voice and attention.RULES[VOICE].page in (self._pages or ())
        return [OverviewState.load, *([StatusState.refresh] if again else [])]

    @rx.event
    def review(self) -> Any:
        """Open the user's own draft on Releases."""
        # Imported here, because a host without drafts per user never loads their state.
        from management_app.state.drafts import DraftState

        return DraftState.open_review("overview")
