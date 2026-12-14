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

# A `uses` key in block style; the key itself may be quoted (`"uses": ...`).
USES_RE = re.compile(r"""^\s*(?:-\s+)?(["']?)uses\1:\s*["']?([^"'\s#]+)["']?\s*(#.*)?$""")
# Any other `uses` key, for example in a flow mapping (`- {uses: ...}`). Those forms aren't parsed,
# so they fail closed instead of passing unchecked.
# An unquoted key's colon is followed by whitespace (or ends the line or a flow item); after a quoted key,
# YAML also allows the value right after the colon (`{"uses":"..."}`).
USES_KEY_RE = re.compile(r"""(?:^|[\s{\[,])(?:uses\s*:(?=\s|$|[,\]}])|(["'])uses\1\s*:)""")
HEX_ESCAPE_RE = re.compile(r"\\(?:x[0-9a-fA-F]{2}|u[0-9a-fA-F]{4}|U[0-9a-fA-F]{8})")
VERBATIM_TAG_RE = re.compile(r"!<[^>\s]+>")
SHA_RE = re.compile(r"^[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+(?:/[^@\s]+)?@[0-9a-f]{40}$")
DOCKER_RE = re.compile(r"^docker://[^@\s]+@sha256:[0-9a-f]{64}$")
VERSION_COMMENT_RE = re.compile(r"^#\s*v?\d+(?:\.\d+)*\S*")


# A line that starts a block scalar (`run: |`, `- >-`): the more indented lines after it are text.
BLOCK_SCALAR_RE = re.compile(r"""(?:^\s*-\s+|:\s+)[|>][-+0-9]*\s*$""")


def _code(line: str) -> str:
    """The line as the fallback key search sees it: the YAML comment removed (a `#` at the start or after
    whitespace, outside quotes), verbatim tag contents removed, and quoted scalars blanked unless they
    are `uses` keys. Double-quoted keys may encode letters with numeric escapes. A quote inside plain text
    doesn't start a quoted scalar and is blanked, so quoted text in a plain value never reads as a key."""
    out, i, n = [], 0, len(line)
    plain, flow_depth = False, 0
    while i < n:
        ch = line[i]
        if ch == "#" and (i == 0 or line[i - 1].isspace()):
            break
        if plain and ch in "'\"":
            # Text inside a plain scalar, for example JSON in `run: echo '{"uses":"x"}'`: never a quoted key.
            out.append("_")
            i += 1
            continue
        if not plain and ch in "'\"":
            j, text = i + 1, []
            while j < n:
                if ch == '"' and line[j] == "\\" and j + 1 < n:
                    escape = HEX_ESCAPE_RE.match(line, j)
                    if escape:
                        codepoint = int(escape[0][2:], 16)
                        text.append(chr(codepoint) if codepoint <= 0x10FFFF else escape[0])
                        j = escape.end()
                    else:
                        text.append(line[j:j + 2])
                        j += 2
                    continue
                if line[j] == ch:
                    if ch == "'" and j + 1 < n and line[j + 1] == "'":
                        text.append("''")
                        j += 2
                        continue
                    break
                text.append(line[j])
                j += 1
            rest = line[j + 1:].lstrip()
            is_uses_key = rest.startswith(":") and "".join(text) == "uses"
            out.append(ch + ("uses" if is_uses_key else "") + ch)
            i = j + 1
            continue
        following = line[i + 1:i + 2]
        separated = not following or following.isspace()
        if not plain and ch in "[{":
            flow_depth += 1
        elif flow_depth and ch in ",]}":
            if ch != ",":
                flow_depth -= 1
            plain = False
        elif ch == ":" and (not plain or separated or (flow_depth and following in ",[]{}")):
            plain = False
        elif not plain and ch in "&!":
            # A node's anchor or tag (`- &checkout {...}`, `!!map {...}`) comes before its content and isn't
            # plain text, so a flow mapping after it is still parsed (#112).
            if ch == "!" and (tag := VERBATIM_TAG_RE.match(line, i)):
                # Flow delimiters inside a verbatim tag belong to its URI.
                out.append("!<>")
                i = tag.end()
                continue
            j = i + 1
            while j < n and not line[j].isspace() and line[j] not in ",[]{}":
                j += 1
            out.append(line[i:j])
            i = j
            continue
        elif not ch.isspace():
            # `-` and `?` are indicators only before a node and followed by separation.
            plain = plain or ch not in "-?" or not separated
        out.append(ch)
        i += 1
    return "".join(out)


def _key_column(line: str) -> int:
    """The column a block scalar's text must be indented beyond: the key's (after `- `), or the dash's
    for a bare `- |` item."""
    indent = len(line) - len(line.lstrip())
    rest = line.lstrip()
    if rest.startswith("-") and rest[1:2] in (" ", ""):
        inner = rest[1:].lstrip()
        if inner[:1] in ("|", ">"):
            return indent
        return indent + len(rest) - len(inner)
    return indent


def problems_in(text: str) -> list[tuple[int, str, str]]:
    found = []
    scalar_indent = None
    for lineno, line in enumerate(text.splitlines(), start=1):
        indent = len(line) - len(line.lstrip())
        if scalar_indent is not None:
            # Inside a block scalar (for example a `run: |` script), `uses:` is text, not a key.
            if not line.strip() or indent > scalar_indent:
                continue
            scalar_indent = None
        match = USES_RE.match(line)
        if not match:
            code = _code(line)
            if USES_KEY_RE.search(code):
                found.append((lineno, line.strip(), "write `uses:` as a block mapping key on its own line"))
            if BLOCK_SCALAR_RE.search(code):
                scalar_indent = _key_column(line)
            continue
        ref, comment = match.group(2), (match.group(3) or "").strip()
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
