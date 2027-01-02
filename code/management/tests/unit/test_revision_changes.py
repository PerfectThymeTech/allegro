"""Titles and changes of configuration revisions."""

import copy

import pytest

from management_app.models.configuration import ConfigurationGraph
from management_app.services.revision_changes import compare, revision_row


def changes(before, after):
    return [(item["kind"], item["title"], item["summary"]) for item in compare(before, after)]


def stamped(graph, *agents, number=12):
    return {
        **graph,
        "id": f"revision-{number}",
        "revisionNumber": number,
        "createdAt": "2026-12-02T09:14:00Z",
        "createdBy": "actor-private",
        "publication": {
            "publishedByName": "System Administrator",
            "agentStamps": {
                agent["agentId"]: {"revisionNumber": number if agent["agentId"] in agents else 1}
                for agent in graph["agents"]
            },
        },
    }


@pytest.mark.parametrize(
    ("agents", "title"),
    [
        ((), "Configuration update"),
        (("agent-alpha",), "agent-alpha"),
        (("agent-alpha", "agent-beta"), "agent-alpha and agent-beta"),
        (("agent-welcome", "agent-alpha", "agent-beta"), "agent-welcome and 2 more"),
    ],
)
def test_row_names_the_agents_that_the_revision_changed(configuration_graph, agents, title):
    assert revision_row(stamped(configuration_graph, *agents), "revision-12") == {
        "id": "revision-12",
        "number": 12,
        "publishedAt": "2026-12-02T09:14:00Z",
        "author": "System Administrator",
        "title": title,
        "live": True,
    }


def test_row_without_a_publication_record_never_shows_the_account(configuration_graph):
    revision = stamped(configuration_graph)
    del revision["publication"]
    row = revision_row(revision, "revision-13")
    assert (row["author"], row["title"], row["live"]) == ("", "Configuration update", False)
    assert "actor-private" not in str(row)
    first = stamped(configuration_graph, "agent-alpha", number=1)
    assert revision_row(first, "revision-13")["title"] == "First revision"


@pytest.mark.parametrize(
    ("changed", "text"), [(False, "From INT, R28"), (True, "From INT, R28, changed")]
)
def test_an_imported_version_says_where_it_came_from(configuration_graph, changed, text):
    revision = stamped(configuration_graph)
    revision["publication"]["origin"] = {
        "environment": "INT",
        "revisionNumber": 28,
        "changed": changed,
    }
    assert revision_row(revision, "revision-13")["origin"] == text


@pytest.mark.parametrize("number", [1, 12])
def test_the_first_line_of_a_release_note_is_the_title(configuration_graph, number):
    revision = stamped(configuration_graph, "agent-alpha", number=number)
    revision["publication"]["releaseNote"] = "Clearer answers \nThe desk asks first."
    row = revision_row(revision, "revision-13")
    assert row["title"] == "Clearer answers"
    assert "The desk" not in str(row)


def edited(graph, path, value):
    result = copy.deepcopy(graph)
    *parents, last = path
    target = result
    for key in parents:
        target = target[key]
    if value is None:
        del target[last]
    else:
        target[last] = value
    return result


@pytest.mark.parametrize(
    ("path", "value", "expected"),
    [
        (("agents", 3, "prompt"), "New", ("Agent", "agent-alpha · Prompt", "Changed")),
        (("agents", 3, "name"), "Billing", ("Agent", "Billing · Name", "Changed")),
        (("agents", 3, "textAddition"), "Hi", ("Agent", "agent-alpha · Text addition", "Changed")),
        (
            ("agents", 3, "capabilityAssignments"),
            [],
            ("Agent", "agent-alpha · Capability assignments", "Changed"),
        ),
        (("agents", 4), None, ("Agent", "agent-beta", "Removed")),
        (
            ("communities", 0, "entryAgentId"),
            "agent-beta",
            ("Community", "alpha · Entry agent", "Changed"),
        ),
        (("communities", 0, "routable"), False, ("Community", "alpha · Routable", "Changed")),
        (
            ("relationships",),
            [
                {
                    "relationshipId": "one",
                    "sourceAgentId": "agent-alpha",
                    "targetAgentId": "agent-beta",
                    "allowedContextFields": [],
                }
            ],
            ("Handover", "agent-alpha → agent-beta", "Added"),
        ),
        (
            ("communityConnections",),
            [
                {
                    "connectionId": "one",
                    "sourceCommunityId": "community-alpha",
                    "targetCommunityId": "community-beta",
                    "allowedContextFields": [],
                }
            ],
            ("Handover", "alpha → beta", "Added"),
        ),
        (("tools", 0, "enabled"), False, ("Tool", "Public lookup · Enabled", "Changed")),
        (
            ("mcpConnections", 0, "enabled"),
            False,
            ("Tool", "Reviewed connection · Enabled", "Changed"),
        ),
        (
            ("conversationSettings",),
            {"voiceInstructions": "Speak slowly"},
            ("Channel", "Voice instructions", "Changed"),
        ),
        (
            ("conversationSettings",),
            {"expectedLanguage": "German"},
            ("Channel", "Expected language", "Changed"),
        ),
        (
            ("conversationSettings",),
            {"languageVoices": {"German": "nuri"}},
            ("Channel", "Voices for single languages", "Changed"),
        ),
    ],
)
def test_every_kind_of_edit_is_one_change(capability_graph, path, value, expected):
    after = edited(capability_graph, path, value)
    assert changes(capability_graph, after) == [expected]
    assert compare(after, copy.deepcopy(after)) == []


