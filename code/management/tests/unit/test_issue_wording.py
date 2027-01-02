"""Every validation rule reads as a sentence that names the item and repeats no internal text."""

import ast
import copy
import inspect
import re

import pytest

from management_app.adapters import configuration_repository
from management_app.services import configuration_validation, secret_detection
from management_app.services.issue_wording import SENTENCES, named, sentences

# Where a rule is reported, if not at the first agent. `None` marks a rule about the whole graph.
PLACES = {
    "community_description_required": ("communities[0].routingDescription", "alpha"),
    "reserved_name": ("communities[0].name", "alpha"),
    "community_entry": ("communities[0].entryAgentId", "alpha"),
    "relationship_reference": ("relationships[0]", "agent-alpha → Alpha peer"),
    "unique_path": ("communityConnections[0]", "alpha → beta"),
    "lifecycle_path": ("relationships[0]", "agent-alpha → Alpha peer"),
    "foreign_direct_path": ("relationships[0]", "agent-alpha → Alpha peer"),
    "context_fields": ("communityConnections[0].allowedContextFields", "alpha → beta"),
    "community_connection_reference": ("communityConnections[0]", "alpha → beta"),
    "approved_destination": ("tools[0].approvedDestinationRef", "Public lookup"),
    "reviewed_actions": ("mcpConnections[0]", "Reviewed connection"),
    "public_address": ("mcpConnections[0]", "Reviewed connection"),
    "console_server": ("mcpConnections[0]", "Reviewed connection"),
    "input_schema": ("tools[0].inputSchema", "Public lookup"),
    "connection_reference": ("tools[0].mcpConnectionId", "Public lookup"),
    "secret_reference": ("mcpConnections[0].credentialRef", "Reviewed connection"),
    "conversation_voice": ("conversationSettings.voice", "Voice"),
    "conversation_limit": ("conversationSettings.maxOutputTokens", "Reply length limit"),
    "introduction_unclear": ("conversationSettings.aiIntroduction", None),
    "brand_entry": ("conversationSettings.pronunciations[0].word", None),
    "brand_twice": ("conversationSettings.pronunciations[0].word", None),
    "brand_count": ("conversationSettings.pronunciations", None),
    "brand_style": ("conversationSettings.speakingStyle", None),
    "brand_room": ("conversationSettings.pronunciations", None),
    "text_required": ("conversationSettings.voiceInstructions", "Voice instructions"),
    "platform_rules": ("conversationSettings.textPlatformRules", "Text platform rules"),
    "layout_reference": ("layout.agentsByCommunity[0][1].nodeId", None),
    "unique_position": ("layout.communities[0].nodeId", None),
    "connection_count": ("configuration", None),
    "snapshot_bytes": ("configuration", None),
    "batch_bytes": ("configuration", None),
    "approval": ("configuration", None),
    "quality_gate": ("configuration", None),
    "protected_role": ("agents", None),
    "protected_identity": ("agents", None),
    "unique_id": ("agents", None),
}


def rules() -> set[str]:
    """Every rule that these three modules can report, read from their code."""
    found = set(secret_detection.RULE_IDS) | set(configuration_validation.SETTING_RULES.values())
    constants = vars(configuration_validation)

    def add(node: ast.expr) -> None:
        if isinstance(node, ast.Constant) and isinstance(node.value, str):
            found.add(node.value)
        elif isinstance(node, ast.Name) and isinstance(constants.get(node.id), str):
            found.add(constants[node.id])

    for module in (configuration_validation, secret_detection, configuration_repository):
        for node in ast.walk(ast.parse(inspect.getsource(module))):
            if isinstance(node, ast.FunctionDef) and node.name == "relationship_rule":
                for answer in ast.walk(node):
                    if isinstance(answer, ast.Return) and answer.value:
                        add(answer.value)
            if not isinstance(node, ast.Call):
                continue
            if getattr(node.func, "attr", getattr(node.func, "id", "")) in ("reject", "issue"):
                for value in node.args[2:3]:
                    add(value)
                for keyword in node.keywords:
                    if keyword.arg == "rule":
                        add(keyword.value)
    return found | {"schema"}


@pytest.fixture
def graph(graph_v2, capability_graph):
    graph = copy.deepcopy(graph_v2)
    for section in ("tools", "mcpConnections"):
        graph[section] = capability_graph[section]
    graph["agents"][3]["capabilityAssignments"] = capability_graph["agents"][3][
        "capabilityAssignments"
    ]
    return graph


def test_every_rule_of_the_validator_has_its_own_sentence():
    found = rules()
    assert {"enabled_prompt", "foreign_direct_path", "secret_reference", "text_limit"} <= found
    assert found == set(SENTENCES)


@pytest.mark.parametrize("rule", sorted(SENTENCES))
def test_a_sentence_names_the_item_and_nothing_internal(graph, rule):
    path, name = PLACES.get(rule, ("agents[3].capabilityAssignments[0]", "agent-alpha"))
    if rule == "unique_name":
        path, graph["agents"][4]["name"] = "agents", "agent-alpha"
    (text,) = sentences([{"path": path, "rule_id": rule}], graph)
    assert name is None or f'"{name}"' in text
    assert re.fullmatch(r"[A-Z].+\. [A-Z].+\.", text), "a problem and what to do"
    assert "{" not in text and "[" not in text and not re.search(r"\w\.\w", text)
    assert "_" not in text and "tool-public" not in text and "connection-one" not in text


