"""Reject private feed URLs and relocate unchanged locks against verified public metadata.

`index` checks the active staged snapshot. `outbound` reads Git pre-push updates from stdin
and checks the complete history to be published, without consulting remote-tracking refs.
`candidate` verifies the event checkout, checks the introduced range and scans its full ancestry.
`check --require-complete` also requires complete ancestry and scans every reachable blob.
`check` (the default) scans the working files, Git index and locally available history for
private feed URLs. It reports fixed diagnostics, never matching values. `relocate` rewrites the
Python and frontend lock files that were resolved through a private mirror so they point at the
public registries, but only when every artifact hash and size matches the public metadata; a
mismatch stops the run instead of editing the lock. `frontend` restores just the frontend lock,
and `inventory` lists the registry packages that the locks name. Public origins must be exactly
`https` on the expected host, with no credentials, port, query or fragment.
"""

import argparse
import base64
import io
import json
import os
import re
import subprocess
import sys
import tomllib
from collections.abc import Sequence
from pathlib import Path
from urllib.parse import unquote, urlsplit

ROOT = Path(__file__).resolve().parents[3]
PROJECTS = ("backend", "management", "tools")
URLS = re.compile(r"https?://[^\s\x00\"'<>`]+", re.IGNORECASE)
OBJECT_ID = re.compile(rb"(?:[0-9a-f]{40}|[0-9a-f]{64})")
MAX_BATCH_BYTES = 16 * 1024 * 1024
MAX_PUSH_BYTES = 1024 * 1024
INVALID = "publication_input_invalid: correct the input and retry"
UNAVAILABLE = "publication_git_check_unavailable: restore Git and retry"
INCOMPLETE = "publication_history_incomplete: run git fetch --refetch --no-filter origin and retry"
SHALLOW = "publication_history_incomplete: run git fetch --unshallow origin and retry"


class PublicationError(Exception):
    """A fixed diagnostic safe to report at the CLI boundary."""


class PublicationParser(argparse.ArgumentParser):
    def error(self, message: str):
        raise PublicationError(INVALID)


def git(root: Path, *args: str, data: bytes = b"", failure: str = UNAVAILABLE) -> bytes:
    """Read local objects only, including when invoked in a partial clone or Git hook."""
    try:
        result = subprocess.run(
            ["git", *args],
            cwd=root,
            env={**os.environ, "GIT_NO_LAZY_FETCH": "1", "GIT_NO_REPLACE_OBJECTS": "1"},
            input=data,
            capture_output=True,
            check=True,
            timeout=30,
        )
    except subprocess.CalledProcessError as exc:
        if args[0] == "grep" and exc.returncode == 1:
            return b""
        raise PublicationError(failure) from None
    except OSError, subprocess.TimeoutExpired:
        raise PublicationError(UNAVAILABLE) from None
    return result.stdout


def object_id(value: bytes) -> bytes:
    if not OBJECT_ID.fullmatch(value) or not value.strip(b"0"):
        raise PublicationError(INVALID)
    return value


def nul_records(output: bytes) -> list[bytes]:
    records = output.split(b"\0")
    if records.pop():
        raise PublicationError(INVALID)
    return records


def object_sizes(root: Path, ids: Sequence[bytes], kind: bytes) -> list[int]:
    if not ids:
        return []
    request = b"".join(object_id(oid) + b"\n" for oid in ids)
    lines = git(root, "cat-file", "--batch-check", data=request).splitlines()
    if len(lines) != len(ids):
        raise PublicationError(INVALID)
    sizes = []
    for oid, line in zip(ids, lines, strict=True):
        if line == oid + b" missing":
            raise PublicationError(INCOMPLETE)
        fields = line.split()
        if len(fields) != 3 or fields[:2] != [oid, kind] or not fields[2].isdigit():
            raise PublicationError(INVALID)
        sizes.append(int(fields[2]))
    return sizes