def test_the_text_model_reads_as_in_agent_studio_in_both_directions(capability_graph):
    fast = edited(capability_graph, ("agents", 3, "model"), "fast")
    for before, after, words in (
        (capability_graph, fast, ["Thorough", "Fast"]),
        (fast, capability_graph, ["Fast", "Thorough"]),
    ):
        [item] = compare(before, after)
        assert (item["kind"], item["title"]) == ("Agent", "agent-alpha · Model")
        assert [line["text"] for line in item["lines"]] == words


def test_every_configurable_section_is_compared(capability_graph):
    """A new section of the graph must be added to the comparison or excluded here on purpose."""
    from management_app.services.revision_changes import SECTIONS

    compared = {section for _, section, _ in SECTIONS} | {"conversationSettings"}
    fields = {field.alias or name for name, field in ConfigurationGraph.model_fields.items()}
    assert fields - compared == {"schemaVersion", "layout"}


def test_values_read_as_an_editor_sees_them(capability_graph):
    before = capability_graph
    del before["communities"][0]["routable"]
    after = copy.deepcopy(before)
    after["communities"][0]["routable"] = True
    after["layout"] = {"communities": [{"nodeId": "alpha", "x": 1, "y": 1}]}
    assert compare(before, after) == []

    after["agents"][3]["enabled"] = False
    after["agents"][3]["communityId"] = None
    after["conversationSettings"] = {
        "idleTimeoutSeconds": 45,
        "quietHandover": True,
        "languageVoices": {"German": "nuri", "French": "brise"},
        "aiIntroduction": "your chatbot",
    }
    texts = {
        item["title"]: [line["text"] for line in item["lines"]] for item in compare(before, after)
    }
    assert texts == {
        "agent-alpha · Community": ["alpha", "None"],
        "agent-alpha · Enabled": ["Yes", "No"],
        "Idle timeout": ["Default", "45 s"],
        "Quiet handover": ["Default", "Yes"],
        "Voices for single languages": ["Default", "French: brise", "German: nuri"],
        "Introduction as an AI": ["Default", "your chatbot"],
    }


def test_the_list_and_the_style_of_the_brand_read_line_by_line(capability_graph):
    nuvia = {"word": "Nuvia", "sayAs": "NOO-vee-ah", "language": "German"}
    brisa = {"word": "Brisa", "sayAs": "BREE-zah"}
    before, after = capability_graph, copy.deepcopy(capability_graph)
    before["conversationSettings"] = {"pronunciations": [nuvia, brisa], "speakingStyle": "Calm."}
    after["conversationSettings"] = {
        "pronunciations": [nuvia | {"sayAs": "NOO-vyah"}, {"word": "Tavo", "sayAs": "TAH-voh"}],
        "speakingStyle": "Lively.",
    }
    lines = {
        item["title"]: [line["text"] for line in item["lines"]] for item in compare(before, after)
    }
    assert lines.keys() == {"Pronunciation", "Speaking style"}
    assert sorted(lines["Pronunciation"]) == [
        '"Brisa": "BREE-zah"',
        '"Nuvia": "NOO-vee-ah" (German)',
        '"Nuvia": "NOO-vyah" (German)',
        '"Tavo": "TAH-voh"',
    ]
    assert lines["Speaking style"] == ["Calm.", "Lively."]
    del after["conversationSettings"]
    gone = {item["title"]: item["lines"][-1]["text"] for item in compare(before, after)}
    assert gone == {"Pronunciation": "Default", "Speaking style": "Default"}


