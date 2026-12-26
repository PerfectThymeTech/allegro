"""Owner-visible changes are stable targets, not positions or an edit history."""

import copy
from datetime import UTC, datetime, timedelta

import pytest

from management_app.services.draft_changes import compare
from management_app.state.editor_draft import EditorDraft

NOW = datetime(2030, 1, 1, tzinfo=UTC)


def test_reconcile_named_fields_atomic_lists_additions_and_deletions(graph_v2):
    from management_app.services.draft_changes import reconcile

    mine, live = copy.deepcopy(graph_v2), copy.deepcopy(graph_v2)
    mine["agents"][3]["prompt"] = "personal"
    live["agents"][3]["name"] = "published"
    mine["agents"][4]["name"] = live["agents"][4]["name"] = "same"
    mine["agents"].pop()
    live["agents"][-1]["prompt"] = "keep?"
    mine["relationships"][0]["allowedContextFields"] = ["request_summary"]
    live["relationships"][0]["allowedContextFields"] = ["transfer_reason"]
    mine["conversationSettings"] = {"idleTimeoutSeconds": 42}
    live["conversationSettings"] = {"idleTimeoutSeconds": 45}
    live["agents"].reverse()
    _, conflicts = reconcile(graph_v2, mine, live)
    assert set(conflicts) == {
        "Agent:agents:agent-alpha-peer",
        "Handover:relationships:alpha-handover/allowedContextFields",
        "Channel:conversationSettings:idleTimeoutSeconds",
    }
    assert conflicts["Agent:agents:agent-alpha-peer"]["mine"] is None
    result, _ = reconcile(graph_v2, mine, live, dict.fromkeys(conflicts, "mine"))
    assert result["conversationSettings"] == mine["conversationSettings"]
    assert result["relationships"] == mine["relationships"]
    assert len(result["agents"]) == len(mine["agents"])
    assert result["agents"][1] == mine["agents"][3] | {"name": "published"}
    assert len(compare(live, result, actor="owner", now=NOW)) == 4


def test_each_target_supports_add_edit_and_remove(graph_v2, capability_graph):
    graph_v2.update(
        tools=capability_graph["tools"],
        mcpConnections=capability_graph["mcpConnections"],
        conversationSettings={"voiceInstructions": "Speak slowly"},
    )
    edited = copy.deepcopy(graph_v2)
    for collection in ("agents", "communities", "tools", "mcpConnections"):
        edited[collection][0]["name"] += " edited"
    for collection in ("relationships", "communityConnections"):
        edited[collection][0]["allowedContextFields"] = []
    edited["conversationSettings"]["voiceInstructions"] = "Speak clearly"
    for before, after, operation in (
        ({}, graph_v2, "add"),
        (graph_v2, {}, "remove"),
        (graph_v2, edited, "edit"),
    ):
        changes = compare(before, after, actor="owner", now=NOW)
        assert {c.kind for c in changes} == {"Agent", "Community", "Handover", "Tool", "Channel"}
        assert len({c.key for c in changes}) == len(changes)
        for change in changes:
            assert change.operation == operation
            assert change.title in change.label and change.kind in change.label
            assert change.summary and change.before != change.after
            assert change.actor == "owner" and change.edited_at == NOW


def test_editor_comparison_keeps_unchanged_stamps_and_clears_reverts(graph_v2):
    graph_v2["conversationSettings"] = {"idleTimeoutSeconds": 30}
    editor = EditorDraft.from_revision(graph_v2, "etag")
    editor.graph["agents"].reverse()
    editor.graph["layout"]["communities"][0]["x"] += 3
    del editor.graph["communities"][0]["routable"]
    assert not editor.changes(graph_v2, actor="owner", now=NOW)
    editor.edit_agent("agent-alpha", "prompt", "first")
    (first,) = editor.changes(graph_v2, actor="owner", now=NOW)
    previous = copy.deepcopy(editor.graph)
    editor.edit_agent("agent-alpha", "prompt", "second")
    later = NOW + timedelta(seconds=10)
    (second,) = editor.changes(graph_v2, actor="owner", now=later)
    assert second.key == first.key and second.after["prompt"] == "second"
    assert second.edited_at == later and first.after["prompt"] == "first"
    previous.update(conversationSettings=graph_v2["conversationSettings"])
    current = previous | {"conversationSettings": {"idleTimeoutSeconds": 45}}
    changes = compare(
        graph_v2, current, actor="owner", now=later, previous=previous, stamps={first.key: NOW}
    )
    assert {c.kind: c.edited_at for c in changes} == {"Agent": NOW, "Channel": later}
    editor.edit_agent("agent-alpha", "prompt", first.before["prompt"])
    assert not editor.changes(graph_v2, actor="owner", now=later)


def test_rebased_prompt_keeps_edit_time_when_live_renames_agent(graph_v2):
    from management_app.services.draft_changes import reconcile

    mine, live = copy.deepcopy(graph_v2), copy.deepcopy(graph_v2)
    mine["agents"][3]["prompt"] = "personal"
    live["agents"][3]["name"] = "published"
    (first,) = compare(graph_v2, mine, actor="owner", now=NOW)
    merged, conflicts = reconcile(graph_v2, mine, live, {})
    assert not conflicts
    (change,) = compare(
        live, merged, actor="owner", now=NOW + timedelta(minutes=1), stamps={first.key: NOW}
    )
    assert change.title == "published" and change.summary == "Changed prompt"
    assert change.edited_at == first.edited_at


