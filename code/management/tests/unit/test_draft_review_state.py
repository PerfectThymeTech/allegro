"""The Releases page's draft review: what it asks the server for and what it then shows."""

import asyncio
from types import SimpleNamespace

import httpx
import pytest

MINE = {
    "id": "a" * 32,
    "mine": True,
    "author": "Ada Example",
    "items": 2,
    "savedAt": "2026-12-26T08:00:00Z",
}
THEIRS = MINE | {"id": "c" * 32, "mine": False, "author": "Grace Example", "items": 1}
VIEW = {"version": "v" * 32, "operation": "synthetic-operation", "liveEtag": '"etag-one"'}
DETAIL = f"/draft/v1/drafts/{MINE['id']}"
CHECK = f"/draft/v1/review?draftId={MINE['id']}&version={VIEW['version']}"
EARLIER = {"id": "revision-earlier", "number": 2, "live": False}
LIVE = {"id": "revision-live", "number": 3, "live": True}


def change(key: str, *, overlap: bool = False) -> dict:
    return {
        "key": key,
        "kind": "Agent",
        "title": key,
        "summary": "Changed",
        "added": 1,
        "removed": 0,
        "lines": [{"kind": "added", "old": None, "new": 1, "text": f"Line of {key}"}],
        "overlap": overlap,
    }


def opened(*keys: str, **values) -> dict:
    return {
        "state": "open",
        "draft": MINE,
        "base": 3,
        "live": 3,
        "outdated": False,
        "changes": [change(key) for key in keys],
        "overlapUnavailable": False,
        "history": [{"action": "Saved", "at": "2026-12-26T08:00:00Z"}],
        "more": False,
    } | values


async def drain(events) -> list:
    return [update async for update in events]


class Page:
    """The state with the page's other states replaced and a scripted server."""

    def __init__(self, monkeypatch, *, host: bool = True) -> None:
        from management_app.state import drafts
        from management_app.state.configuration_editor import ConfigurationEditorState
        from management_app.state.draft_review import DraftReviewState
        from management_app.state.drafts import DraftState
        from management_app.state.release_approval import ReleaseApprovalState
        from management_app.state.release_card import ReleaseCardState
        from management_app.state.releases import ReleasesState
        from management_app.state.settings import SettingsState
        from management_app.state.version_transfer import VersionTransferState

        self.answers = {
            "/draft/v1/drafts": {"drafts": [MINE]},
            "/draft/v1": VIEW | {"changes": [{}]},
        }
        self.requests: list[tuple[str, str]] = []
        self.commands: list[dict] = []
        self.sent: list[dict] = []
        self.put: tuple | Exception = (200, {})
        self.authorize = lambda sid, token: None
        self.during = lambda path: None

        async def request(sid, token, method, *, path, graph=None, etag=None, headers=None):
            self.requests.append((method, path))
            if method == "PUT":
                self.commands.append(graph)
                self.sent.append({"etag": etag, "headers": headers})
                if isinstance(self.put, Exception):
                    raise self.put
                status, body, *extra = self.put
                return httpx.Response(
                    status,
                    json=body,
                    headers=extra[0] if extra else {},
                    request=httpx.Request(method, "http://t"),
                )
            self.during(path)
            body = self.answers.get(path, 503)
            # A number is the status of a refusal.
            refused = isinstance(body, int)
            return httpx.Response(
                body if refused else 200,
                json={} if refused else body,
                request=httpx.Request(method, "http://t"),
            )

        services = SimpleNamespace(
            request=request,
            guard=SimpleNamespace(authorize=lambda sid, token: self.authorize(sid, token)),
        )
        monkeypatch.setattr(drafts, "personal_drafts", lambda services: host)
        self.studio = SimpleNamespace(dirty=False, busy=False)
        self.settings = SimpleNamespace(dirty=False, busy=False, _services=lambda: services)
        self.releases = ReleasesState(_reflex_internal_init=True)
        self.releases.selected, self.releases.comparing = "revision-live", True
        self.releases.revisions = [LIVE, EARLIER]
        states = {
            ConfigurationEditorState: self.studio,
            SettingsState: self.settings,
            ReleasesState: self.releases,
        }

        async def get_state(state, owner):
            return states[owner]

        for owner in (
            DraftState,
            DraftReviewState,
            ReleaseCardState,
            ReleaseApprovalState,
            VersionTransferState,
        ):
            monkeypatch.setattr(owner, "get_state", get_state)
            states[owner] = owner(_reflex_internal_init=True)
        self.drafts, self.state = states[DraftState], states[DraftReviewState]
        self.card = states[ReleaseCardState]
        self.approval = states[ReleaseApprovalState]
        self.transfer = states[VersionTransferState]

    def open(self, *keys: str, **values) -> None:
        self.answers[DETAIL] = opened(*keys, **values)
        asyncio.run(drain(self.state.load()))
        asyncio.run(drain(self.state.open(MINE["id"])))

    def discard(self, target: str) -> list:
        return asyncio.run(drain(self.state.discard(target)))

    def at(self, revision: dict) -> None:
        """The page as it opens, with a revision selected."""
        asyncio.run(drain(self.state.load()))
        self.releases.select(revision["id"])

    def load(self, revision: dict = EARLIER) -> list:
        return asyncio.run(drain(self.state.ask_load(revision["id"])))

    def replace(self) -> list:
        return asyncio.run(drain(self.state.confirm_load()))


