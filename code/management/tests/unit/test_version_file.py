"""The file of an exported version: what it holds, and that it never varies."""

import copy
import hashlib
import json
import re
import subprocess
from pathlib import Path

import pytest

from management_app.adapters.configuration_repository import verified_revision
from management_app.models.capabilities import ConfigurationModel
from management_app.models.configuration import ConfigurationGraph
from management_app.services.configuration_validation import encoded
from management_app.services.version_file import written

GUIDE = Path(__file__).resolve().parents[4] / "docs/version-file.md"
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
    graph = capability_graph | {"schemaVersion": "2.6.0"}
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
    assert (file["formatVersion"], file["environment"], file["revisionNumber"]) == (1, "INT", 28)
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
            "reviewedCapabilityCatalog",
        },
        "ReviewedCapability": {
            "actionName",
            "inputSchema",
            "outputAllowlist",
            "effect",
            "classification",
        },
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