def first_private_blob(root: Path, ids: Sequence[bytes]) -> bytes | None:
    """Bound each batch before requesting content, and frame binary blobs by byte count."""
    sizes = object_sizes(root, ids, b"blob")
    start = 0
    while start < len(ids):
        end = start
        remaining = MAX_BATCH_BYTES
        while end < len(ids) and sizes[end] + 96 <= remaining:
            # Include the object ID, type, size and delimiters even for empty blobs.
            remaining -= sizes[end] + 96
            end += 1
        if end == start:
            raise PublicationError(INVALID)
        request = b"\n".join(ids[start:end]) + b"\n"
        stream = io.BytesIO(git(root, "cat-file", "--batch", data=request, failure=INCOMPLETE))
        for i in range(start, end):
            header = ids[i] + b" blob " + str(sizes[i]).encode() + b"\n"
            if stream.readline() != header:
                raise PublicationError(INCOMPLETE)
            content = stream.read(sizes[i])
            if stream.read(1) != b"\n":
                raise PublicationError(INCOMPLETE)
            if has_private_origin(content):
                return ids[i]
        if stream.read(1):
            raise PublicationError(INVALID)
        start = end
    return None


def require_complete(root: Path, commits: Sequence[bytes] | None = None) -> None:
    if commits is not None:
        object_sizes(root, commits, b"commit")
    shallow = git(root, "rev-parse", "--is-shallow-repository").strip()
    if shallow == b"true":
        raise PublicationError(SHALLOW)
    if shallow != b"false":
        raise PublicationError(UNAVAILABLE)

    git(
        root,
        "rev-list",
        "--objects",
        "--quiet",
        "--missing=error",
        "--all" if commits is None else "--stdin",
        data=b"" if commits is None else b"\n".join(commits) + b"\n",
        failure=INCOMPLETE,
    )


def first_introduction(root: Path, tips: Sequence[str], exclude: Sequence[str] = ()) -> str | None:
    """Find the first introducing commit, never treating an incomplete range as clean."""
    if not tips:
        raise PublicationError(INVALID)
    commits = [object_id(value.encode()) for value in (*tips, *exclude)]
    # Prove both sides complete before excluding even a single destination ancestor.
    require_complete(root, commits)
    return _scan_range(root, tips, exclude)


def _scan_range(root: Path, tips: Sequence[str], exclude: Sequence[str]) -> str | None:
    """Scan validated commits after the caller has proved ancestry is complete."""
    # Compare merges to parent one, but visit all parents. Ignore deletions, not reverts' history.
    revisions = [*tips, *("^" + value for value in exclude)]
    changes = git(
        root,
        "log",
        "--format=%H",
        "--raw",
        "--no-abbrev",
        "--no-renames",
        "--root",
        "--topo-order",
        "--reverse",
        "--diff-merges=first-parent",
        "--diff-filter=AMT",
        "--no-color",
        "--no-notes",
        "--no-show-signature",
        "-r",
        "-z",
        "--stdin",
        data=("\n".join(revisions) + "\n").encode(),
        failure=INCOMPLETE,
    )
    introductions: dict[bytes, bytes] = {}
    commit = None
    records = iter(nul_records(changes))
    for record in records:
        if not record.lstrip(b"\r\n").startswith(b":"):
            commit = object_id(record)
            continue
        fields = record.split()
        if commit is None or len(fields) != 5 or not next(records, None):
            raise PublicationError(INVALID)
        if fields[1] not in (b"100644", b"100755", b"120000"):
            raise PublicationError(INVALID)
        introductions.setdefault(object_id(fields[3]), commit)
    match = first_private_blob(root, list(introductions))
    return introductions[match].decode() if match is not None else None


def public_url(value: str, host: str) -> str:
    parsed = urlsplit(value)
    if (
        parsed.scheme != "https"
        or parsed.hostname != host
        or parsed.username is not None
        or parsed.password is not None
        or parsed.port not in (None, 443)
        or parsed.query
        or parsed.fragment
    ):
        raise ValueError("nonpublic_package_origin")
    return value


def has_private_origin(content: bytes) -> bool:
    for match in URLS.finditer(content.decode("utf-8", errors="replace")):
        value = match.group()
        try:
            host = (urlsplit(value).hostname or "").lower()
        except ValueError:
            # A malformed URL must not hide a private feed: fall back to the raw authority.
            host = value.partition("://")[2].split("/", 1)[0].lower()
        if "feedproxy" in host or ".pkgs." in host:
            return True
    return False


def path_prefix(name: str) -> str:
    safe = re.fullmatch(r"[A-Za-z0-9._/-]+", name) and not re.search(
        r"feedproxy|\.pkgs\.", name, re.IGNORECASE
    )
    return f"{name}: " if safe else ""