@pytest.fixture
def review(monkeypatch):
    return Page(monkeypatch)


def test_opening_a_draft_shows_its_changes_and_leaves_the_revision(review):
    review.answers[DETAIL] = opened("agents:one", "agents:two", outdated=True, live=4)
    asyncio.run(drain(review.state.load()))
    # Live stays selected until the user picks the draft.
    assert review.releases.selected == "revision-live" and not review.state.selected
    asyncio.run(drain(review.state.open(MINE["id"])))
    assert review.releases.selected == "" and not review.releases.comparing
    assert [row["key"] for row in review.state.changes] == ["agents:one", "agents:two"]
    # Only the selected change's lines go to the browser.
    assert "lines" not in review.state.changes[0]
    assert review.state.lines[0]["text"] == "Line of agents:one"
    review.state.select_change("agents:two")
    assert review.state.lines[0]["text"] == "Line of agents:two"
    assert "R3" in review.state.moved and "R4" in review.state.moved


def test_an_empty_draft_list_finishes_loading_without_changing_revisions(review):
    review.answers["/draft/v1/drafts"] = {"drafts": []}

    async def load():
        updates = review.state.load()
        await anext(updates)
        assert review.state.list_loading and review.requests == []
        await drain(updates)

    asyncio.run(load())
    assert not review.state.list_loading and not review.state.error
    assert review.state.rows == []
    assert review.releases.selected == LIVE["id"] and review.releases.revisions == [LIVE, EARLIER]


def test_a_late_answer_never_replaces_the_current_selection(review):
    def closes(path: str) -> None:
        if path == DETAIL:
            review.state.selected = "b" * 32

    review.during = closes
    review.open("agents:one")
    assert review.state.changes == [] and review.state.draft == {} and review.state.ended == ""


@pytest.mark.parametrize("outcome", ["published", "discarded", "gone"])
def test_an_ended_draft_says_so_and_shows_no_content(review, outcome):
    review.open("agents:one")
    review.answers |= {DETAIL: {"state": outcome}, "/draft/v1/drafts": {"drafts": []}}
    asyncio.run(drain(review.state.refresh()))
    assert outcome in review.state.ended or outcome == "gone"
    assert review.state.ended and review.state.rows == []
    # The page hides the draft's content and actions by this value.
    assert review.state.live == ""
    assert review.state.draft == {} and review.state.changes == [] and review.state.lines == []


def test_publishing_updates_which_revision_the_list_calls_live(review):
    review.open("agents:one")
    published = [LIVE | {"id": "revision-new", "number": 4}, LIVE | {"live": False}, EARLIER]
    review.answers |= {
        DETAIL: {"state": "published"},
        "/draft/v1/drafts": {"drafts": []},
        "/v2/revisions": {"revisions": published, "next": None},
    }
    asyncio.run(drain(review.state.refresh()))
    assert review.releases.revisions == published
    assert review.state.ended and review.releases.selected == ""


def test_a_publication_elsewhere_keeps_load_working_for_the_open_revision_off_the_first_page(
    review,
):
    first_page = [
        {"id": f"revision-{number}", "number": number, "live": number == 23}
        for number in range(23, 3, -1)
    ]
    review.releases.revisions = [*first_page, LIVE | {"live": False}, EARLIER]
    review.at(EARLIER)
    published = {"id": "revision-24", "number": 24, "live": True}
    first_page = [published, first_page[0] | {"live": False}, *first_page[1:-1]]
    review.answers |= {
        "/draft/v1/drafts": {"drafts": []},
        "/draft/v1": VIEW | {"changes": []},
        "/v2/revisions": {"revisions": first_page, "next": 5},
    }

    asyncio.run(drain(review.state.refresh()))
    assert review.releases.revisions == first_page
    assert review.releases.selected == EARLIER["id"] and review.releases.revision == EARLIER

    review.answers |= {"/draft/v1/drafts": {"drafts": [MINE]}, DETAIL: opened("agents:one")}
    review.load()

    assert review.commands == [load_command(replace=False)]
    assert review.state.selected == MINE["id"]
    assert review.state.status == "R2 loaded into your draft. Live is unchanged."


