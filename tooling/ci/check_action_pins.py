#!/usr/bin/env python3
"""Fail if a GitHub Actions `uses:` reference isn't pinned to an immutable ref.

Allowed forms:
  owner/repo[/path]@<40-hex commit SHA> # vX.Y.Z   (the version comment is required)
  ./local/action                                    (same repository)
  docker://image@sha256:<64-hex digest>

Scans .github/workflows/*.yml|yaml (including the compiled agentic workflow
locks, *.lock.yml), the agentic workflow sources (.github/workflows/*.md,
whose frontmatter can contain steps), and .github/actions/**/action.yml|yaml.
Usage: check_action_pins.py [paths...]
"""

from __future__ import annotations

import re
import sys
from pathlib import Path

USES_RE = re.compile(r"""^\s*(?:-\s+)?uses:\s*["']?([^"'\s#]+)["']?\s*(#.*)?$""")
SHA_RE = re.compile(r"^[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+(?:/[^@\s]+)?@[0-9a-f]{40}$")
DOCKER_RE = re.compile(r"^docker://[^@\s]+@sha256:[0-9a-f]{64}$")
VERSION_COMMENT_RE = re.compile(r"^#\s*v?\d+(?:\.\d+)*\S*")


def problems_in(text: str) -> list[tuple[int, str, str]]:
    found = []
    for lineno, line in enumerate(text.splitlines(), start=1):
        match = USES_RE.match(line)
        if not match:
            continue
        ref, comment = match.group(1), (match.group(2) or "").strip()
        if ref.startswith("./"):
            continue
        if DOCKER_RE.match(ref):
            continue
        if not SHA_RE.match(ref):
            found.append((lineno, ref, "pin to a full 40-character commit SHA"))
        elif not VERSION_COMMENT_RE.match(comment):
            found.append((lineno, ref, "add a trailing version comment, for example `# v1.2.3`"))
    return found


def default_files(root: Path) -> list[Path]:
    files = []
    for pattern in (".github/workflows/*.yml", ".github/workflows/*.yaml", ".github/workflows/*.md",
                    ".github/actions/**/action.yml", ".github/actions/**/action.yaml"):
        files.extend(sorted(root.glob(pattern)))
    return files


def main(argv: list[str]) -> int:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    files = [Path(p) for p in argv] or default_files(Path("."))
    failures = 0
    for path in files:
        for lineno, ref, hint in problems_in(path.read_text(encoding="utf-8")):
            print(f"::error file={path.as_posix()},line={lineno}::{ref}: {hint}")
            failures += 1
    if failures:
        print(f"{failures} unpinned action reference(s). Resolve the SHA with: "
              "gh api repos/<owner>/<repo>/commits/<tag> --jq .sha")
        return 1
    print(f"OK: all action references in {len(files)} file(s) are pinned to commit SHAs.")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
