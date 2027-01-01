"""Marks for sounds, such as "[lip smack]", that the voice service writes into the spoken words."""

# Only these (feature 674): "[inaudible]" and every other text in brackets stays.
SOUNDS = frozenset(
    (
        "lip smack",
        "lip smacks",
        "lip smacking",
        "smacks lips",
        "tongue click",
        "clicks tongue",
        "click",
        "sigh",
        "sighs",
        "sighing",
        "breath",
        "deep breath",
        "breathes",
        "breathing",
        "inhale",
        "inhales",
        "exhale",
        "exhales",
        "gasp",
        "gasps",
        "yawn",
        "yawns",
        "sniff",
        "sniffs",
        "cough",
        "coughs",
        "coughing",
        "sneeze",
        "sneezes",
        "throat clearing",
        "clears throat",
        "laugh",
        "laughs",
        "laughing",
        "laughter",
        "chuckle",
        "chuckles",
        "giggle",
        "giggles",
        "noise",
        "background noise",
    )
)
_LONGEST = max(map(len, SOUNDS))
# A piece can grow by the start of a mark that turned out to be none: "[" and at most a whole name.
HELD_LIMIT = 1 + _LONGEST


class SoundMarks:
    """Removes the marks from the words of one speaker, which arrive in pieces.

    Text goes out at once. Only an open bracket that can still become a mark waits for more."""

    def __init__(self) -> None:
        self._held = ""
        # Whether the words so far end with a space, or there are none yet.
        self._spaced = True
        self._drop_space = False

    def feed(self, piece: str) -> str:
        text, self._held = self._held + piece, ""
        words: list[str] = []
        while text:
            if self._drop_space:
                self._drop_space = False
                if text[0] == " ":
                    text = text[1:]
                    continue
            before, bracket, rest = text.partition("[")
            if before:
                words.append(before)
                self._spaced = before[-1].isspace()
            if not bracket:
                break
            name, closed, _ = rest[: _LONGEST + 1].partition("]")
            sound = name.lower().replace("-", " ")
            if closed and sound in SOUNDS:
                self._drop_space = self._spaced
                text = rest[len(name) + 1 :]
            elif not closed and any(known.startswith(sound) for known in SOUNDS):
                self._held = "[" + rest
                break
            else:
                words.append("[")
                self._spaced = False
                text = rest
        return "".join(words)
