"""When the Tools tab and the list of servers may show a state: only for the latest answer, never
without the role."""

import asyncio
from types import SimpleNamespace

import reflex as rx

from management_app.state import agent_tools
from management_app.state.agent_tools import AgentToolsState


class Reader(SimpleNamespace):
    """The state as a background event sees it."""

    async def __aenter__(self):
        return self

    async def __aexit__(self, *_):
        return None


def test_an_answer_for_an_earlier_selection_is_dropped(monkeypatch):
    reader = Reader(_states_request=0, router=SimpleNamespace(session=None))
    first = {"toolIds": ["tool-public"], "connectionIds": [], "assignments": []}
    second = {"toolIds": [], "connectionIds": [], "assignments": []}

    async def read_both():
        gate = asyncio.Event()

        async def read(_session, agent_id):
            if agent_id == "agent-alpha":
                await gate.wait()
                return first, ["late"]
            return second, ["known"]

        monkeypatch.setattr(agent_tools, "_read", read)
        load = AgentToolsState.load_states.fn
        slow = asyncio.create_task(load(reader, "agent-alpha"))
        await asyncio.sleep(0)
        await load(reader, "agent-third")
        gate.set()
        await slow

    asyncio.run(read_both())
    assert reader.states_agent == "agent-third"
    assert (reader._blocked, reader._destinations) == (second, ["known"])
    assert not reader.states_loading and not reader.states_failed


def test_without_the_editor_role_there_are_no_rows():
    root = rx.State(_reflex_internal_init=True)
    state = root.get_substate(AgentToolsState.get_full_name().split("."))
    assert not state.authorized
    assert state.agent_tool_rows == state.server_rows == state.offers == []


def test_the_list_of_servers_shows_only_the_latest_check(monkeypatch, capability_graph):
    """One server after the other; a later check ends an earlier one."""
    from management_app.models.capabilities import ApprovedCapabilities
    from management_app.state.editor_draft import EditorDraft
    from management_app.state.mcp_servers import PROBLEMS, McpServersState
    from tests.conftest import with_console_server

    graph = capability_graph
    for name in ("one", "two", "three"):
        graph = with_console_server(graph, f"https://{name}.example.invalid/mcp")
    root = rx.State(_reflex_internal_init=True)
    state = root.get_substate(McpServersState.get_full_name().split("."))
    state._draft = EditorDraft(graph, '"etag"', listed=ApprovedCapabilities(), v2=True)
    state.authorized = state.mcp_servers = True
    assert [row["state"] for row in state.server_rows] == ["Checking"] * 3
    reader = Reader(_checks=0, server_rows=state.server_rows, asked=[])

    async def check():
        gate = asyncio.Event()

        async def ask(_path, body):
            reader.asked.append(body["address"])
            if len(reader.asked) == 1:
                await gate.wait()
                return {"tools": ["late"]}, ""
            if "one" in body["address"]:
                return {"tools": []}, ""
            return {}, PROBLEMS["mcp_blocked" if "two" in body["address"] else "mcp_sign_in_needed"]

        reader._ask = ask
        late = asyncio.create_task(McpServersState.check_servers.fn(reader))
        await asyncio.sleep(0)
        await McpServersState.check_servers.fn(reader)
        gate.set()
        await late

    asyncio.run(check())
    assert len(reader.asked) == 4
    state._now = reader._now
    assert [row["state"] for row in state.server_rows] == ["Changed", "Off", "Not reachable"]
    assert [row["host"] for row in state.server_rows][0] == "one.example.invalid"
    assert state.server_rows[0]["tools"] == "Allowed tools: 1"


def test_inputs_that_are_no_json_object_are_never_sent():
    from management_app.state.mcp_servers import NO_OBJECT, WHOLE, McpServersState

    tool = {"name": "search", "inputSchema": {"$ref": "#/$defs/all", "$defs": {"all": {}}}}
    reader = Reader(
        _offers=[tool],
        open_offer="search",
        trying=False,
        tried={},
        _server_request=1,
        server_address="https://docs.example.invalid/mcp",
        asked=[],
    )

    async def ask(_path, body):
        reader.asked.append(body["inputs"])
        return {"result": "Found", "durationMs": 100}, ""

    reader._ask = ask
    attempt = McpServersState.try_tool.fn
    assert asyncio.run(attempt(reader, {WHOLE: '{"query": "x",}'})) is None
    assert reader.asked == [] and not reader.trying
    assert reader.tried == {"problem": NO_OBJECT}
    # An empty object is what the editor entered, and the focus goes to its result.
    assert asyncio.run(attempt(reader, {WHOLE: "{}"})) is not None
    assert reader.asked == [{}] and reader.tried["result"] == "Found"


def test_what_an_editor_connects_to_during_a_check_is_newer():
    from management_app.models.capabilities import server_identifier
    from management_app.state.mcp_servers import McpServersState

    address = "https://docs.example.invalid/mcp"
    reader = Reader(_checks=0, server_rows=[{"address": address}])

    async def ask(_path, _body):
        reader._now[server_identifier(address)] = ["newer"]
        return {"tools": ["older"]}, ""

    reader._ask = ask
    asyncio.run(McpServersState.check_servers.fn(reader))
    assert reader._now == {server_identifier(address): ["newer"]}


def test_a_saved_tool_that_cannot_be_allowed_again_is_named(capability_graph):
    from management_app.models.capabilities import ApprovedCapabilities
    from management_app.state.editor_draft import EditorDraft
    from management_app.state.mcp_servers import McpServersState
    from tests.conftest import with_console_server

    address = "https://docs.example.invalid/mcp"
    graph = with_console_server(capability_graph, address, gone="A", writes="B", stays="C")
    root = rx.State(_reflex_internal_init=True)
    state = root.get_substate(McpServersState.get_full_name().split("."))
    state._draft = EditorDraft(graph, '"etag"', listed=ApprovedCapabilities(), v2=True)
    state.authorized = state.mcp_servers = state.connected = True
    state.server_address = address
    state._offers = [{"name": "writes", "problem": "changes_data"}, {"name": "stays"}]
    assert state.gone_tools == "gone, writes"
