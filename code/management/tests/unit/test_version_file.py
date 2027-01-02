"""The file of an exported version: what it holds, and that it never varies."""

import copy
import hashlib
import json
import re
import subprocess
import time
from datetime import UTC, datetime
from pathlib import Path

import pytest

from management_app.adapters.configuration_repository import verified_revision
from management_app.models.capabilities import ApprovedCapabilities, ConfigurationModel
from management_app.models.configuration import ConfigurationGraph
from management_app.services.configuration_validation import ConversationLimits, encoded
from management_app.services.draft_changes import compare
from management_app.services.version_file import (
    FILE_LIMIT,
    DraftOrigin,
    FileRefused,
    digest,
    fitted,
    portable,
    portable_digest,
    read,
    written,
)
from tests.conftest import CONSOLE_ADDRESS, with_console_server

# CI runs a copy of this project inside the checkout, and the copy has no docs directory.
NAME = "docs/version-file.md"
GUIDE = next(path for root in Path(__file__).resolve().parents if (path := root / NAME).is_file())
PERSON, ACCOUNT = "Erika Mustermann", "7d9f5c0e-person"


def version(graph, *, note="First line.\nSecond line.", number=28):
    """A stored version, with everything that the console records about its publication."""
    graph = copy.deepcopy(graph)
    return verified_revision(
        graph
        | {
            "id": "revision-" + "a" * 32,
            "organizationId": "default",
            "revisionNumber": number,
            "createdAt": "2030-01-01T00:00:00+00:00",
            "createdBy": ACCOUNT,
            "graphHash": hashlib.sha256(encoded(graph)).hexdigest(),
        }
        | (
            {
                "publication": {
                    "publishedAt": "2030-01-01T00:00:00+00:00",
                    "publishedBy": ACCOUNT,
                    "publishedByName": PERSON,
                    "agentStamps": {},
                    "releaseNote": note,
                }
            }
            if note
            else {}
        )
    )


@pytest.fixture
def full(capability_graph):
    """Every kind of item and every text, in another order than the file's."""
    graph = capability_graph | {"schemaVersion": "2.8.0"}
    graph["agents"].reverse()
    graph["agents"][0] |= {
        "prompt": "Grüße.\r\nStay calm.\n",
        "voiceAddition": "Slowly.\nClearly.",
        "textAddition": "Briefly.",
        "description": "Beta.\nAnd more.",
        "model": "fast",
    }
    graph["conversationSettings"] = {
        "voice": "a-voice-of-long-ago",
        "voiceInstructions": "One.\nTwo.\nThree.",
        "textGlobalPrompt": "",
        "languageVoices": {"German": "cedar", "English": "marin"},
        "speakingStyle": "Warm and calm.",
        "pronunciations": [
            {"word": "Nuvia", "sayAs": "NOO-vee-ah", "language": "German"},
            {"word": "Brisa", "sayAs": "BREE-zah"},
        ],
    }
    return graph


def test_the_file_has_the_whole_version_in_a_fixed_form(full):
    data = written(version(full), "INT")
    file = json.loads(data)
    assert list(file) == [
        "formatVersion",
        "environment",
        "revisionNumber",
        "releaseNote",
        "configuration",
        "environmentValues",
        "checksum",
    ]
    assert (file["formatVersion"], file["environment"], file["revisionNumber"]) == (2, "INT", 28)
    assert file["releaseNote"] == ["First line.", "Second line."]
    content = file["configuration"]
    assert content.keys() == full.keys() - {"schemaVersion", "layout"}
    beta = content["agents"][1]
    assert beta["prompt"] == ["Grüße.\r", "Stay calm.", ""]
    assert beta["model"] == "fast"
    assert content["conversationSettings"] == full["conversationSettings"] | {
        "voiceInstructions": ["One.", "Two.", "Three."],
        "textGlobalPrompt": [""],
    }
    # A formatter that the format names gives the same bytes again.
    assert data.decode() == json.dumps(file, ensure_ascii=False, indent=2) + "\n"
    assert written(version(full), "INT") == data


