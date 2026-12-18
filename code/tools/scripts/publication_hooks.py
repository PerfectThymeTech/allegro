"""Install and verify Allegro's publication guard in Git's active workspace hooks."""

import os
import shlex
import subprocess
import sys
import tempfile
from pathlib import Path

ERROR = "publication_hooks_unavailable: rerun publication_hooks.py install before publishing"
MARKER = b"#!/bin/sh\n# Allegro publication guard\n"
HOOKS = ("pre-commit", "pre-push")


def require(condition: bool) -> None:
    if not condition:
        raise ValueError


def hooks_directory(guard) -> Path:
    root = guard.ROOT
    metadata = root / ".git"
    # Never install into a shared worktree directory or a tracked hooks path.
    require(metadata.is_dir() and metadata.resolve() == metadata)
    require(Path(os.fsdecode(guard.git(root, "rev-parse", "--show-toplevel").strip())) == root)
    raw = guard.git(root, "rev-parse", "--git-path", "hooks")
    directory = root / os.fsdecode(raw.removesuffix(b"\n"))
    require(directory.parent == metadata and directory.resolve() == directory)
    require(directory.name not in ("", ".", ".."))
    return directory


def listener(path: Path) -> Path:
    return path.with_name(path.name + ".before-publication")


def wrapper(path: Path) -> bytes:
    python = shlex.quote(Path(sys.executable).as_posix())
    prior = "chain" if listener(path).exists() else "alone"
    script = (
        f"if ! test -x {python} || ! test -f code/tools/scripts/publication_hooks.py; then\n"
        f"  echo '{ERROR}' >&2; exit 1\n"
        "fi\n"
        f'exec {python} code/tools/scripts/publication_hooks.py {path.name} {prior} "$@"\n'
    )
    return MARKER + script.encode()


def installed(path: Path) -> bool:
    prior = listener(path)
    for entry in (path, prior):
        require(not entry.is_symlink() and not entry.is_junction())
        if entry.exists():
            require(entry.is_file() and entry.stat().st_nlink == 1 and os.access(entry, os.X_OK))
    if path.exists():
        content = path.read_bytes()
        if content.startswith(MARKER):
            require(content == wrapper(path))
            return True
    require(not prior.exists())
    return False


def install(directory: Path) -> None:
    directory.mkdir(exist_ok=True)
    require(bool(directory.stat().st_mode & 0o222) and os.access(directory, os.W_OK))
    pending = [directory / name for name in HOOKS if not installed(directory / name)]
    for path in pending:
        # A hard link preserves the original bytes and permissions without overwriting a backup.
        prior = listener(path)
        with tempfile.NamedTemporaryFile(dir=directory, delete_on_close=False) as output:
            temporary = Path(output.name)
            preserve = path.exists()
            if preserve:
                os.link(path, prior)
            try:
                output.write(wrapper(path))
                output.close()
                temporary.chmod(0o755)
                if preserve:
                    require(prior.samefile(path))
                    temporary.replace(path)
                else:
                    os.link(temporary, path)
            finally:
                if preserve and path.exists() and prior.samefile(path):
                    prior.unlink()


def run_hook(guard, path: Path, args: list[str]) -> int:
    prior = listener(path)
    require(args[0] == ("chain" if prior.exists() else "alone"))
    push = path.name == "pre-push"
    data = sys.stdin.buffer.read(guard.MAX_PUSH_BYTES + 1) if push else b""
    if push:
        guard.check_outbound(guard.ROOT, data)
    if prior.exists():
        command = [prior.as_posix(), *args[1:]]
        if os.name == "nt":
            # Git for Windows runs shebang hooks via its bundled shell, not CreateProcess.
            command = ["sh", "-c", 'exec "$@"', "sh", *command]
        result = subprocess.run(
            command, input=data, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL
        )
        if result.returncode:
            print(ERROR, file=sys.stderr)
            return result.returncode
    if not push:
        guard.check_index(guard.ROOT)
    return 0


def main() -> int:
    try:
        import check_publication as guard

        command, *args = sys.argv[1:]
        directory = hooks_directory(guard)
        if command == "install":
            install(directory)
            require(hooks_directory(guard) == directory)
        require(all(installed(directory / name) for name in HOOKS))
        if command in HOOKS:
            try:
                return run_hook(guard, directory / command, args)
            except guard.PublicationError as exc:
                print(exc, file=sys.stderr)
                return 1
        require(command in ("install", "verify") and not args)
        return 0
    except Exception:
        print(ERROR, file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