def test_unclear_words_for_being_an_ai_are_answered_with_words_that_count():
    from management_app.services.ai_introduction import says_ai

    issue = {"path": "conversationSettings.aiIntroduction", "rule_id": "introduction_unclear"}
    (text,) = sentences([issue], {})
    examples = re.findall(r'"([^"]+)"', text)
    assert "din AI-assistent" in examples and len(examples) == 6
    # "AI" counts only together with a word for assistant, and the sentence says so.
    assert [words for words in examples if not says_ai(words)] == ["AI"]


@pytest.mark.parametrize(
    ("rule", "expected"),
    [
        (
            "brand_entry",
            "Entry 4 of the pronunciation list can't be used. Write the word in at most 40 "
            "characters and how it is said in at most 60, each on one line.",
        ),
        (
            "brand_twice",
            "Entry 4 of the pronunciation list has the same word and language as an earlier one. "
            "Remove one of them.",
        ),
        (
            "bearer_token",
            "Entry 4 of the pronunciation list contains an access token. Remove it.",
        ),
    ],
)
def test_a_wrong_entry_of_the_pronunciation_list_is_named_by_its_number(rule, expected):
    issue = {"path": "conversationSettings.pronunciations[3].word", "rule_id": rule}
    assert sentences([issue], {}) == [expected]


def test_an_assignment_names_its_tool(graph):
    issue = {"path": "agents[3].capabilityAssignments[0]", "rule_id": "unreviewed_action"}
    assert 'the tool "Public lookup"' in sentences([issue], graph)[0]


def test_unknown_rules_paths_and_missing_names_get_the_general_sentence(graph):
    graph["agents"][0]["name"] = " "
    del graph["communities"][1]["name"]
    graph["relationships"][0]["targetAgentId"] = "agent-internal"
    expected = {
        ("agents[3].prompt", "new_rule"): (
            'Agent "agent-alpha": the prompt doesn\'t pass the checks. Correct it.'
        ),
        ("agents[0]", "new_rule"): "An agent doesn't pass the checks. Correct it.",
        ("agents[99]", "new_rule"): "An agent doesn't pass the checks. Correct it.",
        ("communities[1]", "new_rule"): "A community doesn't pass the checks. Correct it.",
        ("relationships[0]", "new_rule"): "A handover doesn't pass the checks. Correct it.",
        ("unknown.unknown", "new_rule"): "The configuration doesn't pass the checks. Correct it.",
        ("", "new_rule"): "The configuration doesn't pass the checks. Correct it.",
    }
    issues = [{"path": path, "rule_id": rule} for path, rule in expected]
    assert sentences(issues, graph) == list(dict.fromkeys(expected.values()))


def test_the_server_names_the_items_but_never_a_refused_name(validator, graph):
    refused = "Bearer " + "a" * 40
    graph["agents"][3]["name"] = refused
    issue = validator.validate(graph)[0]
    paths = ["agents[3].prompt", "agents[4].prompt", "relationships[0]", "communities", "schema"]
    issues = [issue, *({**issue, "path": path, "rule_id": "schema"} for path in paths)]
    results = named(issues, graph)
    assert [{**result, "name": ""} for result in results] == [{**i, "name": ""} for i in issues]
    assert [result.get("name") for result in results] == [
        None,
        None,
        graph["agents"][4]["name"],
        None,
        None,
        None,
    ]
    assert refused not in str(results)


def test_a_refused_name_is_never_repeated(validator, graph):
    refused = "Bearer " + "a" * 40
    graph["agents"][3]["name"] = refused
    issues = validator.validate(graph)
    assert any(issue["path"] == "agents[3].name" for issue in issues)
    # The handover that starts at this agent isn't named after it either.
    issues.append({**issues[0], "path": "relationships[0]", "rule_id": "unique_path"})
    texts = sentences(issues, graph)
    assert "An agent: the name contains an access token. Remove it." in texts
    assert refused not in " ".join(texts)


def test_a_graph_that_fails_its_schema_still_gives_sentences(validator, graph):
    graph["agents"][3]["name"] = 5
    graph["tools"] = "none"
    texts = sentences(validator.validate(graph), graph)
    assert "An agent: the name is missing or not valid. Correct it." in texts
    assert "The list of tools is missing or not valid. Correct it." in texts


@pytest.mark.parametrize(
    ("path", "name"),
    [
        ("conversationSettings.languageVoices.German", "Voice for German"),
        ("conversationSettings.expectedLanguage", "Expected language"),
    ],
)
def test_a_missing_voice_names_its_language(path, name):
    assert sentences([{"path": path, "rule_id": "conversation_voice"}]) == [
        f'The setting "{name}" isn\'t available. Choose another one in Channels.'
    ]
