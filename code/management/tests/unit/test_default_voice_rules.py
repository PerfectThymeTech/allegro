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
