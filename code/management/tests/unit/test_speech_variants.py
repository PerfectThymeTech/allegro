"""Which variants of spoken cases a job makes, how they are called and how their noise sounds."""

from array import array
from collections import Counter
from copy import deepcopy

import pytest
from pydantic import ValidationError

from management_app.models.evaluation import Dataset, EvaluationRefused, dump, parse
from management_app.models.evaluation_speech import NOISES, SpeechChoice
from management_app.services import evaluation_speech
from management_app.services.caller_background import NAMES, noise_steps
from management_app.services.evaluation_speech import new_cases, offered, with_noise
from tests.evaluation_double import DATASET

CLIP = {"id": f"clip-{1:032x}", "durationMs": 1000, "digest": "a" * 64}
CHOICE = SpeechChoice(
    kind="variants",
    voices=["Coral", "Ash"],
    speeds=["slow", "fast"],
    noises=["No noise", "Street"],
    per_case=4,
)


def spoken(*names, **fields):
    source = DATASET["cases"][0] | {"channel": "voice", "clip": CLIP}
    return parse(
        "dataset", DATASET | {"cases": [source | {"name": name} | fields for name in names]}
    )


def after(dataset, choice):
    """The dataset with the variants that the job adds."""
    content = dump(dataset)
    taken = {case["name"] for case in content["cases"]}
    for case in new_cases(dataset, choice):
        name = evaluation_speech._name(case, taken)
        taken.add(name)
        content["cases"].append(dump(case.source) | {"name": name, "variant": True})
    return parse("dataset", content)


def test_variants_are_spread_evenly_and_never_repeat():
    voices = SpeechChoice(kind="variants", voices=["Coral", "Ash", "Echo"], per_case=2)
    for choice in (CHOICE, CHOICE.model_copy(update={"per_case": 8}), voices):
        found = new_cases(spoken("One"), choice)
        assert len({case.label for case in found}) == choice.per_case == len(found)
        for part in ("voice", "speed", "noise"):
            counts = Counter(getattr(case, part) for case in found).values()
            assert max(counts) - min(counts) <= 1
    content = dump(spoken("One", "Two"))
    content["cases"][1]["turns"] = ["Another text."]
    both = new_cases(parse("dataset", content), voices)
    assert Counter(case.voice for case in both) == {"Coral": 2, "Ash": 1, "Echo": 1}


