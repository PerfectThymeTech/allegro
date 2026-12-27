"""The version that a session is replayed on: offered, confirmed and checked again."""

from typing import Final, TypedDict, cast

import reflex as rx
from reflex.event import EventSpec

from management_app.adapters.test_copies import COPY
from management_app.state.test_revision import (
    DRAFT,
    DRAFT_REJECTED,
    MORE,
    MY_DRAFT,
    PAGE_SIZE,
    REJECTED,
    RevisionRow,
    limited_sentence,
    unreadable,
)
from management_app.state.test_session import AgentNames, LabView, TestSessionState

NO_NAMES: Final = AgentNames(revisionId="", agents={}, tools={})


class Replay(TypedDict):
    """What the page's script needs to start one. It never contains words of a conversation."""

    kind: str
    version: str
    original: str
    name: str
    names: AgentNames


class TestReplayState(TestSessionState):
    asking: bool = False
    # "compare" for another version, or "text" for a voice session on its own one.
    kind: str = ""
    turns: int = 0
    offered: list[RevisionRow] = []
    more_offered: bool = False
    version: str = ""
    version_problem: str = ""
    version_issues: list[str] = []
    version_limits: str = ""
    version_notes: list[str] = []
    checking: bool = False
    replay: Replay = Replay(kind="", version="", original="", name="", names=NO_NAMES)
    # Counts confirmed replays; the page's script starts one for each.
    replays: int = 0
    _offer_count: int = PAGE_SIZE
    _checks: int = 0

    def _own(self) -> str:
        """The version of the session, or nothing if it was a draft that isn't the same now."""
        own = self.metadata.get("revisionId") or ""
        if COPY.fullmatch(own) is None:
            return own
        return DRAFT if self._run_source and self._run_source == self._draft_tag else ""

    @rx.var
    def blocked(self) -> dict[str, str]:
        """Why the server refuses each kind of replay, or nothing."""
        own = self._own()
        others = self.more_revisions or any(row["id"] != own for row in self.revisions)
        if self.unlisted:
            compare = "The versions can't be read right now."
        else:
            compare = "" if others else "There is no other version to compare with."
        if own:
            text = ""
        elif self._run_source:
            text = "My draft has changed or is gone since this session."
        else:
            text = "The version of this session can't be read right now."
        return {"compare": compare, "text": text}

    @rx.var
    def replaces_voice(self) -> bool:
        """Whether the replay stores words that the session itself doesn't keep."""
        return self.metadata.get("mode") == "speech"

    @rx.var
    def draft_kept(self) -> bool:
        """Whether a voice session on a draft can be replayed until that draft changes."""
        return self.replaces_voice and self._run_source != ""

    @rx.var
    def version_name(self) -> str:
        if self.version == DRAFT:
            return MY_DRAFT
        if self.kind == "text":
            return self._original()
        return next((row["name"] for row in self.offered if row["id"] == self.version), "")

    def _original(self) -> str:
        if COPY.fullmatch(self.metadata.get("revisionId") or ""):
            return MY_DRAFT if self._own() else f"{MY_DRAFT} (earlier)"
        return f"R{self.metadata.get('revisionNumber')}"

    def _pick(self, version: str) -> None:
        self.version = version
        self.version_problem = self.version_limits = ""
        self.version_issues, self.version_notes = [], []

    def _offer(self, view: LabView) -> None:
        """What a fresh read says about the versions and the chosen one."""
        self._run_source = view.run_source or self._run_source
        drafts = [view.draft] if view.draft is not None else []
        if view.draft_unread:
            drafts = [row for row in self.offered if row["id"] == DRAFT]
        else:
            self._draft_tag = view.draft_tag
        name, own = self.version_name or "This version", self._own()
        if view.revisions is not None:
            self.offered = [row for row in (*drafts, *view.revisions) if row["id"] != own]
            self.more_offered = view.more
        self._pick(self.version)
        if self.kind == "text" and self.version != own:
            self.version_problem = self.blocked["text"]
        elif self.kind == "compare" and all(row["id"] != self.version for row in self.offered):
            self.version_problem = f"{name} is no longer there. Choose another version."
        elif view.tested.unreadable:
            self.version_problem = unreadable(name)
        elif view.tested.rejected:
            self.version_problem = (
                DRAFT_REJECTED if self.version == DRAFT else REJECTED.format(name)
            )
        self.version_issues = view.tested.issues
        self.version_limits = limited_sentence(view.tested.limited)
        self.version_notes = view.tested.notes

    def _check(self) -> EventSpec:
        """Read the versions again. No replay can start until the answer is here."""
        self._checks += 1
        self.checking = True
        return cast(EventSpec, TestReplayState.check_version(False))

    @rx.event
    def ask_replay(self, kind: str, turns: int) -> EventSpec | None:
        try:
            self._role()
        except Exception:
            self._clear()
            return None
        if type(turns) is not int or turns < 1 or self.blocked.get(kind, kind):
            return None
        own = self._own()
        self.kind, self.turns, self._offer_count = kind, turns, self._count
        self.offered = [row for row in self.revisions if row["id"] != own]
        self.more_offered = self.more_revisions
        self._pick(own if kind == "text" else self.offered[0]["id"] if self.offered else "")
        self.asking = True
        return self._check()

    @rx.event
    def choose_version(self, version: str) -> EventSpec | None:
        if self.asking and version == MORE:
            return cast(EventSpec, TestReplayState.offer_more())
        if not self.asking or all(row["id"] != version for row in self.offered):
            return None
        self._pick(version)
        return self._check()

    @rx.event
    def offer_more(self) -> EventSpec:
        self._offer_count += PAGE_SIZE
        return self._check()

    @rx.event
    def close_replay(self, opened: bool) -> None:
        self.asking = opened and self.asking
        # A check that is still under way must not start a replay any more.
        self._checks += 1
        self.checking = False

    # In the background like the page's own read. It runs again for the confirmation, because
    # the version can have changed while the question was open.
    @rx.event(background=True)
    async def check_version(self, start: bool) -> None:
        async with self:
            if not self.asking or (start and self.checking):
                return
            self._checks += 1
            check, self.checking = self._checks, True
            session = self.router.session
            run = self.metadata.get("revisionId") or ""
            version, count = self.version, self._offer_count
        try:
            view = await self._lab().view(
                session.session_id, session.client_token, run, picked=version, count=count
            )
        except Exception:
            view = None
        async with self:
            if check != self._checks:
                return
            self.checking = False
            if view is None:
                self.asking = False
                self._clear()
                return
            self._offer(view)
            if not start or self.version_problem:
                return
            self.asking = False
            self.replay = Replay(
                kind=self.kind,
                version=version,
                original=self._original(),
                name=self.version_name,
                names=AgentNames(
                    revisionId=version,
                    agents=dict(view.next.agents),
                    tools=dict(view.next.tools),
                ),
            )
            self.replays += 1