def test_items_are_sorted_by_id_and_lists_inside_an_item_keep_their_order(full):
    full["tools"][0]["outputAllowlist"] = ["zulu", "alpha"]
    full["tools"].insert(0, full["tools"][0] | {"toolId": "tool-zulu"})
    content = json.loads(written(version(full), "INT"))["configuration"]
    identifiers = [agent["agentId"] for agent in content["agents"]]
    assert identifiers == sorted(identifiers) != [agent["agentId"] for agent in full["agents"]]
    assert [tool["toolId"] for tool in content["tools"]] == ["tool-public", "tool-zulu"]
    assert content["tools"][0]["outputAllowlist"] == ["zulu", "alpha"]


def test_one_changed_line_of_a_prompt_changes_only_that_line_and_the_checksum(full):
    full["agents"][2]["prompt"] = "One.\nTwo.\nThree."
    before = written(version(full), "INT").decode().splitlines()
    full["agents"][2]["prompt"] = "One.\nZwei.\nThree."
    after = written(version(full), "INT").decode().splitlines()
    changed = [pair for pair in zip(before, after, strict=True) if pair[0] != pair[1]]
    assert [new.strip() for _old, new in changed][:-1] == ['"Zwei.",']
    assert '"checksum"' in changed[-1][1]


def test_the_first_version_and_one_without_later_fields_can_be_written(configuration_graph):
    configuration_graph["schemaVersion"] = "2.0.0"
    for community in configuration_graph["communities"]:
        del community["routable"]
    file = json.loads(written(version(configuration_graph, note="", number=1), "DEV"))
    assert "releaseNote" not in file and "conversationSettings" not in file["configuration"]
    assert all(community["routable"] for community in file["configuration"]["communities"])


def test_names_of_people_addresses_secrets_and_models_stay_here(full, validator):
    text = written(version(full), "INT").decode()
    for absent in (
        PERSON,
        ACCOUNT,
        "fixture-public-endpoint",
        "fixture-connection",
        "secret://",
        "2030-01-01",
        "a" * 32,
    ):
        assert absent not in text
    values = json.loads(text)["environmentValues"]
    address = hashlib.sha256(b"fixture-public-endpoint").hexdigest()[:16]
    sign_in = hashlib.sha256(b"secret://fixture-connection").hexdigest()[:16]
    assert values == {
        "tools": {"tool-public": {"address": address}},
        "mcpConnections": {"connection-one": {"address": address, "signIn": sign_in}},
    }


def models(model, found):
    found[model.__name__] = {field.alias or name for name, field in model.model_fields.items()}
    for field in model.model_fields.values():
        for part in re.findall(r"models\.\w+\.(\w+)", repr(field.annotation)):
            child = next(
                (kind for kind in ConfigurationModel.__subclasses__() if kind.__name__ == part),
                None,
            )
            if child is not None and child.__name__ not in found:
                models(child, found)
    return found


