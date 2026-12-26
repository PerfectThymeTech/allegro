"""The Agent Studio toolbar adds items and fixes warnings through the existing editor actions."""

import asyncio
import copy
from types import SimpleNamespace

import pytest
import reflex as rx
from fastapi import HTTPException

from management_app.components import studio_menu
from management_app.components.studio_menu import StudioMenuState
from management_app.components.studio_warnings import (
    StudioCountState,
    StudioWarningState,
    affected,
    warnings,
)
from management_app.services.configuration_validation import DESCRIPTION_REQUIRED
from management_app.state import configuration_editor
from management_app.state.configuration_editor import ConfigurationEditorState
from management_app.state.editor_draft import EditorDraft

COMMUNITY = {"name": "Billing", "description": "Invoices", "entry": "Desk", "prompt": "Help"}


@pytest.fixture
def editor(monkeypatch):
    """The state of the toolbar with a loaded draft and an editor signed in."""
    context = SimpleNamespace(app=SimpleNamespace(api_transformer=None))
    monkeypatch.setattr(
        configuration_editor,
        "RegistrationContext",
        SimpleNamespace(ensure_context=lambda: context),
    )
    monkeypatch.setattr(ConfigurationEditorState, "_services", lambda self: None)

    def build(graph, *, community="", agent="", state=StudioMenuState):
        root = rx.State(_reflex_internal_init=True)
        value = root.get_substate(state.get_full_name().split("."))
        value._draft = EditorDraft.from_revision(graph, '"etag-one"')
        value.authorized = True
        value.selected_community_id, value.selected_agent_id = community, agent
        return value

    return build


def add(state, kind, data):
    StudioMenuState.open_add.fn(state, kind)
    assert state.adding == kind
    StudioMenuState.save_add.fn(state, data)


@pytest.mark.parametrize("kind", ["community", "agent", "handover", "connection", "routing"])
def test_each_add_changes_the_draft_and_selects_its_item(editor, graph_v2, kind):
    graph_v2["communities"][1]["routable"] = False
    graph_v2["relationships"], graph_v2["communityConnections"] = [], []
    agent = "agent-alpha" if kind in {"handover", "connection"} else ""
    state = editor(graph_v2, community="community-alpha", agent=agent)
    data = {
        "community": COMMUNITY,
        "agent": {"name": "Peer two", "prompt": "Help"},
        "handover": {"target": "agent-alpha-peer"},
        "connection": {"target": "community-beta"},
        "routing": {"target": "community-beta"},
    }[kind]
    add(state, kind, data)
    assert (state.adding, state.add_error, state.status) == ("", "", "Unsaved")
    graph, selected = state._draft.graph, (state.selected_community_id, state.selected_agent_id)
    if kind == "community":
        added = graph["communities"][-1]
        assert (added["name"], added["routingDescription"]) == ("Billing", "Invoices")
        assert selected == (added["communityId"], "")
    elif kind == "agent":
        assert graph["agents"][-1]["name"] == "Peer two"
        assert selected == ("community-alpha", graph["agents"][-1]["agentId"])
    elif kind == "handover":
        assert graph["relationships"][0]["targetAgentId"] == "agent-alpha-peer"
        assert selected == ("community-alpha", "agent-alpha")
    elif kind == "connection":
        assert graph["communityConnections"][0]["targetCommunityId"] == "community-beta"
        assert selected == ("community-alpha", "")
    else:
        assert graph["communities"][1]["routable"] is True
        assert selected == ("community-beta", "")


