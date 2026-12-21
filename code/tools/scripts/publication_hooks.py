"""Install and verify Allegro's publication guard in Git's active workspace hooks.

Each wrapper names the hooks directory it guards. A cloud agent can redirect hooks after setup
guarded `.git/hooks` and save listeners that run those setup wrappers, so a nested wrapper must
check its own input and chain to its own listener rather than resolve the active directory.
"""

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


def hook_owner(active: Path, name: str) -> Path:
    # Owners are sibling directories of the active one, checked like it.
    require(name not in ("", ".", "..") and Path(name).name == name)
    directory = active.with_name(name)
    require(directory.is_dir() and directory.resolve() == directory)
    return directory


def listener(path: Path) -> Path:
    return path.with_name(path.name + ".before-publication")


def chaining(path: Path) -> str:
    return "chain" if listener(path).exists() else "alone"


def wrapper(path: Path) -> bytes:
    python = shlex.quote(Path(sys.executable).as_posix())
    hook = f"{path.name} {shlex.quote(path.parent.name)} {chaining(path)}"
    script = (
        f"if ! test -x {python} || ! test -f code/tools/scripts/publication_hooks.py; then\n"
        f"  echo '{ERROR}' >&2; exit 1\n"
        "fi\n"
        f'exec {python} code/tools/scripts/publication_hooks.py {hook} "$@"\n'
    )
    return MARKER + script.encode()


def snapshot(path: Path) -> tuple[int, int, bytes]:
    """Return the hook's device, inode and exact bytes, read from the file the path names."""
    with path.open("rb") as hook:
        status = os.fstat(hook.fileno())
        content = hook.read()
    entry = os.lstat(path)
    require((entry.st_dev, entry.st_ino) == (status.st_dev, status.st_ino))
    return status.st_dev, status.st_ino, content


def inspect_hook(path: Path) -> tuple[bool | None, tuple[int, int, bytes] | None]:
    """Return the guard state with the snapshot of the hook it judged, if any."""
    prior = listener(path)
    for entry in (path, prior):
        require(not entry.is_symlink() and not entry.is_junction())
        if entry.exists():
            require(entry.is_file() and entry.stat().st_nlink == 1 and os.access(entry, os.X_OK))
    seen = snapshot(path) if path.exists() else None
    if seen is not None and seen[2].startswith(MARKER):
        # A guard whose listener disappeared or appeared can't be refreshed safely.
        require(seen[2].endswith(f' {chaining(path)} "$@"\n'.encode()))
        return seen[2] == wrapper(path), seen
    require(not prior.exists())
    return None, seen


def current(path: Path) -> bool | None:
    """Return None without a guard, else whether the guard matches this installer's wrapper."""
    return inspect_hook(path)[0]


def installed(path: Path) -> bool:
    state = current(path)
    require(state is not False)
    return bool(state)


def install(directory: Path, wrap: bool = True) -> None:
    """Guard both hooks, or with wrap=False only refresh earlier guards in place."""
    if wrap:
        directory.mkdir(exist_ok=True)
        require(bool(directory.stat().st_mode & 0o222) and os.access(directory, os.W_OK))
    inspected = {name: inspect_hook(directory / name) for name in HOOKS}
    states = {name: state for name, (state, _) in inspected.items()}
    pending = [name for name, state in states.items() if state is False or (wrap and state is None)]
    for name in pending:
        path = directory / name
        # A hard link preserves the original bytes and permissions without overwriting a backup.
        prior = listener(path)
        with tempfile.NamedTemporaryFile(dir=directory, delete_on_close=False) as output:
            temporary = Path(output.name)
            preserve = states[name] is None and path.exists()
            if preserve:
                os.link(path, prior)
                linked = os.lstat(prior)
            replaced = False
            try:
                output.write(wrapper(path))
                output.close()
                temporary.chmod(0o755)
                if preserve:
                    require(prior.samefile(path))
                # Replace only a backed-up listener or a stale guard; create new hooks exclusively.
                if preserve or states[name] is False:
                    # Another installer may have replaced the hook since inspection; fail closed
                    # rather than overwrite a listener that has no backup.
                    require(snapshot(path) == inspected[name][1])
                    temporary.replace(path)
                    replaced = True
                else:
                    os.link(temporary, path)
            finally:
                # Without a replacement, remove only the backup link this run created.
                if preserve and not replaced and prior.exists():
                    if os.path.samestat(os.lstat(prior), linked):
                        prior.unlink()


def run_hook(guard, path: Path, args: list[str]) -> int:
    prior = listener(path)
    require(args[0] == chaining(path))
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
        # Cloud setup guards `.git/hooks` before an agent can redirect hooks to listeners that
        # run its wrappers, so install and verify keep that directory current too.
        setup = directory.with_name("hooks")
        nested = setup != directory and (setup.is_symlink() or setup.exists())
        if nested:
            setup = hook_owner(directory, setup.name)
        if command == "install":
            install(directory)
            if nested:
                install(setup, wrap=False)
            require(hooks_directory(guard) == directory)
        require(all(installed(directory / name) for name in HOOKS))
        if command in HOOKS:
            owner = hook_owner(directory, args.pop(0))
            require(all(installed(owner / name) for name in HOOKS))
            try:
                return run_hook(guard, owner / command, args)
            except guard.PublicationError as exc:
                print(exc, file=sys.stderr)
                return 1
        require(command in ("install", "verify") and not args)
        if nested:
            guards = [current(setup / name) for name in HOOKS]
            # Setup guards both hooks or neither; a lone guard couldn't run its hook.
            require(False not in guards and guards.count(None) in (0, len(guards)))
        return 0
    except Exception:
        print(ERROR, file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