def test_a_new_field_of_the_configuration_needs_a_new_format():
    """If this fails, raise `FORMAT` and describe the field in docs/version-file.md.

    Only a new field of an MCP server needs no new format.
    """
    found = models(ConfigurationGraph, {})
    found.pop("GraphLayout"), found.pop("GraphPosition")
    assert found == {
        "ConfigurationGraph": {
            "schemaVersion",
            "agents",
            "communities",
            "relationships",
            "communityConnections",
            "layout",
            "tools",
            "mcpConnections",
            "conversationSettings",
        },
        "Agent": {
            "agentId",
            "name",
            "prompt",
            "enabled",
            "role",
            "communityId",
            "capabilityAssignments",
            "voiceAddition",
            "textAddition",
            "description",
            "model",
        },
        "CapabilityAssignment": {
            "agentId",
            "toolId",
            "permittedActionNames",
            "allowedInputConstraints",
        },
        "Community": {
            "communityId",
            "name",
            "routingDescription",
            "enabled",
            "entryAgentId",
            "routable",
        },
        "Relationship": {
            "relationshipId",
            "sourceAgentId",
            "targetAgentId",
            "allowedContextFields",
        },
        "CommunityConnection": {
            "connectionId",
            "sourceCommunityId",
            "targetCommunityId",
            "allowedContextFields",
        },
        "ToolDefinition": {
            "toolId",
            "name",
            "description",
            "schemaVersion",
            "inputSchema",
            "outputAllowlist",
            "enabled",
            "approvedDestinationRef",
            "mcpConnectionId",
            "effect",
            "classification",
        },
        "MCPConnection": {
            "connectionId",
            "name",
            "approvedEndpointRef",
            "enabled",
            "credentialRef",
            "address",
            "reviewedCapabilityCatalog",
        },
        "ReviewedCapability": {
            "actionName",
            "inputSchema",
            "outputAllowlist",
            "effect",
            "classification",
            "allowed",
        },
        "AllowedTool": {"description", "readOnly", "allowedBy", "allowedAt"},
        "Pronunciation": {"word", "sayAs", "language"},
        "ConversationSettings": {
            "voice",
            "maxOutputTokens",
            "idleTimeoutSeconds",
            "voiceInstructions",
            "voicePlatformRules",
            "voiceGlobalPrompt",
            "textPlatformRules",
            "textGlobalPrompt",
            "quietHandover",
            "announceAgentChanges",
            "aiIntroduction",
            "expectedLanguage",
            "languageVoices",
            "pronunciations",
            "speakingStyle",
        },
    }


def guide():
    """The example and the two commands of the document, as they are written there."""
    blocks = re.findall(r"^```(\w+)\n(.*?)^```$", GUIDE.read_text(), re.M | re.S)
    example = next(text for kind, text in blocks if kind == "json")
    check, compare = (text for kind, text in blocks if kind == "sh")
    return example, check, compare


def run(script, folder):
    return subprocess.run(["sh", "-c", script], cwd=folder, capture_output=True, timeout=30)


def test_the_commands_of_the_document_check_and_compare_files(full, tmp_path):
    example, check, compare = guide()
    ours, theirs = tmp_path / "allegro-int-r28.json", tmp_path / "allegro-tst-r3.json"
    assert example == json.dumps(json.loads(example), ensure_ascii=False, indent=2) + "\n"
    for text in (example, written(version(full), "INT").decode()):
        ours.write_text(text, newline="")
        assert run(check, tmp_path).returncode == 0
        ours.write_text(text.replace('"enabled": true', '"enabled": false', 1), newline="")
        assert run(check, tmp_path).returncode == 1
        ours.write_text(text, newline="")
        # Another formatter and other line ends don't change the meaning.
        ours.write_text(json.dumps(json.loads(text), indent=4), newline="\r\n")
        assert run(check, tmp_path).returncode == 0

    ours.write_bytes(written(version(full), "INT"))
    full["agents"].reverse()
    full["tools"][0]["approvedDestinationRef"] = "another-endpoint"
    theirs.write_bytes(written(version(full, note="Another note", number=3), "TST"))
    same = run(compare, tmp_path)
    assert (same.returncode, same.stdout, same.stderr) == (0, b"", b"")
    full["agents"][0]["prompt"] = "Another prompt"
    theirs.write_bytes(written(version(full, number=4), "TST"))
    assert b"Another prompt" in run(compare, tmp_path).stdout


def parsed(graph, **fields):
    return json.loads(written(version(graph, **fields), "INT"))


def sealed(file):
    """The bytes of a file whose checksum fits, whatever was changed before."""
    file = {key: value for key, value in file.items() if key != "checksum"}
    return json.dumps(file | {"checksum": digest(file)}).encode()


def refusal(data):
    with pytest.raises(FileRefused) as refused:
        read(data)
    return str(refused.value)