@pytest.mark.parametrize(
    "kind,data,message",
    [
        ("community", COMMUNITY | {"name": "Welcome"}, "Welcome is the name of a default"),
        ("handover", {"target": "agent-beta"}, "are in different communities"),
        ("connection", {"target": "default-goodbye"}, "are fixed"),
        ("connection", {"target": "community-beta"}, "already exists"),
        ("connection", {}, "unavailable"),
        ("routing", {"target": "community-gone"}, "not allowed"),
    ],
)
def test_a_refused_add_keeps_the_dialog_open_and_changes_nothing(
    editor, graph_v2, kind, data, message
):
    graph_v2["communities"][1]["routable"] = False
    graph_v2["relationships"] = []
    third = {**graph_v2["communities"][1], "communityId": "community-third", "name": "third"}
    graph_v2["communities"].append(third)
    state = editor(graph_v2, community="community-alpha", agent="agent-alpha")
    state.error = "Publishing failed"
    before = copy.deepcopy(state._draft.graph)
    add(state, kind, data)
    assert state.adding == kind and message in state.add_error
    assert state._draft.graph == before and state.status == ""
    assert (state.selected_community_id, state.selected_agent_id) == (
        "community-alpha",
        "agent-alpha",
    )
    assert state.error == "Publishing failed"
    StudioMenuState.close_add.fn(state)
    assert state.adding == state.add_error == "" and state._draft.graph == before


@pytest.mark.parametrize("kind", ["community", "agent"])
def test_an_add_without_a_loaded_configuration_keeps_the_dialog_open(editor, graph_v2, kind):
    state = editor(graph_v2, community="community-alpha")
    StudioMenuState.open_add.fn(state, kind)
    state._draft = None
    StudioMenuState.save_add.fn(state, COMMUNITY)
    assert (state.adding, state.add_error) == (kind, "Community change unavailable")


@pytest.mark.parametrize("kind", ["community", "agent", "handover", "connection", "routing"])
def test_an_add_after_the_editor_role_ended_changes_nothing(editor, graph_v2, monkeypatch, kind):
    graph_v2["communities"][1]["routable"] = False
    graph_v2["relationships"], graph_v2["communityConnections"] = [], []
    state = editor(graph_v2, community="community-alpha", agent="agent-alpha")
    before = copy.deepcopy(state._draft.graph)

    def denied(self):
        raise HTTPException(401)

    monkeypatch.setattr(ConfigurationEditorState, "_services", denied)
    target = {"handover": "agent-alpha-peer"}.get(kind, "community-beta")
    with pytest.raises(HTTPException):
        add(state, kind, COMMUNITY | {"target": target})
    assert state._draft.graph == before


@pytest.mark.parametrize(
    "kind,community,agent,limit,reason",
    [
        ("community", "", "", "MAX_COMMUNITIES", "limit of 2 communities"),
        ("community", "", "", "MAX_AGENTS", "limit of 6 agents"),
        ("agent", "", "", None, "Select a custom community"),
        ("agent", "default-routing", "", None, "Select a custom community"),
        ("agent", "community-alpha", "", "MAX_AGENTS", "limit of 6 agents"),
        ("handover", "community-alpha", "", None, "Select an agent"),
        ("handover", "default-routing", "agent-routing", None, "no possible handover target"),
        ("handover", "community-alpha", "agent-alpha", None, "no possible handover target"),
        ("handover", "community-alpha", "agent-alpha-peer", "MAX_LINKS", "limit of 2 handovers"),
        ("connection", "", "", None, "Select a custom community"),
        ("connection", "community-alpha", "", None, "no possible connection target"),
        ("connection", "community-beta", "", "MAX_LINKS", "limit of 2 handovers"),
        ("routing", "", "", None, "without a link from Routing"),
    ],
)
def test_an_entry_that_cannot_be_used_says_why_and_does_not_open(
    editor, graph_v2, monkeypatch, kind, community, agent, limit, reason
):
    if limit is not None:
        reached = {"MAX_COMMUNITIES": 2, "MAX_AGENTS": 6, "MAX_LINKS": 2}[limit]
        monkeypatch.setattr(studio_menu, limit, reached)
    state = editor(graph_v2, community=community, agent=agent)
    entry = next(row for row in state.add_entries if row["kind"] == kind)
    assert reason in entry["reason"]
    StudioMenuState.open_add.fn(state, kind)
    assert state.adding == ""


