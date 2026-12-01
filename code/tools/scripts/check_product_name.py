"""Product name guard (feature 008, SC-007): the old product name never comes back.

The product is called Allegro. This check fails when the old name, matched without regard to
case, appears in a tracked file outside `specs/` (the historical feature records) and
`docs/acceptance/` (the historical acceptance evidence). The old name is built from its parts, so
this script and its tests never contain it and need no exclusion. Output names only the file and
line, never the line's text.
"""

import json
import subprocess
import sys
from collections.abc import Iterable
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
OLD_NAME = ("Caller" + " " + "AI").casefold()
EXEMPT = ("specs/", "docs/acceptance/")


def findings(paths: Iterable[str], root: Path = ROOT) -> list[tuple[str, int]]:
    """(path, line number) of every line that holds the old name, outside the exempt folders."""
    found = []
    for path in paths:
        if path.startswith(EXEMPT):
            continue
        file = root / path
        if file.is_symlink() or not file.is_file():
            continue
        text = file.read_bytes().decode("utf-8", errors="replace")
        for number, line in enumerate(text.splitlines(), start=1):
            if OLD_NAME in line.casefold():
                found.append((path, number))
    return found


def tracked(root: Path = ROOT) -> list[str]:
    """Every file Git tracks; an empty list is a failure, not a clean result."""
    result = subprocess.run(
        ["git", "ls-files", "-z"], cwd=root, check=True, capture_output=True, timeout=30
    )
    paths = [path for path in result.stdout.decode("utf-8").split("\0") if path]
    if not paths:
        raise RuntimeError("no_tracked_files")
    return paths


def main() -> int:
    found = findings(tracked())
    for path, number in found:
        print(f"{path}:{number}: old product name")
    print(
        json.dumps(
            {
                "result": "product_name_found" if found else "product_name_clean",
                "lines": len(found),
            }
        )
    )
    return 1 if found else 0


if __name__ == "__main__":
    sys.exit(main())