def test_a_file_is_read_as_it_was_written(full):
    file, unknown = read(written(version(full), "INT"))
    assert (file["environment"], file["revisionNumber"]) == ("INT", 28)
    assert file["releaseNote"] == "First line.\nSecond line."
    assert (file["changed"], unknown) == (False, set())
    beta = file["configuration"]["agents"][1]
    assert (beta["prompt"], beta["voiceAddition"]) == (
        "Grüße.\r\nStay calm.\n",
        "Slowly.\nClearly.",
    )
    assert read(written(version(full, note=""), "INT"))[0]["releaseNote"] == ""
    assert file["configuration"]["conversationSettings"] == full["conversationSettings"]


def test_a_file_from_before_the_brand_settings_can_still_be_read(full):
    for field in ("pronunciations", "speakingStyle"):
        del full["conversationSettings"][field]
    earlier = sealed(json.loads(written(version(full), "INT")) | {"formatVersion": 1})
    file, unknown = read(earlier)
    assert (file["changed"], unknown) == (False, set())
    assert file["configuration"]["conversationSettings"] == full["conversationSettings"]


def test_only_a_change_of_the_content_counts_as_changed_by_hand(full):
    data = written(version(full), "INT")
    for same in (
        data.replace(b"\n", b"\r\n"),
        json.dumps(json.loads(data), sort_keys=True, indent=4).encode(),
    ):
        assert read(same)[0]["changed"] is False
    file = json.loads(data)
    file["configuration"]["agents"][0]["prompt"] = ["By hand."]
    changed, _unknown = read(json.dumps(file).encode())
    assert changed["changed"] is True
    assert changed["configuration"]["agents"][0]["prompt"] == "By hand."


def nested(levels):
    value = {}
    for _ in range(levels):
        value = {"properties": value}
    return value


def place(path, value):
    def change(file):
        *above, last = path
        for key in above:
            file = file[key]
        if value is ...:
            del file[last]
        else:
            file[last] = value

    return change


AGENT = ("configuration", "agents", 0)
TOOL = ("configuration", "tools", 0)
SERVER = ("configuration", "mcpConnections", 0)


@pytest.mark.parametrize(
    "change",
    [
        place(("formatVersion",), ...),
        place(("formatVersion",), 0),
        place(("formatVersion",), True),
        place(("formatVersion",), "2"),
        place(("environment",), "int"),
        place(("revisionNumber",), 0),
        place(("revisionNumber",), 1_000_000_001),
        place(("revisionNumber",), 1.5),
        place(("owner",), "x"),
        place(("releaseNote",), []),
        place(("releaseNote",), [""]),
        place(("releaseNote",), "text"),
        place(("releaseNote",), ["x" * 1001]),
        place(("releaseNote",), ["a", "b\u0000"]),
        place(("releaseNote",), ["b\ud800"]),
        place(("configuration",), []),
        place(("configuration", "agents"), ...),
        place(("configuration", "agents"), {}),
        place(("configuration", "agents"), ["x"]),
        place(("configuration", "layout"), {"communities": [], "agentsByCommunity": {}}),
        place(("configuration", "schemaVersion"), "2.6.0"),
        place(("configuration", "conversationSettings"), None),
        place((*AGENT, "prompt"), "text"),
        place((*AGENT, "prompt"), []),
        place((*AGENT, "prompt"), {"text": 1}),
        place((*AGENT, "prompt"), ["a\nb"]),
        place((*AGENT, "prompt"), [1]),
        place((*AGENT, "owner"), "x"),
        place((*AGENT, "name"), ""),
        place((*TOOL, "approvedDestinationRef"), "fixture-public-endpoint"),
        place((*TOOL, "later"), 1),
        place((*TOOL, "inputSchema"), {"maximum": float("inf")}),
        place((*SERVER, "credentialRef"), "secret://fixture-connection"),
        place((*SERVER, "reviewedCapabilityCatalog", 0, "later"), 1),
        place(("environmentValues", "tools"), {}),
        place(("environmentValues", "tools", "tool-other"), {"address": "0" * 16}),
        place(("environmentValues", "tools", "tool-public", "address"), "ABC"),
        place(("environmentValues", "mcpConnections", "connection-one", "signIn"), ...),
    ],
)
def test_a_file_that_breaks_the_format_is_damaged(full, change):
    file = parsed(full)
    change(file)
    try:
        data = sealed(file)
    except ValueError:
        data = json.dumps(file | {"checksum": "0" * 64}).encode()
    assert refusal(data) == "file_damaged"