def test_the_limits_are_those_of_the_configuration_model():
    limits = (studio_menu.MAX_COMMUNITIES, studio_menu.MAX_AGENTS, studio_menu.MAX_LINKS)
    assert limits == (50, 200, 1000)


def break_graph(graph, *problems):
    """Give alpha and beta the named problems; beta loses its connection from alpha."""
    alpha, beta = graph["communities"]
    if "unreachable" in problems:
        graph["communityConnections"] = []
        beta["routable"] = False
    if "both" in problems:
        alpha["routable"] = False
    if "description" in problems:
        alpha["routingDescription"] = " "
        beta |= {"routingDescription": "", "enabled": False}
    if "entry" in problems:
        entry = next(row for row in graph["agents"] if row["agentId"] == beta["entryAgentId"])
        entry["enabled"] = False
    if "missing" in problems:
        graph["agents"] = [row for row in graph["agents"] if row["role"] != "routing"]
    return graph


@pytest.mark.parametrize(
    "problems,expected",
    [
        ((), []),
        (("unreachable",), [("unreachable", ["beta"])]),
        (("unreachable", "both"), [("unreachable", ["alpha", "beta"])]),
        (("unreachable", "entry"), [("entry", ["beta"])]),
        (("description",), [("description", ["alpha", "beta"])]),
        (("missing",), [("missing", ["Routing"])]),
        (
            ("missing", "entry", "unreachable", "both"),
            [("missing", ["Routing"]), ("entry", ["beta"]), ("unreachable", ["alpha"])],
        ),
        (
            ("missing", "description", "unreachable", "both"),
            [
                ("missing", ["Routing"]),
                ("description", ["alpha", "beta"]),
                ("unreachable", ["alpha"]),
            ],
        ),
    ],
)
def test_warnings_name_each_problem_with_the_blocking_ones_first(
    editor, graph_v2, problems, expected
):
    state = editor(break_graph(graph_v2, *problems), state=StudioWarningState)
    rows = state.warning_rows
    assert [
        (row["kind"], [community["name"] for community in row["communities"]]) for row in rows
    ] == expected
    for row in rows:
        assert all(
            community["name"] in row["title"] + row["detail"] for community in row["communities"]
        )
    state.authorized = False
    assert state.warning_rows == []


@pytest.mark.parametrize(
    "problems",
    [(), ("unreachable",), ("entry",), ("description",), ("missing",), ("entry", "description")],
)
def test_the_blocking_warnings_match_the_publishing_validation(graph_v2, validator, problems):
    graph = break_graph(graph_v2, *problems)
    rules = {
        "protected_role": "missing",
        "community_entry": "entry",
        DESCRIPTION_REQUIRED: "description",
    }
    refused = {
        rules[issue["rule_id"]]
        for issue in validator.validate(graph, publishing=True)
        if issue["rule_id"] in rules
    }
    assert {row["kind"] for row in warnings(graph)} - {"unreachable"} == refused


@pytest.mark.parametrize("fix", ["route", "disable"])
def test_a_fix_changes_every_named_community_and_clears_the_warning(editor, graph_v2, fix):
    state = editor(break_graph(graph_v2, "unreachable", "both"), state=StudioWarningState)
    (row,) = state.warning_rows
    before = copy.deepcopy(state._draft.graph)
    StudioWarningState.fix.fn(state, fix, [item["id"] for item in row["communities"]])
    field, value = {"route": ("routable", True), "disable": ("enabled", False)}[fix]
    for community in before["communities"]:
        community[field] = value
    assert state._draft.graph == before and state.status == "Unsaved"
    assert state.warning_rows == []


