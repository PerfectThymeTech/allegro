"""Test Lab state: the revision, language and voice choices and the facts of the running test.

The browser receives only what its role may see: `LabServices` leaves out the published voice for
a tester without the editor role, instead of the page hiding it. The choices live in this
page's state alone, so they never reach the configuration, another session or a caller.
"""

import asyncio
from collections.abc import Awaitable, Callable
from dataclasses import dataclass, field
from typing import Any, Final, NamedTuple, TypedDict, cast

import reflex as rx
from fastapi import FastAPI
from reflex.event import EventSpec
from reflex_base.registry import RegistrationContext

from management_app.adapters.configuration_repository import verified_revision
from management_app.adapters.draft_repository import DraftView
from management_app.adapters.test_copies import COPY, DraftCopies, StoredCopy
from management_app.reflex_security import DraftEventGuard, ReflexEventGuard
from management_app.services.configuration_publication import ConfigurationRejected
from management_app.services.configuration_validation import ConfigurationValidator
from management_app.services.issue_wording import sentences
from management_app.services.test_revisions import limited_tools, tested_graph
from management_app.services.turn_judging import AgentTools
from management_app.services.voice_choice import DEFAULT_LANGUAGE, fitting_voice
from management_app.state.settings import voice_cards
from management_app.state.test_console import TestConsoleState, require_tester
from management_app.state.test_revision import (
    DRAFT,
    DRAFT_GONE,
    DRAFT_REJECTED,
    MORE,
    MY_DRAFT,
    NO_DRAFTS,
    PAGE_SIZE,
    REJECTED,
    RevisionRow,
    Tested,
    draft_row,
    limited_sentence,
    revision_rows,
    tested_draft,
    unreadable,
)

READ_SECONDS = 10
# Not a voice id: a colon is outside the pattern of `VoiceId`.
PUBLISHED = ":published"


class Voice(TypedDict):
    id: str
    name: str
    details: str
    default: bool


class VoiceGroup(TypedDict):
    language: str
    voices: list[Voice]


class Facts(NamedTuple):
    """One revision as one role may see it. An empty value is unknown or not for this role."""

    revision_id: str = ""
    revision: str = ""
    agent: str = ""
    voice: str = ""
    idle: str = ""
    # The id and name of every agent and tool, for an editor only.
    agents: tuple[tuple[str, str], ...] = ()
    tools: tuple[tuple[str, str], ...] = ()
    # Every agent with the read-only tools that it may use, for the judges of a turn.
    assigned: tuple[AgentTools, ...] = ()


class AgentNames(TypedDict):
    revisionId: str
    agents: dict[str, str]
    tools: dict[str, str]


class SessionFacts(TypedDict):
    revision: str
    revision_id: str
    earlier: bool
    changed: bool
    conversation_id: str
    agent: str
    voice: str
    test_only: bool
    idle: str
    retention: str


class LabView(NamedTuple):
    """What one role may see. An empty `own_voice` means the page says only "Published voice"."""

    editor: bool
    published: bool = False
    # The revision of the next test, and the one the running or ended test is pinned to.
    next: Facts = Facts()
    run: Facts | None = None
    voices: list[VoiceGroup] | None = None
    own_voice: str = ""
    # The live revision and earlier ones, newest first, or None if they can't be read.
    revisions: list[RevisionRow] | None = None
    more: bool = False
    tested: Tested = Tested()
    # An editor's own draft and its version, unless it couldn't be read.
    draft: RevisionRow | None = None
    draft_tag: str = ""
    draft_unread: bool = False
    # The version of the draft that the running test was frozen from.
    run_source: str = ""


TEXT_KEPT = (
    "Only its owner can see the conversation, and it is deleted automatically. "
    "If summaries are on, editors can see a short summary for 30 days."
)
VOICE_KEPT = (
    "No transcript is stored unless you switch to text. A recording is kept only if you turned "
    "it on, for 30 days. Only its owner can play it. "
    "If summaries are on, editors can see a short summary for 30 days."
)