def test_show_more_keeps_distinct_entries_with_identical_display_values(review):
    entries = opened()["history"] * 21
    review.open(history=entries[:20], more=True)
    review.answers[f"{DETAIL}?history=40"] = opened(history=entries)

    asyncio.run(drain(review.state.show_more()))

    assert len(review.state.history) == 21
    assert review.state.history == entries and not review.state.more


def test_show_more_reads_the_newest_entries_again_after_twenty_new_actions(review):
    entries = [
        {"action": "Saved", "at": f"2026-12-26T08:{minute:02d}:00Z"}
        for minute in reversed(range(60))
    ]
    review.open(history=entries[:20], more=True)
    review.answers[f"{DETAIL}?history=40"] = opened(history=entries[:40], more=True)
    asyncio.run(drain(review.state.show_more()))
    assert review.state.history == entries[:40] and review.state.more

    entries = [
        {"action": "Saved", "at": f"2026-12-26T09:{minute:02d}:00Z"}
        for minute in reversed(range(20))
    ] + entries
    review.answers[f"{DETAIL}?history=60"] = opened(history=entries[:60], more=True)
    asyncio.run(drain(review.state.show_more()))
    assert review.state.history == entries[:60] and review.state.more

    review.answers[f"{DETAIL}?history=80"] = opened(history=entries)
    asyncio.run(drain(review.state.show_more()))
    assert review.state.history == entries and not review.state.more


def test_failed_drafts_offer_a_retry_that_keeps_the_open_draft(review):
    review.open("agents:one")
    good = dict(review.answers)
    review.answers.clear()
    asyncio.run(drain(review.state.refresh()))
    assert review.state.error and review.state.detail_error and review.state.draft == {}
    review.answers |= good
    asyncio.run(drain(review.state.refresh()))
    assert not review.state.error and not review.state.detail_error
    assert review.state.draft["id"] == MINE["id"]


def test_discard_sends_the_version_that_was_on_screen(review):
    review.open("agents:one", "agents:two")
    review.answers["/draft/v1"] = VIEW | {"version": "w" * 32, "changes": [{}]}
    review.answers[DETAIL] = opened("agents:two")
    review.discard("agents:one")
    assert review.commands == [
        VIEW | {"action": "discard", "target": "agents:one", "confirm": "agents:one"}
    ]
    assert [row["key"] for row in review.state.changes] == ["agents:two"]
    assert review.state.status == "Change discarded."


def test_a_stale_discard_changes_nothing_and_shows_the_current_draft(review):
    review.open("agents:one")
    review.put = (409, {"code": "configuration_conflict"})
    review.answers[DETAIL] = opened("agents:one", "agents:two")
    review.discard("all")
    assert "Nothing was discarded" in review.state.status
    assert len(review.state.changes) == 2


@pytest.mark.parametrize(
    ("target", "before", "index", "name"),
    [
        # Discarding an added agent moves the later ones up; a removed one returns at the end.
        ("agent-welcome", None, 3, "agent-beta"),
        ("agent-gone", {"agentId": "agent-gone", "name": "Billing"}, 5, "Billing"),
        ("agent-alpha", {"agentId": "agent-alpha", "name": "Old name"}, 3, "Old name"),
    ],
)
def test_a_discard_refused_by_validation_names_the_item_and_keeps_the_draft(
    review, configuration_graph, target, before, index, name
):
    key = f"Agent:agents:{target}"
    saved = {"graph": configuration_graph, "changes": [{"key": key, "before": before}]}
    review.answers["/draft/v1"] = VIEW | saved
    review.open(key, "agents:two")
    errors = [
        {"path": f"agents[{index}].communityId", "rule_id": "community_membership"},
        {"path": "communities[0].routingAgentId", "rule_id": "community_routing"},
    ]
    review.put = (422, {"errors": errors})

    review.discard(key)

    assert review.state.status == (
        "Nothing was discarded, because the draft wouldn't pass validation. "
        f'Agent "{name}" isn\'t in a community. Choose one for it. '
        'Community "alpha": the routing agent doesn\'t pass the checks. Correct it.'
    )
    assert review.state.selected == MINE["id"] and review.state.live == "R3"
    assert [row["key"] for row in review.state.changes] == [key, "agents:two"]
    assert review.releases.revisions == [LIVE, EARLIER]


