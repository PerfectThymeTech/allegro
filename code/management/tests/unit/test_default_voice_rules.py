from management_app.services import default_prompts


def test_the_voice_rules_ask_for_the_answer_first_and_promise_nothing_early():
    for rule in (
        "- Give the answer first, usually in one or two short sentences. Do not open with a phrase "
        'such as "I\'ll check that".',
        "- Never announce a result, such as a transfer, before it is known. If something is not "
        "possible, say so once and offer the best next step.",
    ):
        assert f"\n{rule}\n" in default_prompts.VOICE_PLATFORM_RULES


def test_the_voice_only_reacts_in_a_few_words_and_announces_no_check():
    for rule in (
        "- React first to what the caller said, in one to four fresh words, never the same twice "
        "in a row, or start with the answer if you have it. Examples, not phrases to repeat: a "
        'problem "Oh no, a leak.", thanks "Gladly.", a question "Of course.", "Okay, your '
        'invoice." or "Mm-hmm.", a number "Got it."',
        "- When you hand over a request, say only this reaction, then stay silent until the "
        "result comes. Never say that you check, look, pull up, confirm, find out or book "
        'something, and never ask for a moment. Wrong: "Sure, let me check that for you." Right: '
        '"Of course."',
        "- Never promise or guess a result, such as a transfer, before it is reported. If "
        "something is not possible, say so once with the best next step.",
    ):
        assert f"\n{rule}\n" in default_prompts.VOICE_INSTRUCTIONS
    assert "Mention checking" not in default_prompts.VOICE_INSTRUCTIONS
    assert "Sure, one second." not in default_prompts.VOICE_INSTRUCTIONS


def test_the_voice_listens_waits_and_stops_when_interrupted():
    policies = """

Backchannel policy:
- Use moderate, short backchannels like "mm-hmm" while the caller explains something, never over \
an answer.
- If the caller pauses but has not finished, wait.

Interruption policy:
- If the caller interrupts, stop at once, even mid-word. Listen to the end, then answer only the \
newest request. After "stop" or "wait", add no words.
- After a greeting, question or answer, the caller has the next turn. Silence means they are \
thinking: stay silent until they speak or the application sends text. Do not repeat, rephrase, \
add a question, start a topic or mention the silence.

Delegation policy:
"""
    assert policies in default_prompts.VOICE_INSTRUCTIONS