def check_index(root: Path) -> None:
    """Read stage-zero blob IDs from the active index, never paths on disk."""
    args = ("ls-files", "--stage", "--full-name", "-z")
    snapshot = git(root, *args)
    paths: dict[bytes, bytes] = {}
    for record in nul_records(snapshot):
        header, _, path = record.partition(b"\t")
        fields = header.split()
        if not path or len(fields) != 3 or fields[2] != b"0":
            raise PublicationError(INVALID)
        if fields[0] not in (b"100644", b"100755", b"120000"):
            raise PublicationError(INVALID)
        paths.setdefault(object_id(fields[1]), path)
    match = first_private_blob(root, list(paths))
    if match is not None:
        prefix = path_prefix(paths[match].decode("utf-8", errors="replace"))
        raise PublicationError(
            f"{prefix}publication_index_contains_private_origin: correct and re-stage the file"
        )
    if git(root, *args) != snapshot:
        raise PublicationError(INVALID)


def push_commits(root: Path, ids: Sequence[bytes]) -> dict[bytes, str]:
    """Peel annotated tags and reject non-commit targets before walking history."""
    request = b"".join(object_id(oid) + b"^{}\n" for oid in ids)
    lines = git(root, "cat-file", "--batch-check", data=request).splitlines()
    if len(lines) != len(ids):
        raise PublicationError(INVALID)
    commits = {}
    for oid, line in zip(ids, lines, strict=True):
        if line.endswith(b" missing"):
            raise PublicationError(INCOMPLETE)
        fields = line.split()
        if len(fields) != 3 or fields[1] != b"commit":
            raise PublicationError(INVALID)
        commits[oid] = object_id(fields[0]).decode()
    return commits


def check_outbound(root: Path, data: bytes) -> None:
    """Only the advertised old ID of each update establishes its exclusion boundary."""
    if not data:
        return  # Git can invoke pre-push with no updates.
    if len(data) > MAX_PUSH_BYTES or not data.endswith(b"\n"):
        raise PublicationError(INVALID)
    algorithm = git(root, "rev-parse", "--show-object-format").strip()
    width = {b"sha1": 40, b"sha256": 64}.get(algorithm)
    if not width:
        raise PublicationError(UNAVAILABLE)
    zero = b"0" * width
    updates: dict[bytes, set[bytes]] = {}
    ids: set[bytes] = set()
    for line in data[:-1].split(b"\n"):
        fields = line.split(b" ")
        if len(fields) != 4 or re.search(rb"[\x00-\x1f\x7f]", line):
            raise PublicationError(INVALID)
        local, new, remote, old = fields
        if not local or not remote.startswith(b"refs/") or len(new) != width or len(old) != width:
            raise PublicationError(INVALID)
        git(root, "check-ref-format", os.fsdecode(remote), failure=INVALID)
        if new == zero:
            if local != b"(delete)":
                raise PublicationError(INVALID)
            object_id(old)
            continue
        if local == b"(delete)":
            raise PublicationError(INVALID)
        ids.add(object_id(new))
        if old != zero:
            ids.add(object_id(old))
        updates.setdefault(old, set()).add(new)

    if not updates:
        return
    commits = push_commits(root, sorted(ids))
    for old, tips in updates.items():
        exclude = [] if old == zero else [commits[old]]
        match = first_introduction(root, [commits[tip] for tip in sorted(tips)], exclude)
        if match:
            raise PublicationError(history_diagnostic(match))


def history_diagnostic(commit: str | None = None) -> str:
    position = f": {commit}" if commit is not None else ""
    return (
        f"publication_history_contains_private_origin{position} "
        "see docs/security.md#package-origin-recovery"
    )


