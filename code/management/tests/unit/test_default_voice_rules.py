from management_app.services import default_prompts


def test_the_voice_answers_first_and_promises_nothing_early():
    for rule in (
        "- Give the answer first, in one or two short sentences, without lists, tables, links, "
        "code or markup.",
        '- Acknowledge in a few varied words ("Sure, one second.") only before a lookup or an '
        "action. Never twice in a row, nor when you can answer yourself.",
        "- Never promise a result, such as a transfer, before it is reported. If something is not "
        "possible, say so once with the best next step.",
    ):
        assert f"\n{rule}\n" in default_prompts.VOICE_INSTRUCTIONS
    for rule in (
        "- Give the answer first, usually in one or two short sentences. Do not open with a phrase "
        'such as "I\'ll check that".',
        "- Never announce a result, such as a transfer, before it is known. If something is not "
        "possible, say so once and offer the best next step.",
    ):
        assert f"\n{rule}\n" in default_prompts.VOICE_PLATFORM_RULES


def test_the_voice_reacts_first_and_mentions_checking_only_before_a_lookup():
    for rule in (
        "- React first to what the caller said, in a few fresh words, or start with the answer if "
        'you have it. Examples, not phrases to repeat: a problem "Oh no, a leak.", thanks '
        '"Gladly.", a yes-or-no or follow-up question only "Mm-hmm.", a number "Got it."',
        "- Mention checking only before a lookup or an action, now and then, never in two answers "
        "in a row.",
        "- Never promise or guess a result, such as a transfer, before it is reported. If "
        "something is not possible, say so once with the best next step.",
    ):
        assert f"\n{rule}\n" in default_prompts.VOICE_INSTRUCTIONS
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
- After asking a question, stay silent until the caller speaks or the application sends text. Do \
not repeat, rephrase or follow up.

Delegation policy:
"""
    assert policies in default_prompts.VOICE_INSTRUCTIONS
