import pytest

from caller_runtime.services.speech_parts import (
    ANSWER_NOTE,
    QUIET_HANDOVER,
    answer_parts,
    first_sentence,
    rest_begun,
    split_reply,
)


def _check(text: str, parts: list[str]) -> None:
    assert "".join(parts) == text
    assert all(part and len(part.encode("utf-8")) <= 500 for part in parts)


def test_short_reply_is_one_part_and_empty_reply_has_none():
    assert split_reply("Hello there.") == ["Hello there."]
    assert split_reply("") == []


def test_long_reply_prefers_sentence_ends():
    sentence = "This is a complete spoken sentence about the request. "
    text = sentence * 30
    parts = split_reply(text)
    _check(text, parts)
    assert len(parts) > 1
    assert all(part.endswith(". ") for part in parts[:-1])


def test_without_sentence_ends_it_cuts_at_whitespace():
    text = " ".join(["word"] * 300)
    parts = split_reply(text)
    _check(text, parts)
    assert all(part.endswith(" ") for part in parts[:-1])


def test_without_whitespace_it_cuts_at_code_point_boundaries():
    text = "ä" * 400 + "€" * 300
    parts = split_reply(text)
    _check(text, parts)
    assert len(parts) >= 3
    for part in parts:
        part.encode("utf-8").decode("utf-8")


@pytest.mark.parametrize(
    "text",
    [
        "Short. " * 200,
        "Line one\nLine two\n" * 80,
        "a" * 2048,
        "Mixed: ä€ 😀. " * 120,
        "Question? Answer! " * 100,
    ],
)
def test_every_part_is_bounded_and_joins_back(text):
    _check(text, split_reply(text))


def test_quiet_handover_is_an_instruction_that_says_nothing_about_waiting():
    assert QUIET_HANDOVER.startswith("Never read this message aloud. Do not ")
    assert not any(word in QUIET_HANDOVER for word in ("working", "received", "wait"))
    assert len(QUIET_HANDOVER.encode("utf-8")) <= 500


@pytest.mark.parametrize(
    "text", ["Short answer.", "a" * 2048, "ä€" * 400, "One sentence of the answer. " * 60]
)
def test_the_first_part_of_an_answer_leaves_room_for_the_fixed_text(text):
    parts = answer_parts(text)
    _check(text, parts)
    assert len((ANSWER_NOTE + parts[0]).encode("utf-8")) <= 500


def test_a_blank_answer_has_no_parts_and_leading_space_is_dropped():
    assert answer_parts(" \n ") == []
    assert answer_parts("\n Hello.") == ["Hello."]


def test_dropped_note_is_prefixed_capped_and_split_into_at_most_three_parts():
    from caller_runtime.services.speech_parts import dropped_note

    short = dropped_note("Your order ships tomorrow.")
    assert short == ["The rest of the earlier answer was not spoken: Your order ships tomorrow."]
    long = dropped_note("Another detail about the order follows here. " * 80)
    assert long[0].startswith("The rest of the earlier answer was not spoken: ")
    assert 1 <= len(long) <= 3
    assert all(part.strip() and len(part.encode("utf-8")) <= 500 for part in long)
    assert sum(len(part.encode("utf-8")) for part in long) <= 1500
    assert dropped_note("   ") == []
    unbroken = dropped_note("ä" * 2000)
    assert len(unbroken) == 3 and sum(len(p.encode("utf-8")) for p in unbroken) <= 1500


@pytest.mark.parametrize(
    ("first", "rest"),
    [
        ("", "Your order is on its way."),
        ("", "Your order is on its way. "),
        ("Your order is on its way. ", "It"),
        ("Your order has five words. ", "It arrives tomorrow."),
        # Fewer than five words go together with the second sentence, whatever its length.
        ("Four words are few. It arrives. ", "Bye."),
        ("Yes. No. ", "Your order is on its way."),
        ("", "Of course. It arrives tomorrow."),
        # Every end, with closing quotes and brackets.
        ("Is your order on its way? ", "Yes."),
        ("Your order is on its way! ", "Good."),
        ("Your order is on its way… ", "Good."),
        ("Your order is on its way... ", "Good."),
        ('He said "it is on its way." ', "Good."),
        ("Er sagte „es ist auf dem Weg.“ ", "Gut."),
        ("It is on its way (finally!) ", "Good."),
        ("Your order is on its way.\n\n", "It arrives."),
        # Not an end: a number or one letter before the full stop, or a lower-case next letter.
        ("Es kommt am 3. Januar bei Ihnen an. ", "Gut."),
        ("Bringen Sie bitte etwas mit, z. B. Ihren Ausweis. ", "Danke."),
        ("Your order is on its way, approx. two days from here. ", "Good."),
        # A full stop in front of a digit isn't one either, but another mark is.
        ("Ich habe Ihre Bestellung Nr. 4711 vor mir liegen. ", "Gut."),
        ("Ihr Paket kommt in ca. 3 Tage bei Ihnen an. ", "Gut."),
        ("Do you want to change your order? ", "3 parts are missing."),
        ("", "Your order costs exactly 30. Then"),
        # A line break alone isn't one either.
        ("", "Your order has these parts\n- One lamp\n- Two chairs"),
        ("", "Please do these two things now:\n1. Open the app\n2. Sign in"),
    ],
)
def test_the_first_sentence_is_complete_once_the_next_one_begins(first, rest):
    text = first + rest
    assert first_sentence(text) == first
    # Written letter by letter, it is found once and never changes.
    found = [first_sentence(text[:length]) for length in range(len(text) + 1)]
    assert found == [""] * (len(first) + 1) + [first] * len(rest) if first else not any(found)


@pytest.mark.parametrize(
    ("said", "begun"),
    [
        ("", False),
        ("Your order left", False),
        ("Your order left the warehouse this morning.", False),
        ("Okay. Your order left", False),
        ("Your order left the warehouse this morning. It", True),
        # Interrupted in the first sentence, GPT-Live goes on with the rest.
        ("Your order left It arrives to", False),
        ("Your order left. It arrives tomorrow", True),
        ("your order LEFT - it arrives, tomorrow", True),
        # In doubt it has begun: other words for the same sentence, or a text without spaces.
        ("The parcel that you have ordered is on its way", True),
        (
            "ご注文の商品は今朝倉庫を出ましたので明日の午前中にはお届けできる予定です。どうぞよろしく",
            True,
        ),
    ],
)
def test_the_rest_has_begun_with_its_first_words_or_more_words_than_the_first_sentence(said, begun):
    first, rest = "Your order left the warehouse this morning. ", "It arrives tomorrow before noon."
    assert rest_begun(said, first, rest) is begun