@pytest.mark.parametrize("renamed", [False, True])
@pytest.mark.parametrize("originals", [["One"], ["One", "One again"]])
def test_an_earlier_variant_is_not_made_again_and_is_no_source(renamed, originals):
    choice = CHOICE.model_copy(update={"per_case": 4 // len(originals)})
    first = after(spoken(*originals), choice)
    if renamed:
        content = dump(first)
        content["cases"][0]["name"] = "Another name"
        first = parse("dataset", content)
    assert offered(first, choice).possible == choice.per_case
    second = after(first, choice)
    labels = [case.name.split(" · ")[1] for case in second.cases[len(originals) :]]
    assert len(labels) == len(set(labels)) == 8
    offer = offered(second, choice)
    assert (offer.cases, offer.possible, offer.problem) == (0, 0, "too_many_variants")
    accent = choice.model_copy(update={"accent": "Scottish"})
    assert offered(second, accent).possible == 8 // len(originals)


@pytest.mark.parametrize("accents", [("Southern", "Southern (2)"), ("Southern (2)", "Southern")])
def test_a_number_in_an_accent_is_no_counter_of_a_name(accents):
    made, other = (CHOICE.model_copy(update={"accent": name, "per_case": 8}) for name in accents)
    # These names are the same once they are shortened, so the second one gets a counter.
    content = dump(spoken("N" * 127 + "A", "N" * 127 + "B"))
    content["cases"][1]["turns"] = ["Another text."]
    dataset = after(parse("dataset", content), made)
    assert sum(" (2) · " in case.name for case in dataset.cases) == 8
    assert [offered(dataset, choice).possible for choice in (made, other)] == [0, 8]


def test_an_accent_is_no_end_of_another_label():
    accent = "A · Coral, normal, no noise"
    plain = SpeechChoice(kind="variants", voices=["Coral"])
    dataset = after(spoken("One"), plain.model_copy(update={"accent": accent}))
    assert dataset.cases[1].name == f"One · Coral, normal, no noise, {accent.replace('·', '-')}"
    assert offered(dataset, plain).possible == 1


@pytest.mark.parametrize(
    ("dataset", "changed", "expected"),
    [
        (spoken("One"), {}, (4, 1, "", 8)),
        (spoken("One"), {"per_case": 9}, (8, 1, "too_many_variants", 8)),
        (spoken("One", variant=True), {}, (0, 0, "no_cases", 0)),
        (parse("dataset", DATASET), {}, (0, 0, "no_cases", 0)),
        (spoken(*map(str, range(41)), turns=["A"]), {}, None),
        (spoken("One", turns=["A" * 2000] * 5), {"speeds": ["slow"]}, (4, 56, "too_long", 4)),
    ],
)
def test_the_offer_says_how_many_cases_and_why_not(dataset, changed, expected):
    if expected is None:
        dataset = Dataset.model_construct(
            **dict(dataset)
            | {
                "cases": [
                    case.model_copy(update={"turns": [f"Text {index}"]})
                    for index, case in enumerate(dataset.cases)
                ]
            }
        )
        expected = (164, 2, "too_many", 8)
    offer = offered(dataset, CHOICE.model_copy(update=changed))
    assert (offer.cases, offer.minutes, offer.problem, offer.possible) == expected


@pytest.mark.parametrize(
    ("channels", "texts"), [(["voice", "text", "voice", "both"], ["1", "3"]), (["voice"], [])]
)
def test_a_case_for_voice_is_no_text_case_also_without_a_clip(channels, texts):
    cases = [
        DATASET["cases"][0] | {"name": str(index), "channel": channel}
        for index, channel in enumerate(channels)
    ]
    dataset, choice = parse("dataset", DATASET | {"cases": cases}), SpeechChoice(voices=["Coral"])
    assert [case.source.name for case in new_cases(dataset, choice)] == texts
    offer = offered(dataset, choice)
    assert (offer.cases, offer.problem) == (len(texts), "" if texts else "no_cases")


def test_a_long_name_keeps_the_differences():
    choice = CHOICE.model_copy(update={"accent": "Accent " * 25, "noises": ["Train, light noise"]})
    for case in after(spoken("N" * 128), choice).cases[1:]:
        assert len(case.name) == 128 and case.name.startswith("NNN")
        assert case.name.endswith(", Train, light noise, " + ("Accent " * 6)[:40].strip())


def test_the_mark_needs_a_clip_and_older_cases_keep_their_form():
    for dataset in (DATASET, dump(spoken("One")), dump(spoken("One", variant=True))):
        assert dump(parse("dataset", deepcopy(dataset))) == dataset
    assert "variant" not in str(dump(spoken("One")))
    text = DATASET["cases"][0] | {"variant": True}
    for case in (text, dump(spoken("One").cases[0]) | {"variant": False}):
        with pytest.raises(EvaluationRefused, match="invalid"):
            parse("dataset", DATASET | {"cases": [case]})
    with pytest.raises(ValidationError):
        SpeechChoice(voices=["Coral"], speeds=["slow"])


def test_the_noise_is_heard_in_the_whole_clip_and_keeps_its_length():
    assert NOISES == ("No noise", *NAMES) and not noise_steps("No noise")
    for name in NAMES:
        steps = noise_steps(name)
        # Longer than the sound, and not a whole number of steps.
        silence = bytes(len(b"".join(steps)) + len(steps[0]) + 10)
        heard = with_noise(silence, steps)
        assert len(heard) == len(silence)
        assert any(array("h", heard[:4800])) and any(array("h", heard[-10:]))