def seconds(value: int) -> str:
    count, unit = (value // 60, "minute") if value % 60 == 0 else (value, "second")
    return f"{count} {unit}" + ("" if count == 1 else "s")


def revision_label(identifier: str, number: int) -> str:
    """Only a draft has no id, and a test on one runs on its frozen copy."""
    draft = not identifier or COPY.fullmatch(identifier)
    return MY_DRAFT if draft else f"Revision {number}"


def assigned_tools(document: dict[str, Any]) -> tuple[AgentTools, ...]:
    names = {
        tool["toolId"]: tool["name"]
        for tool in document["tools"]
        if tool.get("effect") == "read_only"
    }
    return tuple(
        (
            agent["agentId"],
            agent["name"],
            # A tool can be assigned once for each of its actions.
            tuple(
                {
                    grant["toolId"]: names[grant["toolId"]]
                    for grant in agent.get("capabilityAssignments", [])
                    if grant["toolId"] in names
                }.items()
            ),
        )
        for agent in document["agents"]
    )


def published_voice(
    document: dict[str, Any], status: dict[str, Any] | None, language: str = ""
) -> str:
    """The voice that a call to this revision starts with, in `language` or its own one."""
    settings = document.get("conversationSettings") or {}
    if status is None:
        # The runtime decides with the catalog, so every choice counts while it can't be read.
        chosen = [settings.get("voice"), *(settings.get("languageVoices") or {}).values()]
        catalog, default = [{"id": voice} for voice in chosen if voice], ""
    else:
        catalog, default = status["supportedVoices"], status["defaults"].get("voice") or ""
    language = language or settings.get("expectedLanguage") or DEFAULT_LANGUAGE
    return fitting_voice(settings, language, catalog, default)


def revision_facts(
    document: dict[str, Any],
    status: dict[str, Any] | None,
    *,
    editor: bool,
    language: str = "",
) -> Facts:
    identity = document["id"], revision_label(document["id"], document["revisionNumber"])
    if not editor:
        return Facts(*identity)
    settings = document.get("conversationSettings") or {}
    defaults = status["defaults"] if status is not None else {}
    names = {voice["id"]: voice["name"] for voice in (status or {}).get("supportedVoices", [])}
    voice = published_voice(document, status, language)
    idle = settings.get("idleTimeoutSeconds") or defaults.get("idleTimeoutSeconds")
    entry: dict[str, Any] = next(
        (agent for agent in document["agents"] if agent["role"] == "welcome"), {}
    )
    return Facts(
        *identity,
        agent=entry.get("name") or "",
        voice=names.get(voice, voice),
        idle=seconds(idle) if idle else "",
        agents=tuple((agent["agentId"], agent["name"]) for agent in document["agents"]),
        tools=tuple((tool["toolId"], tool["name"]) for tool in document["tools"]),
        assigned=assigned_tools(document),
    )


def voice_groups(cards: list[dict[str, Any]]) -> list[VoiceGroup]:
    groups: dict[str, list[Voice]] = {}
    for card in cards:
        groups.setdefault(card["language"], []).append(
            Voice(
                id=card["id"], name=card["name"], details=card["details"], default=card["default"]
            )
        )
    return [VoiceGroup(language=language, voices=voices) for language, voices in groups.items()]


# The place around the revision button, for the focus while the button or Retry can't have it.
CHOICE: Final = "test-revision"

# Radix opens a list on this key; a click opens it only after a pointer press.
REOPEN = """(() => {
    const list = document.getElementById("test-revision-choice");
    if (document.activeElement === list)
        list.dispatchEvent(new KeyboardEvent("keydown", {key: "Enter", bubbles: true}));
})()"""


@dataclass(frozen=True, slots=True)
class LabServices:
    guard: ReflexEventGuard = field(repr=False)
    test_role: str | None
    read_active: Callable[[], Awaitable[tuple[dict[str, Any], str] | None]] = field(repr=False)
    read_revision: Callable[[str], Awaitable[dict[str, Any] | None]] = field(repr=False)
    list_revisions: Callable[..., Awaitable[list[dict[str, Any]]]] = field(repr=False)
    validator: ConfigurationValidator = field(repr=False)
    fetch_status: Callable[[], Awaitable[dict[str, Any]]] | None = field(default=None, repr=False)
    # Only a host with drafts has them.
    copies: DraftCopies | None = field(default=None, repr=False)

    def editor(self, sid: str, token: str) -> bool:
        """Whether the signed-in tester is also an editor; refuses anyone who may not test."""
        session = require_tester(self.guard, sid, token, test_role=self.test_role)
        return self.guard.identity.policy.manager_role in session.principal.roles

    async def _status(self) -> dict[str, Any] | None:
        if self.fetch_status is None:
            return None
        try:
            async with asyncio.timeout(READ_SECONDS):
                return await self.fetch_status()
        except Exception:
            return None

    async def _active(self) -> dict[str, Any] | None:
        try:
            async with asyncio.timeout(READ_SECONDS):
                publication = await self.read_active()
        except Exception:
            return None
        return publication[0] if publication is not None else None

    async def _revision(self, revision_id: str) -> dict[str, Any] | None:
        if not revision_id:
            return None
        try:
            async with asyncio.timeout(READ_SECONDS):
                return await self.read_revision(revision_id)
        except Exception:
            return None

    async def _earlier(self, active: dict[str, Any], limit: int) -> list[dict[str, Any]] | None:
        try:
            async with asyncio.timeout(READ_SECONDS):
                return await self.list_revisions(
                    before=active["revisionNumber"], limit=limit, exclude=active["id"]
                )
        except Exception:
            return None

    async def _draft(
        self, sid: str, token: str, run: str
    ) -> tuple[DraftView | None, StoredCopy | None, bool]:
        """The editor's own draft, the copy of it that the test uses, and whether reading failed."""
        if self.copies is None or not isinstance(self.guard, DraftEventGuard):
            return None, None, False
        try:
            async with asyncio.timeout(READ_SECONDS):
                session = self.guard.draft_scope(sid, token).session_digest
                return await self.copies.own(session), await self.copies.mine(session, run), False
        except Exception:
            return None, None, True

    async def _tested_draft(
        self, draft: DraftView | None, live: dict[str, Any] | None, unread: bool
    ) -> tuple[dict[str, Any] | None, Tested]:
        if draft is None:
            return (None, Tested(unreadable=True)) if unread else (live, Tested())
        try:
            tested = await asyncio.to_thread(tested_draft, draft, self.validator)
        except Exception:
            return None, Tested(unreadable=True)
        return draft.graph | {"id": "", "revisionNumber": 0}, tested

    async def _tested(
        self, revision: dict[str, Any] | None, active: dict[str, Any] | None
    ) -> tuple[dict[str, Any] | None, Tested]:
        """The picked revision if it can be read, and what the page says before a test on it."""
        try:
            if revision is None or active is None:
                raise LookupError("revision_not_readable")
            revision = verified_revision(revision)
            limited = limited_tools(revision, active)
            await asyncio.to_thread(tested_graph, revision, active, self.validator)
        except ConfigurationRejected as error:
            return revision, Tested(rejected=True, issues=sentences(error.issues, revision))
        except Exception:
            return None, Tested(unreadable=True)
        return revision, Tested(limited=limited)

    async def view(
        self,
        sid: str,
        token: str,
        revision_id: str = "",
        *,
        picked: str = "",
        count: int = PAGE_SIZE,
        language: str = "",
        run_language: str = "",
        spoken: bool = False,
    ) -> LabView:
        """The page's facts: `language` is for the next test, `run_language` for `revision_id`.

        `spoken` says that a voice test runs, whose voice the page then names.
        """
        editor = self.editor(sid, token)
        copied = COPY.fullmatch(revision_id) is not None
        live, run, status, chosen = await asyncio.gather(
            self._active(),
            self._revision("" if copied else revision_id),
            self._status(),
            self._revision("" if picked == DRAFT else picked),
        )
        draft, source, unread = (
            await self._draft(sid, token, revision_id) if editor else (None, None, False)
        )
        if source is not None:
            run = source.revision
        earlier = await self._earlier(live, count + 1) if live is not None else None
        # What the next test runs on: the picked revision, and never live in its place.
        if picked == DRAFT:
            active, tested = await self._tested_draft(draft, live, unread)
        else:
            active, tested = await self._tested(chosen, live) if picked else (live, Tested())
        # Read the role again: it can change while the reads are under way.
        if editor and not self.editor(sid, token):
            return await self.view(
                sid,
                token,
                revision_id,
                picked=picked,
                count=count,
                language=language,
                run_language=run_language,
                spoken=spoken,
            )
        # Without its language in the catalog, the next test starts in the version's own one.
        offered = {voice["language"] for voice in (status or {}).get("supportedVoices", [])}
        if language not in offered:
            language = ""
        own_voice, voices = "", None
        if status is not None:
            catalog = status["supportedVoices"]
            if editor and active is not None:
                own_voice = published_voice(active, status, run_language if spoken else language)
                if own_voice not in {voice["id"] for voice in catalog}:
                    own_voice = ""
            voices = voice_groups(voice_cards(catalog, own_voice, ()))
        return LabView(
            editor,
            live is not None,
            revision_facts(active, status, editor=editor, language=language)
            if active is not None
            else Facts(),
            revision_facts(run, status, editor=editor, language=run_language)
            if run is not None
            else None,
            voices,
            own_voice,
            revision_rows(live, earlier[:count], editor=editor)
            if live is not None and earlier is not None
            else None,
            earlier is not None and len(earlier) > count,
            tested if editor else tested._replace(issues=[]),
            draft_row(draft) if draft is not None else None,
            (draft.item_tag or "") if draft is not None else "",
            unread,
            source.source if source is not None else "",
        )


class TestSessionState(TestConsoleState):
    voices: list[VoiceGroup] = []
    own_voice: str = ""
    # The voice the person picked, or nothing for the voice of the published revision.
    picked: str = ""
    voice_problem: str = "Reading the voices…"
    # The list no longer has the picked voice, so the choice was dropped.
    voice_gone: bool = False
    # The expected language picked for voice tests, or nothing for that of the revision.
    language: str = ""
    language_gone: bool = False
    restart_open: bool = False
    # Counts confirmed restarts; the page's script stops the session once for each.
    restarts: int = 0
    # Counts copies, so that a repeated one is confirmed again.
    copies: int = 0
    copy_message: str = ""
    revisions: list[RevisionRow] = []
    more_revisions: bool = False
    # The last read of the list failed. Rows from an earlier one stay, but none can be picked.
    unlisted: bool = False
    # The revision the person picked, or nothing for whichever is live when a test starts.
    tested: str = ""
    tested_name: str = ""
    # What the page says before a test on the picked revision.
    revision_problem: str = ""
    revision_issues: list[str] = []
    limited_tools: str = ""
    revision_notes: list[str] = []
    # Why the choice went from the draft back to live.
    draft_gone: str = ""
    # The name of the revision that the open restart question is about, or nothing for a voice.
    restart_revision: str = ""
    _live: str = ""
    _count: int = PAGE_SIZE
    # The list closes on "Show more", so the page opens it again with the longer list.
    _reopen: bool = False
    _pending: str = ""
    _next: Facts = Facts()
    # The facts of the running or ended test, and the voice picked for it.
    _run: Facts | None = None
    _run_session: str = ""
    _run_voice: str = ""
    # The version of the draft now, and the one that the test was frozen from.
    _draft_tag: str = ""
    _run_source: str = ""
    _editor: bool = False
    _reads: int = 0

    def _lab(self) -> LabServices:
        api = RegistrationContext.ensure_context().app.api_transformer
        services = getattr(getattr(api, "state", None), "lab_services", None)
        if not isinstance(api, FastAPI) or not isinstance(services, LabServices):
            raise RuntimeError("test_lab_unavailable")
        return services

    def _role(self) -> bool:
        session = self.router.session
        return self._lab().editor(session.session_id, session.client_token)

    def _find(self, voice: str) -> Voice | None:
        return next(
            (item for group in self.voices for item in group["voices"] if item["id"] == voice), None
        )

    @rx.var
    def choice(self) -> str:
        """The picked voice as the next test uses it: not while the list can't be read, because
        the service can't check a voice then and would refuse the test."""
        return self.picked if self._find(self.picked) else ""

    def _shown(self) -> str:
        # A session that began while the list couldn't be read keeps the published voice.
        if self._spoken():
            return self.metadata.get("voice") or ""
        return self.choice

    @rx.var
    def voice_value(self) -> str:
        return self._shown() or self.own_voice or PUBLISHED

    @rx.var
    def voice_name(self) -> str:
        voice = self._find(self._shown() or self.own_voice)
        return voice["name"] if voice else "Published voice"

    @rx.var
    def voice_disabled(self) -> str:
        """Why the voice can't be changed now, or nothing."""
        if self.status in {"permission", "starting"}:
            return "The session is starting. Change the voice when it is live."
        if self.status in {"stopping", "cleanup_pending"}:
            return "The session is stopping. Change the voice when it has ended."
        return self.voice_problem

    @rx.var
    def voice_note(self) -> str:
        gone = "The chosen voice is no longer available. Tests use the published voice."
        return self.voice_disabled or (gone if self.voice_gone else "")

    @rx.var
    def languages(self) -> list[str]:
        return [group["language"] for group in self.voices]

    @rx.var
    def language_choice(self) -> str:
        """The picked language as the next voice test uses it, like `choice` for the voice."""
        return self.language if self.language in self.languages else ""

    def _spoken(self) -> bool:
        return self.mode == "speech" and self.status in {"starting", "ready"}

    def _language(self) -> str:
        """The picked language of the running voice test, or of the next one."""
        return (self.metadata.get("language") or "") if self._spoken() else self.language_choice

    @rx.var
    def language_value(self) -> str:
        return self._language() or PUBLISHED

    @rx.var
    def language_name(self) -> str:
        return self._language() or "Published language"

    @rx.var
    def language_disabled(self) -> str:
        """Why the language can't be changed now, or nothing."""
        if self.status in {"permission", "starting", "stopping", "cleanup_pending"} or (
            self._spoken()
        ):
            return "End the session to choose a language for the next test."
        if not self.voices:
            return "Languages can't be read. Tests use the published language."
        return ""

    @rx.var
    def language_note(self) -> str:
        # The voice next to it already says why while a session starts or stops. A second note for
        # that moment would move the composer under a double click on Send.
        if self.status in {"permission", "starting", "stopping", "cleanup_pending"}:
            return ""
        gone = "The chosen language is no longer available. Tests use the published language."
        return self.language_disabled or (gone if self.language_gone else "")

    def _running(self) -> str:
        """The revision of a running session, which a newer publication or choice can't change."""
        running = (self.metadata.get("revisionId") or "") if self.status == "ready" else ""
        return DRAFT if COPY.fullmatch(running) else running

    @rx.var
    def draft_running(self) -> bool:
        return self._running() == DRAFT

    @rx.var
    def revision_value(self) -> str:
        return self._running() or self.tested or self._live

    @rx.var
    def revision_name(self) -> str:
        running = self._running()
        if running:
            name = MY_DRAFT if running == DRAFT else f"R{self.metadata['revisionNumber']}"
        else:
            name = self.tested_name or next(
                (row["name"] for row in self.revisions if row["live"]), ""
            )
        live = (running or self.tested or self._live) == self._live
        return " · ".join(filter(None, (name, "Live" if live else "")))

    @rx.var
    def revision_disabled(self) -> str:
        """Why the revision can't be changed now, or nothing."""
        if self.status in {"permission", "starting"}:
            return "The session is starting. Change the revision when it is live."
        if self.status in {"stopping", "cleanup_pending"}:
            return "The session is stopping. Change the revision when it has ended."
        if self.unlisted:
            return f"Revisions can't be read. Tests use {self.tested_name or 'the live revision'}."
        return "" if self.revisions else "Reading the revisions…"

    @rx.var
    def facts(self) -> SessionFacts:
        """The running or ended test; before one, what the next one will use."""
        revision_id = self.metadata.get("revisionId") or ""
        unknown = "Not available"
        if revision_id:
            own = self._run or Facts()
            revision = revision_label(revision_id, self.metadata["revisionNumber"])
            picked = self._run_voice
            kept = VOICE_KEPT if self.mode == "speech" else TEXT_KEPT
        else:
            own, picked = self._next, self.choice
            revision_id, revision = own.revision_id, own.revision or "Nothing published"
            kept = f"Text: {TEXT_KEPT} Voice: {VOICE_KEPT}"
        voice = self._find(picked)
        return SessionFacts(
            revision=revision,
            revision_id=revision_id,
            earlier=revision_id not in {"", self._live} and revision != MY_DRAFT,
            changed=self._run_source not in {"", self._draft_tag},
            conversation_id=self.metadata.get("conversationId") or "",
            agent=own.agent or ("Agent" if revision_id else unknown),
            voice=(voice["name"] if voice else picked)
            or own.voice
            or (unknown if self._editor or not revision_id else "Published voice"),
            test_only=picked != "",
            idle=own.idle or (unknown if self._editor else ""),
            retention=kept,
        )

    @rx.var
    def names(self) -> AgentNames:
        """Agent and tool names for the conversation, only for a test of that revision."""
        own = self._run or self._next
        return AgentNames(
            revisionId=own.revision_id, agents=dict(own.agents), tools=dict(own.tools)
        )

    def _apply(self, view: LabView) -> None:
        if self._editor != view.editor:
            self._run, self._run_source = None, ""
            if not view.editor:
                self.revisions = [row | {"title": ""} for row in self.revisions]
        # A failed read keeps the list and the choice, because a test never falls back to live.
        self.unlisted = view.revisions is None
        drafts = [view.draft] if view.draft is not None else []
        if view.draft_unread:
            drafts = [row for row in self.revisions if row["id"] == DRAFT]
        else:
            self._draft_tag = view.draft_tag
        if view.revisions is not None:
            self.revisions, self.more_revisions = view.revisions, view.more
            self._live = view.revisions[0]["id"]
        self.revisions = drafts + [row for row in self.revisions if row["id"] != DRAFT]
        self._run_source = view.run_source or self._run_source
        if self.tested == DRAFT and not drafts and not view.draft_unread:
            self.tested = self.tested_name = ""
            self.draft_gone = DRAFT_GONE if view.editor else NO_DRAFTS
        name = self.tested_name
        self.revision_problem = (
            unreadable(name)
            if view.tested.unreadable
            else (DRAFT_REJECTED if self.tested == DRAFT else REJECTED.format(name))
            if view.tested.rejected
            else ""
        )
        self.revision_issues = view.tested.issues
        self.limited_tools = limited_sentence(view.tested.limited)
        self.revision_notes = view.tested.notes
        self._editor = view.editor
        self._next = view.next
        # A revision never changes, so a failed read keeps what an earlier one found.
        self._run = view.run or self._run
        self.voices = view.voices or []
        self.own_voice = view.own_voice
        if self.picked and self.voices and self._find(self.picked) is None:
            self.picked, self.voice_gone = "", True
        if self.language and self.voices and self.language not in self.languages:
            self.language, self.language_gone = "", True
        if not view.published:
            self.voice_problem = "No published revision could be read."
        elif not self.voices:
            self.voice_problem = "Voices can't be read. Tests use the published voice."
        else:
            self.voice_problem = ""

    def _clear(self) -> None:
        self.restart_open = self.voice_gone = self.language_gone = False
        self._pending = self.picked = self.language = ""
        self._choose("")
        self.revisions, self.more_revisions, self._live = [], False, ""
        self.draft_gone = self._draft_tag = self._run_source = ""
        self._apply(LabView(editor=False))

    def _choose(self, revision: str) -> None:
        """Take a revision, or live, for the next test; the caller reads its facts again."""
        self.tested = revision
        self.tested_name = next(
            (row["name"] for row in self.revisions if row["id"] == revision), ""
        )
        self.revision_problem = self.limited_tools = self.draft_gone = ""
        self.revision_issues, self.revision_notes = [], []
        label = MY_DRAFT if revision == DRAFT else f"Revision {self.tested_name[1:]}"
        self._next = Facts("" if revision == DRAFT else revision, label) if revision else Facts()

    @rx.event
    def enter(self) -> EventSpec:
        self.picked = self._pending = self._run_session = self._run_voice = self.language = ""
        self.restart_open = self.voice_gone = self.language_gone = False
        self._run, self._run_source = None, ""
        self._count = PAGE_SIZE
        self._choose("")
        return cast(EventSpec, TestSessionState.load())

    # In the background, so that a slow read cannot hold up the controls of a test.
    @rx.event(background=True)
    async def load(self) -> EventSpec | None:
        async with self:
            self._reads += 1
            read = self._reads
            session = self.router.session
            revision = self.metadata.get("revisionId") or ""
            picked, count = self.tested, self._count
            # A failed read hides the picked language, but this one may bring the list back.
            language, spoken = self.language, self._spoken()
            run_language = self.metadata.get("language") or ""
        try:
            view = await self._lab().view(
                session.session_id,
                session.client_token,
                revision,
                picked=picked,
                count=count,
                language=language,
                run_language=run_language,
                spoken=spoken,
            )
        except Exception:
            view = None
        async with self:
            if read != self._reads:
                return None
            if view is None:
                self._clear()
            else:
                self._apply(view)
            reopen, self._reopen = self._reopen, False
            unlisted = self.unlisted
        if not reopen:
            return None
        # The disabled button can't keep the focus.
        return rx.set_focus(CHOICE) if unlisted else rx.call_script(REOPEN)

    @rx.event
    def follow(self) -> EventSpec | None:
        """After each change of the test: read again when its end or a changed role asks for it."""
        try:
            editor = self._role()
        except Exception:
            self._clear()
            return None
        if self.status != "ready":
            self.restart_open = False
        test = self.metadata.get("sessionId") or ""
        started = test not in {"", self._run_session}
        if started:
            self._run_session, self._run, self._run_source = test, None, ""
            self._run_voice = (
                self.metadata.get("voice") or "" if self.mode == "speech" else self.choice
            )
        if started or self.status == "ended" or editor != self._editor:
            return cast(EventSpec, TestSessionState.load())
        return None

    @rx.event
    def pick(self, value: str) -> EventSpec | None:
        try:
            editor = self._role()
        except Exception:
            self._clear()
            return None
        if editor != self._editor:
            return cast(EventSpec, TestSessionState.load())
        voice = "" if value in {PUBLISHED, self.own_voice} else value
        if self.voice_disabled or (voice and self._find(voice) is None):
            return None
        if self.status == "ready" and self.mode == "speech":
            if voice != (self.metadata.get("voice") or ""):
                self._pending, self.restart_revision = voice, ""
                self.restart_open = True
                return None
        self.picked, self.voice_gone = voice, False
        if self.status == "ready":
            self._run_voice = voice
        return None

    @rx.event
    def pick_language(self, value: str) -> EventSpec | None:
        try:
            self._role()
        except Exception:
            self._clear()
            return None
        language = "" if value == PUBLISHED else value
        if self.language_disabled or (language and language not in self.languages):
            return None
        self.language, self.language_gone = language, False
        # The voice of the revision depends on the language.
        return cast(EventSpec, TestSessionState.load())

    @rx.event
    def pick_revision(self, value: str) -> EventSpec | None:
        try:
            self._role()
        except Exception:
            self._clear()
            return None
        if value == MORE:
            self._count += PAGE_SIZE
            self._reopen = True
            return cast(EventSpec, TestSessionState.load())
        row = next((row for row in self.revisions if row["id"] == value), None)
        if self.revision_disabled or row is None:
            return None
        revision, running = "" if value == self._live else value, self._running()
        if running and value != running:
            self._pending, self.restart_revision = revision, row["name"]
            self.restart_open = True
            return None
        if revision == self.tested:
            return None
        self._choose(revision)
        return cast(EventSpec, TestSessionState.load())

    @rx.event
    def confirm_restart(self) -> EventSpec | None:
        if not self.restart_open:
            return None
        self.restart_open = False
        self.restarts += 1
        if self.restart_revision:
            self._choose(self._pending)
            return cast(EventSpec, TestSessionState.load())
        self.picked, self.voice_gone = self._pending, False
        return None

    @rx.event
    def cancel_restart(self) -> None:
        self.restart_open = False

    @rx.event
    def copied(self, name: str) -> None:
        self.copy_message = {
            "revision": "Revision id copied",
            "conversation": "Conversation id copied",
        }.get(name, "Couldn't copy. Select the id and copy it.")
        self.copies += 1