def candidate_introduction(root: Path) -> str | None:
    def event_id(key: str) -> str:
        return object_id(os.environ.get(key, "").encode()).decode()

    event = os.environ.get("GITHUB_EVENT_NAME")
    sha = event_id("GITHUB_SHA")
    tested = event_id("PUBLICATION_MERGE") if event == "workflow_dispatch" else sha
    if git(root, "rev-parse", "--verify", "HEAD", failure=INCOMPLETE).strip() != tested.encode():
        raise PublicationError(INVALID)

    # Never filter or delete unrelated refs to make the all-ref check pass.
    if event == "push":
        if os.environ.get("GITHUB_REF") != "refs/heads/main":
            raise PublicationError(INVALID)
        allowed = {tested}
    elif event in ("pull_request", "workflow_dispatch", "merge_group"):
        base = event_id("PUBLICATION_BASE")
        head = event_id("PUBLICATION_HEAD")
        if event != "pull_request" and head != sha:
            raise PublicationError(INVALID)
        allowed = {tested, base, head}
    else:
        raise PublicationError(INVALID)

    refs = git(root, "for-each-ref", "--format=%(objectname)").splitlines()
    if any(object_id(ref).decode() not in allowed for ref in refs):
        raise PublicationError(INVALID)

    if event == "push":
        return first_introduction(root, [tested])
    require_complete(root, [value.encode() for value in allowed])
    if event == "merge_group":
        git(root, "merge-base", "--is-ancestor", base, tested, failure=INVALID)
    else:
        parents = git(root, "show", "-s", "--format=%P", tested, failure=INCOMPLETE).split()
        if len(parents) != 2 or parents[1] != head.encode():
            raise PublicationError(INVALID)
        # The event can record an older main than the test merge uses. Scan from the
        # actual first parent, but only if it descends from the recorded base.
        first = object_id(parents[0]).decode()
        git(root, "merge-base", "--is-ancestor", base, first, failure=INVALID)
        base = first
    # For a verified two-parent test merge, base..tested is exactly base..head
    # plus the merge resolution. Parent-first traversal reports the original SHA.
    return _scan_range(root, [tested], [base])


def check_paths(paths: list[Path], root: Path) -> int:
    failed = False
    for path in paths:
        if (
            not path.is_file()
            or path.is_symlink()
            or not path.resolve().is_relative_to(root.resolve())
        ):
            print(INVALID, file=sys.stderr)
            failed = True
            continue
        if has_private_origin(path.read_bytes()):
            prefix = path_prefix(path.relative_to(root).as_posix())
            print(f"{prefix}private_package_origin: correct the file and retry", file=sys.stderr)
            failed = True
    return int(failed)


def check_git(root: Path) -> int:
    pattern = r"""https?://[^[:space:]"'<>]*(feedproxy|[.]pkgs[.])"""
    commands = (
        ["grep", "--cached", "-l", "-I", "-i", "-E", pattern, "--", "."],
        ["log", "--all", "--format=%H", "--regexp-ignore-case", "-G" + pattern, "--", "."],
    )
    failed = False
    for command in commands:
        if git(root, *command):
            print(
                history_diagnostic()
                if command[0] == "log"
                else "publication_index_contains_private_origin",
                file=sys.stderr,
            )
            failed = True
    return int(failed)


def inventory(root: Path) -> dict:
    import json5

    python = set()
    for project in PROJECTS:
        lock = tomllib.loads((root / f"code/{project}/uv.lock").read_text(encoding="utf-8"))
        python.update(
            (package["name"], package["version"])
            for package in lock["package"]
            if "registry" in package["source"]
        )
    frontend = json5.loads(
        (root / "code/management/reflex.lock/bun.lock").read_text(encoding="utf-8")
    )
    npm = {tuple(package[0].rpartition("@")[::2]) for package in frontend["packages"].values()}
    return {
        "python": [{"name": name, "version": version} for name, version in sorted(python)],
        "npm": [{"name": name, "version": version} for name, version in sorted(npm)],
    }


def relocate_python(content: str, metadata: dict) -> str:
    parsed = tomllib.loads(content)
    replacements = {}
    for package in parsed["package"]:
        if "registry" not in package["source"]:
            continue
        public = metadata[package["name"] + "==" + package["version"]]
        files = {item["filename"]: item for item in public["urls"]}
        replacements[package["source"]["registry"]] = "https://pypi.org/simple"
        for artifact in [
            *package.get("wheels", []),
            *([package["sdist"]] if "sdist" in package else []),
        ]:
            filename = unquote(urlsplit(artifact["url"]).path.rsplit("/", 1)[-1])
            candidate = files.get(filename)
            if (
                candidate is None
                or "sha256:" + candidate["digests"]["sha256"] != artifact["hash"]
                or candidate["size"] != artifact["size"]
            ):
                raise ValueError("public_artifact_mismatch")
            replacements[artifact["url"]] = public_url(candidate["url"], "files.pythonhosted.org")
    for previous, replacement in replacements.items():
        content = content.replace(json.dumps(previous), json.dumps(replacement))
    tomllib.loads(content)
    return content