def test_a_fix_changes_only_named_communities_that_still_have_the_problem(editor, graph_v2):
    graph = break_graph(graph_v2, "unreachable")
    alpha, beta = graph["communities"]
    alpha["routingDescription"] = ""
    graph["communities"].append({**beta, "communityId": "community-later", "name": "later"})
    entry = {**graph["agents"][4], "agentId": "agent-later", "communityId": "community-later"}
    graph["agents"].append(entry | {"name": "Later"})
    graph["communities"][2]["entryAgentId"] = "agent-later"
    state = editor(graph, state=StudioWarningState)
    alpha, beta, later = state._draft.graph["communities"]
    named = ["community-alpha", "community-beta", "community-gone"]
    StudioWarningState.fix.fn(state, "disable", named)
    assert (alpha["enabled"], beta["enabled"], later["enabled"]) == (True, False, True)
    generation = state.generation
    StudioWarningState.fix.fn(state, "route", named)
    assert state.generation == generation and beta["routable"] is False


@pytest.mark.parametrize("fix", ["route", "disable"])
def test_a_fix_after_the_editor_role_ended_changes_nothing(editor, graph_v2, monkeypatch, fix):
    state = editor(break_graph(graph_v2, "unreachable"), state=StudioWarningState)
    before = copy.deepcopy(state._draft.graph)

    def denied(self):
        raise HTTPException(403)

    monkeypatch.setattr(ConfigurationEditorState, "_services", denied)
    with pytest.raises(HTTPException):
        StudioWarningState.fix.fn(state, fix, ["community-beta"])
    assert state._draft.graph == before


def test_test_agent_opens_the_lab_and_says_which_role_is_missing():
    """The page's leave guard warns only when the browser unloads the page, so the link reloads."""
    allowed, missing = studio_menu.test_agent().children
    assert (str(allowed.when), str(allowed.page)) == ('"has_page"', '"test"')
    assert (str(missing.when), str(missing.page)) == ('"role_required"', '"test"')
    (link,) = allowed.children[0].children
    assert (str(link.to), str(link.reload_document)) == ('"/test"', "true")
    button, reason = missing.children
    rendered = str(button.render())
    assert '"aria-disabled":true' in rendered and "onClick" not in rendered
    assert "href" not in rendered and '"aria-describedby":"studio-test-reason"' in rendered
    assert str(reason.id) == "studio-test-reason" and "tester role" in str(reason.render())


def test_the_studio_page_places_test_agent_beside_its_leave_guard():
    from management_app.pages.studio import studio_content

    page = str(studio_content().render())
    assert page.index("CallerConfigurationLeaveGuard") < page.index("Test agent")
    assert page.index("studio-add") < page.index("Test agent") < page.index("Reload configuration")


class Background:
    """A state in a background event: it may be read and changed only while it is locked."""

    def __init__(self, state):
        self.__dict__.update(state=state, locked=False)

    async def __aenter__(self):
        self.__dict__["locked"] = True

    async def __aexit__(self, *_):
        self.__dict__["locked"] = False

    def __getattr__(self, name):
        assert self.locked
        return getattr(self.state, name)

    def __setattr__(self, name, value):
        assert self.locked
        setattr(self.state, name, value)


def read_count(monkeypatch, state, graph, *, status=200, failure=None):
    """Run the read of the live revision."""
    paths = []

    async def request(_sid, _token, method, *, path):
        paths.append((method, path))
        if failure is not None:
            raise failure
        return SimpleNamespace(status_code=status, json=lambda: graph)

    services = SimpleNamespace(request=request)
    monkeypatch.setattr(ConfigurationEditorState, "_services", lambda self: services)
    asyncio.run(StudioCountState.read.fn(Background(state)))
    return paths


@pytest.mark.parametrize(
    "problems,count",
    [
        ((), 0),
        (("missing", "description", "unreachable", "both"), 3),
        (("entry", "description"), 2),
    ],
)
def test_a_community_with_several_problems_counts_once(graph_v2, problems, count):
    assert affected(break_graph(graph_v2, *problems)) == count


