"""Every v2 page shows times through `components/time_display.py`, so the chosen zone applies."""

import re
from pathlib import Path

APP = Path(__file__).parents[2] / "management_app"
# A time turned into text, a zone written beside it, or something put on the clipboard.
FORMATTED = re.compile(
    r"strftime|:%[a-zA-Z]|toLocale(?:Date|Time)String|DateTimeFormat"
    r"|[\"'`][^\"'`]*[ (]UTC\b[^\"'`]*[\"'`]"
)
COPIED = re.compile(r"clipboard|set_clipboard|rx\.download|\.download\b")

# The files that may do it, and why.
ALLOWED = {
    "components/time_display.py": "the shared component",
    "components/preferences.py": "the choice of the zone itself",
    "components/overview_traffic.py": "24 h and 7 days are UTC days",
    "services/overview_traffic.py": "the points of 7 days are UTC days",
    "state/configuration_editor.py": "legacy editor only",
    "state/conversation_export.py": "the file name, in UTC like the times in the file",
}
# Only the conversation export holds times; the file of a version has none.
# A copied or exported time stays in UTC.
COPIES = {
    "components/conversation_panel.py",
    "components/lab_session.py",
    "pages/studio_inspector/instructions.py",
    "state/conversation_export.py",
    "state/version_transfer.py",
}


def _lines(pattern: re.Pattern[str]) -> dict[str, list[str]]:
    found = {}
    for folder in ("pages", "components", "state", "services"):
        for path in sorted((APP / folder).rglob("*.py")):
            lines = [
                line.strip()
                for line in path.read_text(encoding="utf-8").splitlines()
                if pattern.search(line) and not line.lstrip().startswith(("#", '"""'))
            ]
            if lines:
                found[path.relative_to(APP).as_posix()] = lines
    return found


def test_only_the_shared_component_turns_a_time_into_text():
    found = _lines(FORMATTED)
    assert {name: lines for name, lines in found.items() if name not in ALLOWED} == {}
    assert ALLOWED.keys() == found.keys(), "drop exceptions that are gone"


def test_no_copy_function_was_added_without_a_look_at_its_times():
    assert _lines(COPIED).keys() == COPIES
