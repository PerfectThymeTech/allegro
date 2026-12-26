"""Install and verify Allegro's publication guard in Git's active workspace hooks.

Each wrapper names the hooks directory it guards. A cloud agent can redirect hooks after setup
guarded `.git/hooks` and save listeners that run those setup wrappers, so a nested wrapper must
check its own input and chain to its own listener rather than resolve the active directory.
"""

import ctypes
import os
import shlex
import subprocess
import sys
import tempfile
from pathlib import Path

ERROR = "publication_hooks_unavailable: rerun publication_hooks.py install before publishing"
CHECK_FAILED = (
    "publication_checks_failed: a pre-commit check failed and its output is hidden; to see it, run "
    "uv run --project code/tools --no-sync pre-commit run --config code/.pre-commit-config.yaml "
    "(if that passes, run publication_hooks.py verify)"
)
MARKER = b"#!/bin/sh\n# Allegro publication guard\n"
HOOKS = ("pre-commit", "pre-push")
Snapshot = tuple[int, int, bytes | None]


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


def wrapper(path: Path, chain: bool = False) -> bytes:
    python = shlex.quote(Path(sys.executable).as_posix())
    mode = "chain" if chain else chaining(path)
    hook = f"{path.name} {shlex.quote(path.parent.name)} {mode}"
    script = (
        f"if ! test -x {python} || ! test -f code/tools/scripts/publication_hooks.py; then\n"
        f"  echo '{ERROR}' >&2; exit 1\n"
        "fi\n"
        f'exec {python} code/tools/scripts/publication_hooks.py {hook} "$@"\n'
    )
    return MARKER + script.encode()


def snapshot(path: Path) -> Snapshot:
    """Return the hook's device, inode and exact bytes, read from the file the path names."""
    with path.open("rb") as hook:
        status = os.fstat(hook.fileno())
        content = hook.read()
    entry = os.lstat(path)
    require((entry.st_dev, entry.st_ino) == (status.st_dev, status.st_ino))
    return status.st_dev, status.st_ino, content


def inspect_hook(path: Path) -> tuple[bool | None, Snapshot | None]:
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


def identity(path: Path) -> Snapshot:
    """Like snapshot, but without content for anything other than a readable regular file."""
    try:
        return snapshot(path)
    except OSError, ValueError:
        entry = os.lstat(path)
        return entry.st_dev, entry.st_ino, None


def exchange(first: Path, second: Path) -> None:
    """Swap two names in one step (Linux only), so neither is ever missing or overwritten."""
    at_fdcwd, rename_exchange = -100, 2
    libc = ctypes.CDLL(None, use_errno=True)
    names = os.fsencode(first), os.fsencode(second)
    if libc.renameat2(at_fdcwd, names[0], at_fdcwd, names[1], rename_exchange):
        raise OSError(ctypes.get_errno(), "hook exchange failed")


def refuse_writers(path: Path) -> None:
    """Fail while any process still has the file open for writing (Linux only)."""
    import fcntl

    with path.open("rb") as hook:
        fcntl.fcntl(hook, fcntl.F_SETLEASE, fcntl.F_RDLCK)


def settle(displaced: Path, path: Path, guard: Snapshot, seen: Snapshot, preserve: bool) -> None:
    """Accept an exchange only if it displaced the inspected hook, else put the newest hook back."""
    try:
        if not preserve:
            refuse_writers(displaced)
        require(identity(displaced) == seen)
        if preserve:
            # The backup is the displaced file itself, so a write through an open handle still
            # reaches it. Until the link exists, the new guard blocks instead of skipping it.
            os.link(displaced, listener(path))
    except OSError, ValueError:
        placed, held = guard, identity(displaced)
        try:
            while True:
                exchange(displaced, path)
                returned = identity(displaced)
                if returned == placed:
                    break
                # Yet another hook arrived meanwhile; it is newer, so it goes back instead.
                placed, held = held, returned
            require(returned == guard)
            refuse_writers(displaced)
        except OSError, ValueError:
            print(f"publication_hook_kept: {displaced.name}", file=sys.stderr)
            raise
        displaced.unlink()
        raise
    displaced.unlink()


def claim(path: Path) -> int:
    """Open a hook so that no other process can write, rename or replace it (Windows only)."""
    import msvcrt

    generic_read_write, file_share_read, open_existing = 0xC0000000, 1, 3
    kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
    word, pointer = ctypes.c_uint32, ctypes.c_void_p
    create = kernel32.CreateFileW
    create.restype = pointer
    create.argtypes = ctypes.c_wchar_p, word, word, pointer, word, word, pointer
    handle = create(str(path), generic_read_write, file_share_read, None, open_existing, 0, None)
    if handle == pointer(-1).value:
        raise ctypes.WinError(ctypes.get_last_error())
    return msvcrt.open_osfhandle(handle, os.O_RDWR)


def rewrite(path: Path, content: bytes, seen: Snapshot, preserve: bool) -> None:
    """Turn the inspected hook into a guard in place while no other process can change it."""
    with os.fdopen(claim(path), "r+b", buffering=0) as hook:
        status = os.fstat(hook.fileno())
        original = hook.read()
        require((status.st_dev, status.st_ino, original) == seen)
        if preserve:
            with listener(path).open("xb") as backup:
                backup.write(original)
        # One write replaces the script. The guard ends in `exec`, so a shell never reaches what
        # is left of a longer hook before it is cut off.
        hook.seek(0)
        require(hook.write(content) == len(content))
        hook.truncate()


def install(directory: Path, wrap: bool = True) -> None:
    """Guard both hooks, or with wrap=False only refresh earlier guards in place.

    A hook that another process changes at any point is kept, and installation fails. The hook's
    name always refers to a hook. Only Windows and Linux are supported; elsewhere an existing hook
    is never replaced and installation fails.
    """
    if wrap:
        directory.mkdir(exist_ok=True)
        require(bool(directory.stat().st_mode & 0o222) and os.access(directory, os.W_OK))
    inspected = {name: inspect_hook(directory / name) for name in HOOKS}
    for name, (state, seen) in inspected.items():
        if state or (state is None and not wrap):
            continue
        path = directory / name
        preserve = state is None and seen is not None
        content = wrapper(path, preserve)
        if seen is not None and os.name == "nt":
            rewrite(path, content, seen, preserve)
            continue
        with tempfile.NamedTemporaryFile(
            dir=directory, prefix=f"{name}.publication-", delete=False
        ) as output:
            output.write(content)
        temporary = Path(output.name)
        exchanged = False
        try:
            temporary.chmod(0o755)
            guard = snapshot(temporary)
            if seen is None:
                # Creates the hook only if there is still none.
                os.link(temporary, path)
            else:
                exchange(temporary, path)
                exchanged = True
        finally:
            if not exchanged:
                temporary.unlink()
        if exchanged:
            settle(temporary, path, guard, seen, preserve)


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
            print(ERROR if push else CHECK_FAILED, file=sys.stderr)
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