def test_the_count_is_the_live_revision_unless_there_are_unsaved_changes(
    monkeypatch, editor, graph_v2
):
    live = break_graph(copy.deepcopy(graph_v2), "unreachable", "both")
    unsaved = break_graph(copy.deepcopy(graph_v2), "missing", "unreachable", "both")
    saved = break_graph(graph_v2, "unreachable")
    assert (affected(live), affected(saved), affected(unsaved)) == (2, 1, 3)
    state = editor(saved, state=StudioCountState)
    assert read_count(monkeypatch, state, live) == [("GET", "/v2/configuration")]
    for status in ("", "Draft saved"):
        state.status = status
        assert state.affected_count == 2
    state._draft.graph = unsaved
    for status in ("Unsaved", "Saving"):
        state.status = status
        assert state.affected_count == 3
    state.authorized = False
    assert state.affected_count == 2


@pytest.mark.parametrize("older_fails", [False, True], ids=["success", "failure"])
def test_an_older_read_cannot_overwrite_the_latest_count(
    monkeypatch, editor, graph_v2, older_fails
):
    state = editor(graph_v2, state=StudioCountState)
    older_graph = break_graph(copy.deepcopy(graph_v2), "unreachable")
    newer_graph = break_graph(copy.deepcopy(graph_v2), "unreachable", "both")

    async def overlap_reads():
        older_started, finish_older = asyncio.Event(), asyncio.Event()

        async def request(_sid, _token, _method, *, path):
            if older_started.is_set():
                return SimpleNamespace(status_code=200, json=lambda: newer_graph)
            older_started.set()
            await finish_older.wait()
            if older_fails:
                raise TimeoutError()
            return SimpleNamespace(status_code=200, json=lambda: older_graph)

        services = SimpleNamespace(request=request)
        monkeypatch.setattr(ConfigurationEditorState, "_services", lambda self: services)
        older = asyncio.create_task(StudioCountState.read.fn(Background(state)))
        await older_started.wait()
        await StudioCountState.read.fn(Background(state))
        assert state.affected_count == 2
        finish_older.set()
        await older

    asyncio.run(overlap_reads())
    assert state.affected_count == 2


@pytest.mark.parametrize(
    "outcome", [{"status": 403}, {"status": 503}, {"failure": TimeoutError()}, {"graph": {}}]
)
def test_a_failed_read_gives_no_number_and_no_error(monkeypatch, editor, graph_v2, outcome):
    state = editor(graph_v2, state=StudioCountState)
    state.live_count = 2
    broken = break_graph(copy.deepcopy(graph_v2), "unreachable")
    read_count(monkeypatch, state, **{"graph": broken} | outcome)
    assert (state.affected_count, state.error, state.status) == (0, "", "")


def test_the_count_is_not_read_without_the_editor_role(monkeypatch, editor, graph_v2):
    state = editor(graph_v2, state=StudioCountState)
    state.live_count = 2

    def refuse(_self):
        raise HTTPException(403, "permission_denied")

    monkeypatch.setattr(ConfigurationEditorState, "_services", refuse)
    asyncio.run(StudioCountState.read.fn(Background(state)))
    assert (state.affected_count, state.error) == (0, "")


def test_only_the_agent_studio_link_of_the_candidate_has_the_count():
    from management_app.components.frame import _shell_sidebar, _sidebar
    from management_app.page_registry import V2

    for current in ("studio", "releases"):
        rendered = str(_shell_sidebar(V2, current).render())
        (link,) = [part for part in rendered.split("CallerNavLink") if "warningCount" in part]
        assert 'page:"studio"' in link and "affected_count" in link
        assert "StudioCountReader" in rendered
        # Agent Studio reads again when it loads another revision, for example after publishing.
        assert ("loaded_revision" in rendered) is (current == "studio")
    assert "warningCount" not in str(_sidebar("configuration").render())