def test_a_language_that_moves_out_of_the_text_of_a_word_is_shown(capability_graph):
    before, after = capability_graph, copy.deepcopy(capability_graph)
    noted = {"word": "Nuvia", "sayAs": "NOO-via (German)"}
    before["conversationSettings"] = {"pronunciations": [noted]}
    chosen = {"word": "Nuvia", "sayAs": "NOO-via", "language": "German"}
    after["conversationSettings"] = {"pronunciations": [chosen]}
    (change,) = compare(before, after)
    assert [(line["kind"], line["text"]) for line in change["lines"]] == [
        ("removed", '"Nuvia": "NOO-via (German)"'),
        ("added", '"Nuvia": "NOO-via" (German)'),
    ]


@pytest.mark.parametrize(
    ("path", "unset", "word"),
    [
        (("conversationSettings",), {}, "Default"),
        (("conversationSettings",), {"voiceInstructions": None}, "None"),
    ],
)
def test_text_that_spells_an_unset_value_is_still_a_visible_edit(
    configuration_graph, path, unset, word
):
    without = edited(configuration_graph, path, unset)
    literal = edited(configuration_graph, path, {"voiceInstructions": word})
    for before, after, shown in (
        (without, literal, [("removed", word), ("added", f'"{word}"')]),
        (literal, without, [("removed", f'"{word}"'), ("added", word)]),
    ):
        (change,) = compare(before, after)
        assert (change["added"], change["removed"]) == (1, 1)
        assert [(line["kind"], line["text"]) for line in change["lines"]] == shown


@pytest.mark.parametrize("word", ["Default", "None"])
def test_text_that_spells_an_unset_value_is_quoted_next_to_any_other_text(
    configuration_graph, word
):
    path = ("conversationSettings",)
    literal = edited(configuration_graph, path, {"voiceInstructions": word})
    for other, shown in (("Speak slowly", "Speak slowly"), (f'"{word}"', f'"\\"{word}\\""')):
        (change,) = compare(
            literal, edited(configuration_graph, path, {"voiceInstructions": other})
        )
        assert [line["text"] for line in change["lines"]] == [f'"{word}"', shown]


def test_added_objects_list_their_fields_by_name(configuration_graph):
    before = copy.deepcopy(configuration_graph)
    added = before["agents"].pop(3)
    added["prompt"] = "One\nTwo"
    after = copy.deepcopy(before)
    after["agents"].insert(3, added)
    (change,) = compare(before, after)
    texts = [line["text"] for line in change["lines"]]
    assert change["added"] == len(texts) and change["removed"] == 0
    assert "Community: alpha" in texts
    assert texts[texts.index("Prompt:") + 1 :][:2] == ["One", "Two"]


def test_lines_are_numbered_with_gaps_for_unchanged_text(configuration_graph):
    before, after = copy.deepcopy(configuration_graph), copy.deepcopy(configuration_graph)
    lines = [f"Line {number}" for number in range(1, 21)]
    before["agents"][3]["prompt"] = "\n".join(lines)
    lines[9] = "Changed"
    after["agents"][3]["prompt"] = "\n".join(lines)
    (change,) = compare(before, after)
    assert (change["added"], change["removed"]) == (1, 1)
    assert [(line["kind"], line["old"], line["new"], line["text"]) for line in change["lines"]] == [
        ("gap", None, None, "6 unchanged lines"),
        ("unchanged", 7, 7, "Line 7"),
        ("unchanged", 8, 8, "Line 8"),
        ("unchanged", 9, 9, "Line 9"),
        ("removed", 10, None, "Line 10"),
        ("added", None, 10, "Changed"),
        ("unchanged", 11, 11, "Line 11"),
        ("unchanged", 12, 12, "Line 12"),
        ("unchanged", 13, 13, "Line 13"),
        ("gap", None, None, "7 unchanged lines"),
    ]


def test_a_swap_between_objects_of_the_same_name_is_still_visible(configuration_graph):
    before = configuration_graph
    before["communities"][1]["name"] = "alpha"
    after = copy.deepcopy(before)
    after["agents"][3]["communityId"] = "community-beta"
    (change,) = compare(before, after)
    assert [line["text"] for line in change["lines"]] == ["community-alpha", "community-beta"]
