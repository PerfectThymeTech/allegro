"""Container start: point the exported frontend at the address this deployment is reached on.

The frontend is exported at build time with a placeholder backend address, because the address of a
deployment (its default domain) exists only after the apply. At start this script rewrites that
placeholder in the exported files to `API_URL` (or, without it, `CALLER_PUBLIC_ORIGIN`),
then hands over to the server. Only a plain
`http(s)://host[:port]` origin is accepted; anything else stops the start, so no markup or script
can enter the files. Precompressed siblings are regenerated so a client never gets a stale copy.
"""

import gzip
import hashlib
import json
import os
import re
import shutil
import sys
from pathlib import Path

from pydantic import ValidationError

from management_app.page_registry import Registry
from management_app.settings import Settings, StartupError

ORIGIN = re.compile(r"https?://[A-Za-z0-9]([A-Za-z0-9.-]{0,251}[A-Za-z0-9])?(:[0-9]{1,5})?")
SUFFIXES = {".js", ".html", ".json", ".txt", ".xml", ".map"}
APP = Path("/app")
BAKED = APP / "baked-api-url"
EXPORTS = APP / "frontends"
WEB = APP / ".web"
CLIENT = WEB / "build" / "client"
PREPARED = "_ALLEGRO_PREPARED_FRONTEND"
SERVER = (
    "/app/.venv/bin/granian",
    "--interface",
    "asgi",
    "--host",
    "0.0.0.0",
    "--port",
    "3000",
    "--loop",
    "asyncio",
    "--workers",
    "1",
    "--factory",
    "management_app.management_app:create_app_from_environment",
)


def _export_name(registry: Registry, drafts: bool) -> str:
    """The legacy look has no pages with drafts, so it ignores that setting."""
    if not registry.v2:
        return "legacy"
    return "v2-drafts" if drafts else "v2"


def _manifest(root: Path, name: str) -> str:
    files = {}
    if root.is_symlink():
        raise ValueError("frontend_export_invalid")
    for path in root.rglob("*"):
        if path.is_symlink():
            raise ValueError("frontend_export_invalid")
        if path.is_dir():
            continue
        if not path.is_file():
            raise ValueError("frontend_export_invalid")
        with path.open("rb") as stream:
            digest = hashlib.file_digest(stream, "sha256")
        files[path.relative_to(root).as_posix()] = digest.hexdigest()
    if not {"build/client/index.html", "routes.json", "reflex.json"} <= files.keys():
        raise ValueError("frontend_export_invalid")
    return json.dumps({"registry": name, "files": files}, sort_keys=True)


def package_frontend(
    registry: Registry, web: Path = WEB, exports: Path = EXPORTS, *, drafts: bool = False
) -> None:
    """Build only: check Reflex's actual route inventory, including aliases and its 404."""
    expected = {"404", "login"}
    for route in (*registry.routes.values(), *registry.redirects):
        expected.add(route.lstrip("/") or "index")
    routes = json.loads((web / "routes.json").read_text(encoding="utf-8"))
    if not isinstance(routes, list) or sorted(routes) != sorted(expected):
        raise ValueError("frontend_routes_invalid")
    name = _export_name(registry, drafts)
    root = exports / name
    root.mkdir(parents=True)
    shutil.copytree(web / "build", root / "build", symlinks=True)
    for metadata in ("routes.json", "reflex.json"):
        shutil.copyfile(web / metadata, root / metadata)
    (exports / f"{name}.json").write_text(_manifest(root, name), encoding="utf-8")


def prepare_frontend(
    registry: Registry, exports: Path = EXPORTS, web: Path = WEB, *, drafts: bool = False
) -> None:
    """Verify the immutable export before replacing the entire writable Reflex tree."""
    name = _export_name(registry, drafts)
    root = exports / name
    manifest = (exports / f"{name}.json").read_text(encoding="utf-8")
    if web.is_symlink() or _manifest(root, name) != manifest:
        raise ValueError("frontend_export_invalid")
    if web.exists():
        for entry in web.iterdir():
            if entry.is_symlink() or not entry.is_dir():
                entry.unlink()
            else:
                shutil.rmtree(entry)
    shutil.copytree(root, web, dirs_exist_ok=True)


def _active_identity(registry: Registry, drafts: bool = False) -> str:
    manifest = _manifest(WEB, _export_name(registry, drafts))
    return hashlib.sha256(manifest.encode()).hexdigest()


def require_frontend(registry: Registry, *, drafts: bool = False) -> None:
    """Bind the factory to the verified, origin-rewritten tree across the server exec."""
    prepared = os.environ.get(PREPARED)
    if prepared is None and not registry.v2 and not EXPORTS.exists():
        return  # Native legacy development has no packaged frontend.
    try:
        if os.environ.get("REFLEX_WEB_WORKDIR") == str(WEB) and prepared == _active_identity(
            registry, drafts
        ):
            return
    except OSError, ValueError:
        pass
    raise StartupError("settings_invalid")


def socket_origin(origin: str) -> str:
    return origin.replace("https://", "wss://", 1).replace("http://", "ws://", 1)


def rewrite(root: Path, baked: str, target: str) -> int:
    """Replace the baked origin (and its socket form) in the exported files; returns file count."""
    for value in (baked, target):
        if ORIGIN.fullmatch(value) is None:
            raise ValueError("invalid_frontend_origin")
    pairs = ((baked, target), (socket_origin(baked), socket_origin(target)))
    changed = 0
    for path in sorted(root.rglob("*")):
        if not path.is_file() or path.suffix not in SUFFIXES:
            continue
        text = path.read_text(encoding="utf-8")
        updated = text
        for old, new in pairs:
            updated = updated.replace(old, new)
        if updated == text:
            continue
        path.write_text(updated, encoding="utf-8", newline="")
        sibling = path.with_name(path.name + ".gz")
        if sibling.exists():
            sibling.write_bytes(gzip.compress(updated.encode("utf-8"), mtime=0))
        changed += 1
    return changed


def apply(root: Path = CLIENT, baked_file: Path = BAKED, target: str | None = None) -> int:
    if not baked_file.exists():
        return 0
    baked = baked_file.read_text(encoding="utf-8").strip()
    if target is None:
        # The image sets API_URL to the build placeholder; only a real address counts.
        configured = os.environ.get("API_URL", "")
        target = configured if configured and configured != baked else ""
        target = target or os.environ.get("CALLER_PUBLIC_ORIGIN", "")
    if not target or target == baked:
        return 0
    return rewrite(root, baked, target)


def main() -> None:
    os.environ.pop("CALLER_FRONTEND_EXPORT", None)
    os.environ["REFLEX_WEB_WORKDIR"] = str(WEB)
    try:
        settings = Settings()
        registry = settings.release_registry()
    except StartupError, ValidationError:
        print("settings_invalid", file=sys.stderr)
        raise SystemExit(2) from None
    drafts = settings.draft_storage == "enabled"
    try:
        prepare_frontend(registry, drafts=drafts)
    except OSError, ValueError:
        print("frontend_export_invalid", file=sys.stderr)
        raise SystemExit(2) from None
    try:
        apply()
        os.environ[PREPARED] = _active_identity(registry, drafts)
    except Exception:
        print("frontend_origin_invalid", file=sys.stderr)
        raise SystemExit(2) from None
    os.execv(SERVER[0], SERVER)


if __name__ == "__main__":
    main()