def test_bytes_that_are_no_whole_json_file_are_damaged(full):
    data = written(version(full), "INT")
    twice = parsed(full)
    twice["configuration"]["agents"].append(twice["configuration"]["agents"][0])
    for broken in (
        b"",
        b"[]",
        data[: len(data) // 2],
        data.decode().encode("utf-16"),
        data.replace("Grüße".encode(), "Grüße".encode("latin-1")),
        data.replace(b'"environment": "INT",', b'"environment": "INT", "environment": "INT",'),
        b"[" * 200_000,
        sealed(twice),
        json.dumps(json.loads(data) | {"checksum": "x"}).encode(),
    ):
        assert refusal(broken) == "file_damaged"


def test_a_newer_format_and_a_file_that_is_too_large_have_their_own_reason(full):
    newer = json.loads(written(version(full), "INT")) | {"formatVersion": 3, "later": True}
    assert refusal(json.dumps(newer).encode()) == "file_newer"
    data = written(version(full), "INT")
    assert read(data + b" " * (FILE_LIMIT - len(data)))[0]["changed"] is False
    assert refusal(data + b" " * (FILE_LIMIT + 1 - len(data))) == "configuration_too_large"
    file = json.loads(data)
    file["configuration"]["tools"][0]["description"] = "x" * 512 * 1024
    assert refusal(sealed(file)) == "configuration_too_large"


@pytest.fixture
def offered(validator):
    limits = ConversationLimits({"marin": "English", "cedar": "German", "ash": "German"}, 1024)
    validator.conversation_limits = lambda: limits
    return validator


def fit(graph, live, validator):
    """The graph of the file for this environment, with what is missing and differs."""
    return fitted(*read(written(version(graph), "INT")), live, validator)


def changed(live, graph):
    return [item.key for item in compare(live, graph, actor="", now=datetime.now(UTC))]


def test_the_same_content_fits_without_a_change_in_the_order_of_live(full, offered):
    full["tools"].insert(0, full["tools"][0] | {"toolId": "tool-zulu", "name": "Zulu"})
    full["agents"][1]["capabilityAssignments"].insert(
        0, full["agents"][1]["capabilityAssignments"][0] | {"toolId": "tool-zulu"}
    )
    full["layout"]["communities"] = [{"nodeId": "community-alpha", "x": 1.0, "y": 2.0}]
    reviewed = copy.deepcopy(full) | {"mcpConnections": full["mcpConnections"]}
    offered.reviewed = ApprovedCapabilities.from_reviewed(reviewed)
    graph, missing, differs = fit(full, full, offered)
    assert (missing, differs, changed(full, graph)) == ([], [], [])
    assert graph["layout"] == full["layout"]
    for collection, field in (("agents", "agentId"), ("tools", "toolId")):
        assert [row[field] for row in graph[collection]] == [row[field] for row in full[collection]]
    assert graph["agents"][1]["capabilityAssignments"] == full["agents"][1]["capabilityAssignments"]
    assert not offered.validate(graph, previous_revision=full, publishing=True)


def test_voices_and_languages_that_are_not_offered_keep_the_value_of_this_environment(
    full, offered
):
    live = copy.deepcopy(full)
    live["conversationSettings"] = {
        "voice": "marin",
        "languageVoices": {"German": "ash"},
        "expectedLanguage": "English",
    }
    full["conversationSettings"] = {
        "voice": "verse",
        "languageVoices": {"German": "ballad", "English": "marin"},
        "expectedLanguage": "French",
    }
    graph, missing, _differs = fit(full, live, offered)
    assert graph["conversationSettings"] == live["conversationSettings"] | {
        "languageVoices": {"German": "ash", "English": "marin"}
    }
    assert missing == [
        'The voice "verse" in Channels isn\'t offered here. The setting of this environment stays.',
        'The language "French" in Channels isn\'t offered here. '
        "The setting of this environment stays.",
        'The voice "ballad" for German in Channels isn\'t offered here. '
        "The setting of this environment stays.",
    ]
    del live["conversationSettings"]
    full["conversationSettings"] = {"voice": "verse", "languageVoices": {"German": "marin"}}
    graph, missing, _differs = fit(full, live, offered)
    assert "conversationSettings" not in graph and len(missing) == 2


def test_voices_that_are_not_known_yet_stop_the_check_only_if_they_differ(full, validator):
    graph, missing, _differs = fit(full, full, validator)
    assert graph["conversationSettings"] == full["conversationSettings"] and not missing
    live = copy.deepcopy(full)
    live["conversationSettings"]["voice"] = "marin"
    with pytest.raises(RuntimeError):
        fit(full, live, validator)


def without(graph):
    """Live before it had any tool."""
    graph = copy.deepcopy(graph) | {"tools": [], "mcpConnections": []}
    for agent in graph["agents"]:
        agent["capabilityAssignments"] = []
    return graph


def test_a_server_that_is_not_approved_takes_its_tools_with_it(full, offered):
    offered.reviewed = ApprovedCapabilities()
    graph, missing, differs = fit(full, without(full), offered)
    assert graph["tools"] == graph["mcpConnections"] == []
    assert not any(agent["capabilityAssignments"] for agent in graph["agents"])
    assert differs == []
    assert missing == [
        'The MCP server "Reviewed connection" isn\'t approved here. Used by agent-alpha.',
        'The tool "Public lookup" isn\'t approved here. Used by agent-alpha.',
    ]


def test_an_action_that_is_not_approved_is_left_out_with_who_uses_it(full, offered):
    action = full["mcpConnections"][0]["reviewedCapabilityCatalog"][0]
    full["mcpConnections"][0]["reviewedCapabilityCatalog"] += [
        action | {"actionName": "search"},
        action | {"actionName": "unused"},
    ]
    alpha = next(agent for agent in full["agents"] if agent["agentId"] == "agent-alpha")
    beta = next(agent for agent in full["agents"] if agent["agentId"] == "agent-beta")
    alpha["capabilityAssignments"][0]["permittedActionNames"] = ["search", "lookup"]
    beta["capabilityAssignments"] = [
        alpha["capabilityAssignments"][0]
        | {"agentId": "agent-beta", "permittedActionNames": ["search"]}
    ]
    graph, missing, _differs = fit(full, without(full), offered)
    (server,) = graph["mcpConnections"]
    assert [item["actionName"] for item in server["reviewedCapabilityCatalog"]] == ["lookup"]
    uses = {agent["agentId"]: agent["capabilityAssignments"] for agent in graph["agents"]}
    assert uses["agent-alpha"][0]["permittedActionNames"] == ["lookup"]
    assert uses["agent-beta"] == []
    assert missing == [
        'The action "search" of "Reviewed connection" isn\'t approved here. '
        "Used by agent-alpha, agent-beta.",
        'The action "unused" of "Reviewed connection" isn\'t approved here.',
    ]
    assert not offered.validate(graph, previous_revision=full, publishing=True)


def origin_of(graph):
    content = portable_digest(portable(graph))
    return DraftOrigin(environment="INT", revisionNumber=28, content=content)


def test_address_and_sign_in_always_come_from_this_environment(full, offered):
    """Also if the address of the file is approved here, but for another server."""
    here = copy.deepcopy(full)
    here["tools"][0]["approvedDestinationRef"] = "here-endpoint"
    here["mcpConnections"][0] |= {
        "approvedEndpointRef": "here-endpoint",
        "credentialRef": "secret://here",
    }
    here["mcpConnections"].append(
        full["mcpConnections"][0] | {"connectionId": "connection-two", "name": "Another"}
    )
    offered.reviewed = ApprovedCapabilities.from_reviewed(here)
    offered.destinations |= {"here-endpoint"}
    used = " This environment's is used."
    for live in (here, without(full)):
        graph, missing, differs = fit(full, live, offered)
        assert not origin_of(full).version(graph).changed
        assert graph["tools"] == here["tools"]
        assert graph["mcpConnections"] == here["mcpConnections"][:1]
        assert missing == []
        assert differs == [
            'The address of the MCP server "Reviewed connection" differs.' + used,
            'The sign-in of the MCP server "Reviewed connection" differs.' + used,
            'The address of the tool "Public lookup" differs.' + used,
        ]
    # The sign-in that live uses counts, not the one of the approved entry.
    here["mcpConnections"][0]["credentialRef"] = "secret://fixture-connection"
    graph, _missing, _differs = fit(full, here, offered)
    assert graph["mcpConnections"][0]["credentialRef"] == "secret://fixture-connection"


def with_docs(graph):
    """The graph with a server that an editor added in the console."""
    # The fixture gives the tools to the fourth agent, which is agent-alpha in its usual order.
    graph = graph | {"agents": graph["agents"][::-1]}
    graph = with_console_server(graph, search="Search the docs", fetch="Read a page")
    return graph | {"agents": graph["agents"][::-1]}


def test_a_server_from_the_console_travels_without_who_allowed_its_tools(full, offered):
    data = written(version(with_docs(full)), "INT")
    file = json.loads(data)
    server = file["configuration"]["mcpConnections"][-1]
    assert server["address"] == CONSOLE_ADDRESS and "approvedEndpointRef" not in server
    allowed = [action["allowed"] for action in server["reviewedCapabilityCatalog"]]
    assert allowed == [
        {"description": "Search the docs", "readOnly": True},
        {"description": "Read a page", "readOnly": True},
    ]
    assert b"editor-fixture" not in data and b"2027-01-02" not in data
    # Its values are the same everywhere, so there is nothing to compare.
    assert [len(file["environmentValues"][name]) for name in ("tools", "mcpConnections")] == [1, 1]
    assert read(data)[0]["changed"] is False


def test_such_a_server_comes_with_its_tools_if_it_is_allowed_here(full, offered):
    docs, here = with_docs(full), without(full)
    offered.console_servers = True
    graph, missing, differs = fit(docs, here, offered)
    assert missing == differs == []
    assert not origin_of(docs).version(graph).changed
    assert not offered.validate(graph, previous_revision=here, publishing=True)
    alpha = next(agent for agent in graph["agents"] if agent["agentId"] == "agent-alpha")
    assert len(alpha["capabilityAssignments"]) == 3
    # The same file always gives the same graph, so that the result of its check can be confirmed.
    assert fit(docs, here, offered)[0] == graph
    # Live already has it: nothing changes, also not who allowed the tools.
    graph, _missing, _differs = fit(docs, docs, offered)
    assert changed(docs, graph) == [] and graph["mcpConnections"] == docs["mcpConnections"]


@pytest.mark.parametrize("live", [without, with_docs], ids=["new here", "known here"])
def test_such_a_server_is_named_if_it_is_not_allowed_here(full, offered, live):
    offered.console_servers = False
    graph, missing, _differs = fit(with_docs(full), live(full), offered)
    assert len(graph["mcpConnections"]) == 1 and len(graph["tools"]) == 1
    # The tools are in the order of their IDs.
    assert (
        missing[0] == 'The MCP server "Synthetic docs" isn\'t approved here. Used by agent-alpha.'
    )
    assert sorted(missing[1:]) == [
        'The tool "fetch" isn\'t approved here. Used by agent-alpha.',
        'The tool "search" isn\'t approved here. Used by agent-alpha.',
    ]


def test_a_server_that_was_changed_by_hand_follows_the_rules_of_this_environment(full, offered):
    offered.console_servers = True
    file = parsed(with_docs(full))
    server = file["configuration"]["mcpConnections"][-1]
    for name, value in (
        ("credentialRef", "secret://fixture-connection"),
        ("approvedEndpointRef", "fixture-endpoint"),
    ):
        assert refusal(sealed(change(file, server | {name: value}))) == "file_damaged"
    action = server["reviewedCapabilityCatalog"][0]
    forged = action | {"allowed": action["allowed"] | {"allowedBy": "somebody"}}
    assert refusal(sealed(change(file, server | {"address": None}))) == "file_damaged"
    for broken in (forged, {key: action[key] for key in action if key != "allowed"}):
        catalog = [broken, *server["reviewedCapabilityCatalog"][1:]]
        found = refusal(sealed(change(file, server | {"reviewedCapabilityCatalog": catalog})))
        assert found == "file_damaged"
    for address in ("https://10.0.0.4/mcp", "http://docs.example.invalid/mcp"):
        other = sealed(change(file, server | {"address": address}))
        graph, _missing, _differs = fitted(*read(other), without(full), offered)
        issues = offered.validate(graph, previous_revision=without(full), publishing=True)
        assert "public_address" in {issue["rule_id"] for issue in issues}


def test_a_server_that_does_not_say_that_its_tools_only_read_is_named(full, offered):
    offered.console_servers = True
    docs = with_docs(full)
    del docs["mcpConnections"][-1]["reviewedCapabilityCatalog"][1]["allowed"]["readOnly"]
    _graph, missing, _differs = fit(docs, without(full), offered)
    assert missing == [
        'The MCP server "Synthetic docs" doesn\'t say whether these tools only read: fetch. '
        "Check that before you use this version."
    ]
    # An editor here has confirmed it already.
    assert fit(docs, docs, offered)[1] == []


def test_inputs_of_a_prepared_tool_can_not_make_the_check_slow(full, offered):
    offered.console_servers = True
    file = parsed(with_docs(full))
    tool = next(tool for tool in file["configuration"]["tools"] if tool["name"] == "search")
    tool["inputSchema"] = {"type": [{"k": number} for number in range(4000)]}
    graph, _missing, _differs = fitted(*read(sealed(file)), without(full), offered)
    started = time.perf_counter()
    issues = offered.validate(graph, previous_revision=without(full), publishing=True)
    assert "capability_review" in {issue["rule_id"] for issue in issues}
    assert time.perf_counter() - started < 1


def change(file, server):
    """A copy of the file with this last server."""
    file = copy.deepcopy(file)
    file["configuration"]["mcpConnections"][-1] = server
    return file


def test_a_later_field_of_a_server_leaves_only_that_server_out(full, offered):
    file = parsed(full)
    file["configuration"]["mcpConnections"][0]["url"] = "https://public.example"
    read_file, unknown = read(sealed(file))
    assert unknown == {"connection-one"} and read_file["changed"] is False
    graph, missing, _differs = fitted(read_file, unknown, full, offered)
    assert graph["tools"] == graph["mcpConnections"] == []
    line = 'The MCP server "Reviewed connection" isn\'t approved here. Used by agent-alpha.'
    assert missing[0] == line


def test_what_else_breaks_a_rule_stays_for_the_publish_check(full, offered):
    """A use of a tool that the file doesn't have is an error of the file, not missing here."""
    file = parsed(full)
    file["configuration"]["tools"] = []
    file["environmentValues"]["tools"] = {}
    graph, missing, _differs = fitted(*read(sealed(file)), full, offered)
    assert missing == []
    issues = offered.validate(graph, previous_revision=full, publishing=True)
    assert "assignment_reference" in {issue["rule_id"] for issue in issues}