def relocate_frontend(content: str) -> str:
    import json5

    parsed = json5.loads(content)
    for package in parsed["packages"].values():
        name, separator, version = package[0].rpartition("@")
        if not name or not separator or not version:
            raise ValueError("package_coordinate_invalid")
        algorithm, separator, encoded = package[-1].partition("-")
        sizes = {"sha1": 20, "sha256": 32, "sha384": 48, "sha512": 64}
        if (
            not separator
            or algorithm not in sizes
            or len(base64.b64decode(encoded, validate=True)) != sizes[algorithm]
        ):
            raise ValueError("public_artifact_mismatch")
        if package[1]:
            filename = unquote(urlsplit(package[1]).path.rsplit("/", 1)[-1])
            if filename != name.rsplit("/", 1)[-1] + "-" + version.removeprefix("v") + ".tgz":
                raise ValueError("package_coordinate_invalid")
        package[1] = ""
    return json.dumps(parsed, indent=2) + "\n"


def relocate(root: Path, metadata: dict) -> None:
    changes = {}
    for project in PROJECTS:
        path = root / f"code/{project}/uv.lock"
        changes[path] = relocate_python(path.read_text(encoding="utf-8"), metadata["python"])
    path = root / "code/management/reflex.lock/bun.lock"
    changes[path] = relocate_frontend(path.read_text(encoding="utf-8"))
    for path, content in changes.items():
        path.write_text(content, encoding="utf-8", newline="\n")


def main() -> int:
    try:
        return execute()
    except PublicationError as exc:
        print(exc, file=sys.stderr)
    except OSError, ValueError:
        print(INVALID, file=sys.stderr)
    return 1


def execute() -> int:
    parser = PublicationParser(description=__doc__)
    parser.add_argument(
        "command",
        choices=("check", "index", "outbound", "candidate", "inventory", "relocate", "frontend"),
        nargs="?",
        default="check",
    )
    parser.add_argument("--metadata", type=Path)
    parser.add_argument("--require-complete", action="store_true")
    options = parser.parse_args()
    if options.require_complete:
        if options.command != "check":
            raise PublicationError(INVALID)
        return check_repository(ROOT)
    if options.command == "candidate":
        match = candidate_introduction(ROOT)
        if match:
            print(history_diagnostic(match), file=sys.stderr)
        return max(int(match is not None), check_complete_contents(ROOT))
    if options.command == "index":
        check_index(ROOT)
        return 0
    if options.command == "outbound":
        check_outbound(ROOT, sys.stdin.buffer.read(MAX_PUSH_BYTES + 1))
        return 0
    if options.command == "frontend":
        try:
            path = ROOT / "code/management/reflex.lock/bun.lock"
            path.write_text(
                relocate_frontend(path.read_text(encoding="utf-8")), encoding="utf-8", newline="\n"
            )
        except Exception:
            print("frontend_lock_cleanup_failed", file=sys.stderr)
            return 1
        return 0
    if options.command == "inventory":
        print(json.dumps(inventory(ROOT)))
        return 0
    if options.command == "relocate":
        try:
            if options.metadata is None:
                raise ValueError("metadata_required")
            relocate(ROOT, json.loads(options.metadata.read_text(encoding="utf-8")))
        except Exception:
            print("public_lock_verification_failed", file=sys.stderr)
            return 1
        print("public_lock_origins_verified")
        return 0
    return check(ROOT)


def check(root: Path) -> int:
    files = git(root, "ls-files", "--cached", "--others", "--exclude-standard", "-z")
    paths = [root / value.decode("utf-8") for value in nul_records(files)]
    paths = [path for path in paths if path.exists() or path.is_symlink()]
    if not paths:
        raise PublicationError(INVALID)
    if max(check_paths(paths, root), check_git(root)):
        return 1
    # Keep the legacy checks, but don't accept a clean result without reading binary index blobs.
    check_index(root)
    return 0


def check_repository(root: Path) -> int:
    require_complete(root)
    return check_complete_contents(root)


def check_complete_contents(root: Path) -> int:
    if check(root):
        return 1
    # The existing -G search can miss binary changes and merge resolutions.
    blobs = git(
        root,
        "rev-list",
        "--all",
        "--objects",
        "--no-object-names",
        "--filter=object:type=blob",
        "--filter-provided-objects",
        "--missing=error",
        failure=INCOMPLETE,
    )
    if first_private_blob(root, blobs.splitlines()) is not None:
        raise PublicationError(history_diagnostic())
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