def test_a_refused_discard_of_the_whole_draft_names_no_item_it_cannot_know(review):
    review.open("agents:one")
    errors = [{"path": "agents[1].prompt", "rule_id": "enabled_prompt"}]
    review.put = (422, {"errors": errors})
    review.discard("all")
    assert review.state.status.endswith(
        "An agent is on but has no prompt. Write one in Agent Studio."
    )


@pytest.mark.parametrize("target", ["all", "agents:one"])
def test_discarding_the_whole_draft_or_its_last_change_selects_live(review, target):
    review.open("agents:one")
    published = [LIVE | {"id": "revision-new", "number": 4}, LIVE | {"live": False}, EARLIER]
    review.answers |= {
        DETAIL: {"state": "discarded"},
        "/draft/v1/drafts": {"drafts": []},
        "/v2/revisions": {"revisions": published, "next": None},
    }
    review.discard(target)
    # A colleague may have published since the list was read.
    assert review.releases.selected == "revision-new"
    assert review.releases.revision["number"] == 4
    assert review.state.selected == review.state.ended == ""
    # The live revision's card says it, and no other card does.
    assert review.state.discarded == "revision-new" and review.state.status == ""


def test_after_a_discard_live_is_selected_only_once_the_list_was_read(review):
    review.open("agents:one")
    review.answers |= {DETAIL: {"state": "discarded"}, "/draft/v1/drafts": {"drafts": []}}
    review.discard("all")
    for _ in range(2):
        # The revision that the page still lists as live may be an old one.
        assert review.releases.selected == "" and review.state.discarded == ""
        assert "discarded" in review.state.ended and review.state.unread
        asyncio.run(drain(review.state.select_live()))
    published = [LIVE | {"id": "revision-new", "number": 4}, LIVE | {"live": False}, EARLIER]
    review.answers["/v2/revisions"] = {"revisions": published, "next": None}
    asyncio.run(drain(review.state.select_live()))
    assert review.releases.selected == review.state.discarded == "revision-new"
    assert review.state.ended == review.state.unread == ""
    # The draft was discarded once.
    assert len(review.commands) == 1


def test_unsaved_edits_stop_a_discard(review):
    review.open("agents:one")
    for editor in (review.studio, review.settings):
        editor.dirty = True
        review.discard("agents:one")
        assert "unsaved edits" in review.state.status and review.commands == []
        editor.dirty = False


def test_a_change_that_is_not_shown_is_not_discarded(review):
    review.open("agents:one")
    review.discard("agents:unknown")
    assert review.commands == []


def open_theirs(review, *keys: str, **values) -> None:
    review.answers["/draft/v1/drafts"] = {"drafts": [MINE, THEIRS]}
    review.answers[f"/draft/v1/drafts/{THEIRS['id']}"] = opened(*keys, draft=THEIRS, **values)
    asyncio.run(drain(review.state.load()))
    asyncio.run(drain(review.state.open(THEIRS["id"])))


def test_a_colleagues_draft_is_read_without_any_action(review):
    open_theirs(review, "agents:one")
    assert [row["name"] for row in review.state.rows] == ["My draft", "Grace Example"]
    assert [row["key"] for row in review.state.changes] == ["agents:one"]
    # The page shows actions by this value; the reader's own version was never asked for.
    assert not review.state.own and ("GET", "/draft/v1") not in review.requests
    # The reader may have a draft with the same item: neither draft is touched.
    review.discard("agents:one")
    review.discard("all")
    assert review.commands == []


def test_an_item_that_another_draft_changes_says_so_and_names_nobody(review):
    both = [change("agents:one"), change("agents:two", overlap=True)]
    review.open(changes=both)
    assert [row["summary"] for row in review.state.changes] == [
        "Changed",
        "Changed · A colleague's draft also changes this",
    ]
    assert review.state.overlap == ""
    open_theirs(review, changes=both)
    # The other draft may be the reader's own.
    assert review.state.changes[1]["summary"] == "Changed · Another draft also changes this"
    open_theirs(review, "agents:one", overlapUnavailable=True)
    assert "Couldn't check" in review.state.overlap


def test_a_draft_without_a_recorded_name_says_so(review):
    review.answers["/draft/v1/drafts"] = {"drafts": [THEIRS | {"author": ""}]}
    review.answers[f"/draft/v1/drafts/{THEIRS['id']}"] = opened(draft=THEIRS | {"author": ""})
    asyncio.run(drain(review.state.load()))
    asyncio.run(drain(review.state.open(THEIRS["id"])))
    assert review.state.rows[0]["name"] == "Author not recorded"
    assert review.state.draft["author"] == "Author not recorded"


