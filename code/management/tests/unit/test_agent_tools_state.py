"""When the Tools tab may show a state: only for the latest answer, never without the role."""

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
    assert asyncio.run(_rows(state)) == []


async def _rows(state) -> list:
    return await state.agent_tool_rows