def test_reconcile_reconciles_layout_only_for_deleted_or_moved_nodes(graph_v2):
    from management_app.services.draft_changes import reconcile

    graph_v2["agents"].append(
        {**graph_v2["agents"][3], "agentId": "agent-alpha-mover", "name": "Mover"}
    )
    alpha = graph_v2["layout"]["agentsByCommunity"]["community-alpha"]
    alpha.append({"nodeId": "agent-alpha-mover", "x": 480, "y": 0})
    mine, live = copy.deepcopy(graph_v2), copy.deepcopy(graph_v2)
    mine["agents"] = [a for a in mine["agents"] if a["agentId"] != "agent-alpha-peer"]
    mine["relationships"] = []
    mover = next(a for a in mine["agents"] if a["agentId"] == "agent-alpha-mover")
    mover["communityId"] = "community-beta"
    own = mine["layout"]["agentsByCommunity"]
    own["community-alpha"] = [own["community-alpha"][0]]
    own["community-beta"] = [{"nodeId": "agent-alpha-mover", "x": 9, "y": 9}]
    live["conversationSettings"] = {"idleTimeoutSeconds": 60}
    live["layout"]["communities"][1]["x"] = 300

    result, conflicts = reconcile(graph_v2, mine, live, {})
    assert not conflicts
    assert result["layout"] == {
        "communities": live["layout"]["communities"],
        "agentsByCommunity": {
            "community-alpha": [{"nodeId": "agent-alpha", "x": 0, "y": 0}],
            "community-beta": [{"nodeId": "agent-alpha-mover", "x": 9, "y": 9}],
        },
    }

    del own["community-beta"]
    live["layout"]["agentsByCommunity"]["community-alpha"].append(
        {"nodeId": "agent-unknown", "x": 1, "y": 1}
    )
    result, _ = reconcile(graph_v2, mine, live, {})
    assert result["layout"]["agentsByCommunity"] == {
        "community-alpha": [
            {"nodeId": "agent-alpha", "x": 0, "y": 0},
            {"nodeId": "agent-unknown", "x": 1, "y": 1},
        ]
    }


def test_reconcile_keeps_saved_positions_of_resolved_nodes_without_a_live_position(graph_v2):
    from management_app.services.draft_changes import reconcile

    mine, live = copy.deepcopy(graph_v2), copy.deepcopy(graph_v2)
    mine["agents"].append({**mine["agents"][3], "agentId": "agent-added", "name": "Added"})
    mine["communities"].append(
        {**mine["communities"][1], "communityId": "community-gamma", "name": "gamma"}
    )
    mine["agents"].append(
        {**mine["agents"][4], "agentId": "agent-gamma", "communityId": "community-gamma"}
    )
    mine["communities"][-1]["entryAgentId"] = "agent-gamma"
    mine["layout"]["communities"].append({"nodeId": "community-gamma", "x": 480, "y": 0})
    own = mine["layout"]["agentsByCommunity"]
    own["community-alpha"].append({"nodeId": "agent-added", "x": 30, "y": 70})
    own["community-alpha"][0].update(x=11, y=11)
    own["community-gamma"] = [{"nodeId": "agent-gamma", "x": 5, "y": 5}]
    mine["agents"][3]["prompt"] = "kept with mine"
    live["agents"] = [a for a in live["agents"] if a["agentId"] != "agent-alpha"]
    live["communities"][0]["entryAgentId"] = "agent-alpha-peer"
    live["relationships"] = []
    live["layout"]["agentsByCommunity"]["community-alpha"] = [
        {"nodeId": "agent-alpha-peer", "x": 700, "y": 70}
    ]
    live["conversationSettings"] = {"idleTimeoutSeconds": 60}

    result, conflicts = reconcile(graph_v2, mine, live, {"Agent:agents:agent-alpha": "mine"})
    assert set(conflicts) == {"Agent:agents:agent-alpha"}
    assert result["conversationSettings"] == {"idleTimeoutSeconds": 60}
    assert result["layout"] == {
        "communities": [*live["layout"]["communities"], mine["layout"]["communities"][-1]],
        "agentsByCommunity": {
            "community-alpha": [
                {"nodeId": "agent-alpha-peer", "x": 700, "y": 70},
                {"nodeId": "agent-added", "x": 30, "y": 70},
                {"nodeId": "agent-alpha", "x": 11, "y": 11},
            ],
            "community-gamma": [{"nodeId": "agent-gamma", "x": 5, "y": 5}],
        },
    }
    unplaced = copy.deepcopy(result) | {"layout": live["layout"]}
    assert compare(live, result, actor="owner", now=NOW) == compare(
        live, unplaced, actor="owner", now=NOW
    )


def test_duplicate_targets_and_unzoned_stamps_fail_closed(configuration_graph):
    with pytest.raises(ValueError):
        compare({}, configuration_graph, actor="owner", now=NOW.replace(tzinfo=None))
    configuration_graph["agents"].append(configuration_graph["agents"][0])
    with pytest.raises(ValueError):
        compare({}, configuration_graph, actor="owner", now=NOW)


def test_discarding_an_agent_restores_only_its_base_position(graph_v2):
    from types import SimpleNamespace

    from management_app.services.drafts import restore

    graph = copy.deepcopy(graph_v2)
    alpha = graph["layout"]["agentsByCommunity"]["community-alpha"]
    alpha.reverse()
    alpha[0].update(x=500, y=60)
    alpha[1].update(x=90, y=90)
    graph["agents"][3]["prompt"] = "moved and edited"
    key = "Agent:agents:agent-alpha"
    restored = restore(SimpleNamespace(stamps={key: NOW}, base=graph_v2, graph=graph), key)
    assert restored["agents"][3] == graph_v2["agents"][3]
    assert restored["layout"]["agentsByCommunity"]["community-alpha"] == [
        {"nodeId": "agent-alpha", "x": 0, "y": 0},
        {"nodeId": "agent-alpha-peer", "x": 500, "y": 60},
    ]
    assert restored["layout"]["communities"] == graph["layout"]["communities"]