def test_loading_opens_the_users_draft_and_never_a_colleagues(review):
    review.answers |= {
        "/draft/v1/drafts": {"drafts": [THEIRS]},
        "/draft/v1": VIEW | {"changes": []},
    }
    review.at(EARLIER)
    review.load()
    # Saved, but the list doesn't show it: a colleague's row is no stand-in.
    assert review.commands and "can't be shown" in review.state.refusal
    assert review.state.selected == ""


def load_command(*, replace: bool) -> dict:
    return VIEW | {"action": "load", "revision": EARLIER["id"], "replace": replace}


def test_loading_without_a_draft_opens_the_new_draft(review):
    review.answers |= {"/draft/v1/drafts": {"drafts": []}, "/draft/v1": VIEW | {"changes": []}}
    review.at(EARLIER)

    def saved(path: str) -> None:
        if review.commands:
            review.answers |= {"/draft/v1/drafts": {"drafts": [MINE]}, DETAIL: opened("agents:one")}

    review.during = saved
    review.load()
    assert review.commands == [load_command(replace=False)] and not review.state.asking
    assert review.state.selected == MINE["id"] and review.releases.selected == ""
    assert [row["key"] for row in review.state.changes] == ["agents:one"]
    assert review.state.status == "R2 loaded into your draft. Live is unchanged."


def test_an_existing_draft_is_replaced_only_after_confirming(review):
    review.answers[DETAIL] = opened("agents:one")
    review.at(EARLIER)
    review.load()
    assert review.state.asking and review.commands == []
    review.state.cancel_load(False)
    assert not review.state.asking
    # A late confirmation of the cancelled question does nothing.
    review.replace()
    assert review.commands == [] and review.releases.selected == EARLIER["id"]
    review.load()
    review.answers["/draft/v1"] = VIEW | {"version": "w" * 32, "changes": [{}]}
    review.replace()
    # The version from before the question, so a draft that changed meanwhile is kept.
    assert review.commands == [load_command(replace=True)] and not review.state.asking
    assert review.state.selected == MINE["id"]


REFUSED = {"path": "conversationSettings.voice", "code": "x", "rule_id": "conversation_voice"}
ADDITION = {"path": "agents[3].voiceAddition", "code": "x", "rule_id": "text_limit"}


@pytest.mark.parametrize(
    ("answer", "text"),
    [
        ((409, {}), "Nothing was loaded"),
        ((422, {"errors": [REFUSED]}), 'The setting "Voice" isn\'t available'),
        ((422, {"errors": [REFUSED | {"code": "revision_matches_live"}]}), "same content as live"),
        (
            (422, {"errors": [ADDITION | {"name": "Billing desk"}]}),
            'Agent "Billing desk": the voice addition is too long. Shorten it.',
        ),
        ((422, {"errors": [ADDITION]}), "An agent: the voice addition is too long."),
        ((422, {}), "couldn't be read"),
        ((503, {}), "Temporarily unavailable"),
        ((500, {}), "Outcome unknown"),
    ],
)
def test_a_refused_load_says_why_and_stays_on_the_revision(review, answer, text):
    review.at(EARLIER)
    review.load()
    review.put = answer
    review.replace()
    assert text in review.state.refusal and review.state.refused == EARLIER["id"]
    assert review.releases.selected == EARLIER["id"] and review.state.selected == ""
    assert not review.state.asking and not review.state.busy


def test_loading_needs_an_earlier_revision_saved_edits_and_a_readable_draft(review):
    review.at(LIVE)
    review.load(LIVE)
    review.load({"id": "revision-unknown"})
    assert ("GET", "/draft/v1") not in review.requests
    review.at(EARLIER)
    for editor in (review.studio, review.settings):
        editor.dirty = True
        review.load()
        assert "unsaved edits" in review.state.refusal and not review.state.asking
        editor.dirty = False
    del review.answers["/draft/v1"]
    review.load()
    assert "Nothing was loaded" in review.state.refusal and not review.state.asking
    assert review.commands == []


def test_events_without_the_draft_host_send_no_request(monkeypatch):
    review = Page(monkeypatch, host=False)
    asyncio.run(drain(review.state.load()))
    asyncio.run(drain(review.state.open(MINE["id"])))
    asyncio.run(drain(review.state.refresh()))
    asyncio.run(drain(review.state.show_more()))
    review.discard("all")
    review.load()
    review.replace()
    assert review.requests == []
    assert review.state.rows == [] and review.state.draft == {}
