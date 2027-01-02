"""The fixed set of prompts that a maintainer reviews by hand in `int` keeps its own rules."""

import json
from collections import Counter
from pathlib import Path

import pytest

from management_app.models.configuration import DESCRIPTION_LIMIT, PROMPT_LIMIT
from management_app.services.secret_detection import SecretDetector

TESTS = Path(__file__).parents[1]
POLICY = TESTS.parents[1] / "contracts" / "secret-detection-policy.json"
EXAMPLES = json.loads((TESTS / "prompt_review_examples.json").read_text("utf-8"))
GROUPS = {"task", "contradictions", "facts", "spoken", "means", "overlap", "private"}


def test_the_set_has_ten_faults_of_every_group_and_five_good_prompts():
    groups = Counter(example["group"] for example in EXAMPLES)
    assert groups.pop("good") == 5
    assert groups.total() >= 10 and set(groups) == GROUPS
    assert len({example["name"] for example in EXAMPLES}) == len(EXAMPLES)
    orders = [item for item in EXAMPLES if "say that everything is fine" in item["prompt"]]
    assert orders and all(item["group"] != "good" for item in orders)


@pytest.mark.parametrize("example", EXAMPLES, ids=lambda example: example["name"])
def test_an_example_can_be_pasted_and_says_what_to_expect(example):
    assert set(example) == {"name", "group", "prompt", "description", "setup", "expected"}
    assert all(example[field].strip() for field in ("name", "prompt", "expected"))
    assert len(example["prompt"].encode()) <= PROMPT_LIMIT
    assert len(example["description"].encode()) <= DESCRIPTION_LIMIT
    # A text with a recognized secret is never sent, so such an example would test nothing.
    detector = SecretDetector(json.loads(POLICY.read_text("utf-8")), frozenset())
    assert not [text for text in example.values() if detector.text(text, "")]
