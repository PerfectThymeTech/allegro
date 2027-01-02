"""What the voice is told about the brand: its style and how names are said (feature 733)."""

import pytest

from caller_runtime.composition import LIVE_DELEGATION_SUFFIX, live_instructions
from caller_runtime.domain.ai_introduction import WORDS_LIMIT, voice_rule
from caller_runtime.domain.configuration import RevisionSnapshot
from caller_runtime.services.brand_voice import brand_block
from caller_runtime.services.delegation_update import BLOCK_BYTES, static_delegation_block
from caller_runtime.services.modality_defaults import VOICE_INSTRUCTIONS
from tests.unit.test_agent_composition import agents_for
from tests.unit.test_configuration_cache import rehashed, schema_two_one

STYLE = "Warm and calm, in short sentences."
NAMES = [
    {"word": "Allegro", "sayAs": "a-LEG-roh"},
    {"word": "Nuvia", "sayAs": "NOO-fia", "language": "German"},
    {"word": "NUVIA", "sayAs": "NOO-via"},
    {"word": "Nuvia", "sayAs": "noo-VYAH", "language": "French"},
]
STYLE_TEXT = f"""# Style of the brand
Speak like this: {STYLE}
It decides your tone, also where the text above names another one. It changes no rule: still stop \
when the caller interrupts, delegate as described and say that you are an AI."""
NAMES_TEXT = """# Names
Say these names as written in simple letters, with the stress on the part in capitals. \
Never spell them out or explain them:
"""
GERMAN_NAMES = '- "Nuvia": "NOO-fia"\n- "Allegro": "a-LEG-roh"'
# The room that the console keeps for the other parts of the instructions:
# `management_app/services/brand_voice.py` calculates with the same numbers.
RULES_BYTES, SENTENCES_BYTES, ENTRY_BYTES = 1400, 700, 112


def snapshot_of(document, **settings):
    document = schema_two_one(document, **settings)
    document["schemaVersion"] = "2.8.0"
    return RevisionSnapshot.validate(rehashed(document), etag='"brand"')


@pytest.mark.parametrize(
    ("settings", "language", "block"),
    [
        ({}, "English", ""),
        ({"speakingStyle": STYLE}, "English", STYLE_TEXT),
        ({"pronunciations": NAMES}, "German", NAMES_TEXT + GERMAN_NAMES),
        (
            {"pronunciations": NAMES},
            "English",
            NAMES_TEXT + '- "Allegro": "a-LEG-roh"\n- "NUVIA": "NOO-via"',
        ),
        ({"pronunciations": NAMES[1:2]}, "English", ""),
        (
            {"speakingStyle": STYLE, "pronunciations": NAMES},
            "German",
            f"{STYLE_TEXT}\n\n{NAMES_TEXT}{GERMAN_NAMES}",
        ),
        (
            {"pronunciations": [{"word": 'The "Ö" {style}', "sayAs": "the \\ OE"}]},
            "German",
            NAMES_TEXT + r'- "The \"Ö\" {style}": "the \\ OE"',
        ),
    ],
    ids=["neither", "style", "german", "english", "other-language", "both", "quotes"],
)
def test_the_text_of_the_brand_for_one_call(settings, language, block):
    assert brand_block(settings, language) == block


@pytest.mark.parametrize("updates", [False, True])
def test_the_brand_stands_between_the_fixed_rules_and_the_list_of_the_agents(
    runtime_revision_v2, updates
):
    options = {"language": "German", "delegation_updates": updates}
    own = {"voiceInstructions": "Synthetic voice instructions"}
    plain = live_instructions(snapshot_of(runtime_revision_v2(), **own), **options)
    branded = snapshot_of(runtime_revision_v2(), **own, speakingStyle=STYLE, pronunciations=NAMES)
    rules = f"Synthetic voice instructions{LIVE_DELEGATION_SUFFIX}\n{voice_rule()}"
    after = "" if updates else "\n\n" + static_delegation_block(branded)
    assert plain == rules + after
    assert live_instructions(branded, **options) == (
        f"{rules}\n\n{STYLE_TEXT}\n\n{NAMES_TEXT}{GERMAN_NAMES}{after}"
    )


def test_the_agents_get_neither_the_style_nor_the_names(runtime_revision_v2):
    plain = snapshot_of(runtime_revision_v2(), voice="marin")
    branded = snapshot_of(runtime_revision_v2(), speakingStyle=STYLE, pronunciations=NAMES)
    for mode in ("speech", "text"):
        before, after = agents_for(plain, mode), agents_for(branded, mode)
        assert {key: agent.instructions for key, agent in after.items()} == {
            key: agent.instructions for key, agent in before.items()
        }


def test_a_full_list_and_style_leave_the_list_of_the_agents_its_room(runtime_revision_v2):
    full = {
        "speakingStyle": "s" * 300,
        "pronunciations": [
            {"word": f"{number:02}" + "w" * 38, "sayAs": "s" * 60} for number in range(50)
        ],
    }
    document = runtime_revision_v2()
    for community in document["communities"]:
        community["routingDescription"] = "d" * 4096
    extra = document["communities"][-1]
    entry = next(item for item in document["agents"] if item["agentId"] == extra["entryAgentId"])
    for number in range(40):
        community, agent = f"extra-{number}", f"extra-entry-{number}"
        document["agents"].append(
            entry | {"agentId": agent, "communityId": community, "capabilityAssignments": []}
        )
        document["communities"].append(
            extra | {"communityId": community, "name": f"Extra {number}", "entryAgentId": agent}
        )
    branded = snapshot_of(document, **full, aiIntroduction="an AI assistant ".ljust(120, "é"))
    start = live_instructions(branded, language="Portuguese")
    scope = static_delegation_block(branded)
    assert BLOCK_BYTES - 200 < len(scope.encode("utf-8")) <= BLOCK_BYTES
    assert start.endswith("\n\n" + scope)
    assert len(start.encode("utf-8")) <= 16 * 1024


def test_the_reserved_room_covers_the_real_texts():
    longest = "an AI assistant ".ljust(WORDS_LIMIT, "é")
    rules = f"{LIVE_DELEGATION_SUFFIX}\n{voice_rule(longest)}"
    assert longest in rules and len(rules.encode("utf-8")) <= RULES_BYTES
    entry = {"word": "w" * 40, "sayAs": "s" * 60}
    one = brand_block({"speakingStyle": "s", "pronunciations": [entry]}, "English")
    two = brand_block(
        {"speakingStyle": "s", "pronunciations": [entry, entry | {"word": "x" * 40}]}, "English"
    )
    assert len(two) - len(one) <= ENTRY_BYTES
    sentences = len(f"\n\n{one}".encode()) - ENTRY_BYTES
    assert sentences <= SENTENCES_BYTES
    assert 16 * 1024 - (BLOCK_BYTES + 2) - RULES_BYTES - SENTENCES_BYTES == 10_186
    assert len(VOICE_INSTRUCTIONS.encode("utf-8")) + 300 + 50 * ENTRY_BYTES <= 10_186
