"""The one question before a silent voice call ends (feature 584).

When the idle limit is reached, the runtime first has GPT-Live ask whether the caller is still
there and goes on listening. Only when the caller stays silent for another idle limit does the
goodbye come (`session_end.py`). The question is an application constant that GPT-Live says in the
conversation's language: no caller or model text reaches it.
"""

from typing import Final, Literal

QUESTION: Final = (
    "The caller has not said anything for a while. Ask whether they are still there. Say it in "
    "one short sentence, in the language of the conversation, and then wait for their answer."
)
QUESTION_SEND_SECONDS: Final = 1.0
Step = Literal["ask", "goodbye"]


class IdleQuestion:
    """What a voice call does about a silent caller."""

    def __init__(self) -> None:
        self.asked = False

    def caller(self) -> None:
        """Counted words of the caller: the next silence gets a question of its own."""
        self.asked = False

    def look(self, *, reached: bool) -> Step | None:
        """The next step, or None. `reached`: the idle limit passed while the caller could speak.

        A question counts as asked from here on, so a call also ends when it can't be sent.
        """
        if not reached:
            return None
        if self.asked:
            return "goodbye"
        self.asked = True
        return "ask"
