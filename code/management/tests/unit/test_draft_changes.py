"""Owner-visible changes are stable targets, not positions or an edit history."""

import copy
from datetime import UTC, datetime, timedelta

import pytest

from management_app.services.draft_changes import compare
from management_app.state.editor_draft import EditorDraft

NOW = datetime(2030, 1, 1, tzinfo=UTC)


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


def test_duplicate_targets_and_unzoned_stamps_fail_closed(configuration_graph):
    with pytest.raises(ValueError):
        compare({}, configuration_graph, actor="owner", now=NOW.replace(tzinfo=None))
    configuration_graph["agents"].append(configuration_graph["agents"][0])
    with pytest.raises(ValueError):
        compare({}, configuration_graph, actor="owner", now=NOW)
