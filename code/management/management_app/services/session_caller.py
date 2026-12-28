"""Let a model write a simulated caller from the test that an editor just had in Test Lab.

The runtime asks the model, with the limits and places of `services/judging.py`. The conversation
comes from the open page. Nothing of it or of the answer is stored or logged here.
"""

import asyncio
from typing import Any, Final

from management_app.adapters.judge_client import JudgeClient, JudgeFailed
from management_app.models.evaluation import (
    PERSONA_SUGGESTIONS,
    EvaluationRefused,
    dump,
    new_item_id,
    parse,
)
from management_app.services.evaluation import Actor
from management_app.services.judging import PERSON, Judging
from management_app.services.turn_judging import MAX_TURNS, OwnSessions

# From the click to the checked answer, also for the wait for a place and a second attempt.
WRITE_SECONDS: Final = 30


def _transcript(texts: list[list[str]]) -> list[dict[str, str]]:
    """The last turns as the runtime takes them; the greeting belongs to the first turn.

    `texts` has the greeting first, then for each turn the caller's words and the answers.
    """
    said = [{"speaker": "agent", "text": text} for text in (texts[0] if texts else [])]
    turns = texts[1:]
    if len(turns) > MAX_TURNS:
        said, turns = [], turns[-MAX_TURNS:]
    for turn in turns:
        said += [
            {"speaker": "agent" if number else "caller", "text": text}
            for number, text in enumerate(turn)
        ]
    said = [message for message in said if message["text"].strip()]
    speakers = [message["speaker"] for message in said]
    if "caller" not in speakers or "agent" not in speakers[speakers.index("caller") :]:
        raise EvaluationRefused("invalid")
    return said


def _checked(answer: dict[str, Any], channel: str) -> dict[str, Any]:
    """The caller without its judges, which the callers page chooses, or an unusable answer."""
    try:
        caller = parse("caller", answer | {"channel": channel, "judges": [new_item_id("judge")]})
    except EvaluationRefused:
        raise JudgeFailed("unusable_answer") from None
    content = dump(caller)
    del content["judges"]
    return content


class SessionCaller:
    def __init__(self, judging: Judging, client: JudgeClient, sessions: OwnSessions) -> None:
        self._judging, self._client, self._sessions = judging, client, sessions

    async def write(self, actor: Actor, session_id: str, texts: list[list[str]]) -> dict[str, Any]:
        """The content of a new caller, `EvaluationRefused` or `JudgeFailed`."""
        self._judging.require_editor(actor)
        mode = self._sessions.mode(session_id, actor.key)
        request = {
            "transcript": _transcript(texts),
            "personaValues": {key: list(values) for key, values in PERSONA_SUGGESTIONS.items()},
        }
        self._judging.count_try(actor)
        channel = "voice" if mode == "speech" else "text"
        try:
            async with asyncio.timeout(WRITE_SECONDS), self._judging.places.taken(trying=True):
                try:
                    return await self._ask(request, session_id, channel)
                except JudgeFailed as failure:
                    if failure.code != "unusable_answer":
                        raise
                return await self._ask(request, session_id, channel)
        except TimeoutError:
            raise EvaluationRefused("time_limit") from None

    async def _ask(self, request: dict[str, Any], session_id: str, channel: str) -> dict[str, Any]:
        answer = await self._client.written_caller(
            request, actor_id=PERSON, conversation_id=session_id
        )
        return _checked(answer, channel)
