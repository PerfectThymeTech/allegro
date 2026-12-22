"""Classify supplied draft changes offline. Predictions never decide which tests run."""

import re
from typing import NamedTuple

VERSION = "impact-v1"
BUCKETS = {
    "backend": ("quick", "journey", "images"),
    "management": ("quick", "browser", "journey", "images"),
    "journey": ("journey",),
    "terraform": ("terraform",),
    "images": ("images",),
    "docs": ("docs",),
}
FALLBACKS = ("unsafe", "dependency", "control", "shared", "unknown")
DEPENDENCIES = {
    "pyproject.toml",
    "setup.py",
    "setup.cfg",
    "dependencies.py",
    "package.json",
    "package-lock.json",
    "npm-shrinkwrap.json",
    "pnpm-lock.yaml",
    "pipfile",
    "uv.toml",
    "versions.tf",
    ".npmrc",
}
ASSETS = (".css", ".ico", ".jpg", ".jpeg", ".png", ".svg", ".webp", ".woff", ".woff2")


class Selection(NamedTuple):
    version: str
    buckets: tuple[str, ...]
    reason: str


INCOMPLETE = Selection(VERSION, ("full",), "incomplete")


def _area(path: str) -> str:
    # Reject ambiguous components before matching; never normalize traversal into a valid root.
    parts = path.split("/")
    if any(
        not re.fullmatch(r"[A-Za-z0-9_.-]+", part)
        or part.endswith(".")
        or re.fullmatch(r"(?i)(con|prn|aux|nul|com[1-9]|lpt[1-9])(\..*)?", part)
        for part in parts
    ):
        return "unsafe"
    name = parts[-1].lower()
    directories = {part.lower() for part in parts[:-1]}
    if (
        name in DEPENDENCIES
        or name.endswith((".lock", ".lockb", ".lock.hcl"))
        or name.startswith(("requirements", "constraints"))
        or directories.intersection({"node_modules", "vendor", "dependencies"})
    ):
        return "dependency"
    if (
        any(part.startswith(".") for part in parts)
        or directories.intersection({"config", "configuration", "settings", "workflows"})
        or re.fullmatch(r"(?:.*[._-])?(config|configuration|settings)\.[a-z0-9]+", name)
        or name.endswith((".ini", ".toml", ".yaml", ".yml", ".tfbackend.json"))
        or name in {"agents.md", "backend.tf", "providers.tf", "rxconfig.py"}
    ):
        return "control"
    if (
        path.startswith(("code/contracts/", "code/tools/"))
        or directories.intersection({"shared", "common", "fixtures"})
        or name in {"common.py", "conftest.py", "fixtures.py", "shared.py"}
    ):
        return "shared"
    if path in ("code/backend/Dockerfile", "code/management/Dockerfile"):
        return "images"
    if path.endswith(".py"):
        if path.startswith(("code/backend/src/", "code/backend/tests/")):
            return "backend"
        if path.startswith(("code/management/management_app/", "code/management/tests/")):
            return "management"
        if path.startswith("code/e2e/tests/"):
            return "journey"
    if path.startswith("code/management/assets/") and path.endswith(ASSETS):
        return "management"
    if (
        (path.startswith("code/infra/terraform/") and path.endswith((".tf", ".tftest.hcl")))
        or (path.startswith("code/infra/environments/") and path.endswith(".tfvars.json"))
        or (path.startswith("code/infra/scripts/identity/tests/") and path.endswith(".ps1"))
    ):
        return "terraform"
    if path.startswith("docs/") and path.endswith(".md"):
        return "docs"
    return "unknown"


def classify(changes: object, *, complete: bool) -> Selection:
    """Map normalized file records, including removed paths and both sides of a rename."""
    if complete is not True or not isinstance(changes, (list, tuple)) or not changes:
        return INCOMPLETE
    areas = set()
    for item in changes:
        if not isinstance(item, dict):
            return INCOMPLETE
        status = item.get("status")
        if status not in ("added", "modified", "removed", "renamed"):
            return INCOMPLETE
        keys = {"status", "filename"}
        if status == "renamed":
            keys.add("previous_filename")
            if item.get("filename") == item.get("previous_filename"):
                return INCOMPLETE
        if item.keys() != keys:
            return INCOMPLETE
        for key in keys - {"status"}:
            if not isinstance(item[key], str):
                return INCOMPLETE
            areas.add(_area(item[key]))

    # Reason precedence is independent of the order of files or rename sides.
    for reason in FALLBACKS:
        if reason in areas:
            return Selection(VERSION, ("full",), reason)
    if len(areas) != 1:
        return Selection(VERSION, ("full",), "mixed")
    area = areas.pop()
    return Selection(VERSION, BUCKETS[area], area)


def predict(snapshot: object) -> Selection:
    """Check a supplied event, bracketing PR states and ordered merge-base diff pages."""
    if not isinstance(snapshot, dict) or snapshot.keys() != {
        "event",
        "before",
        "after",
        "truncated",
        "pages",
    }:
        return INCOMPLETE
    event = snapshot["event"]
    if (
        snapshot["truncated"] is not False
        or not isinstance(event, dict)
        or event.keys() != {"base", "head", "merge_base"}
        or not all(
            isinstance(sha, str) and re.fullmatch("[a-f0-9]{40}", sha) for sha in event.values()
        )
        or event["head"] in (event["base"], event["merge_base"])
    ):
        return INCOMPLETE
    for state in (snapshot["before"], snapshot["after"]):
        if (
            not isinstance(state, dict)
            or state.keys() != event.keys() | {"accessible", "changed_files"}
            or state["accessible"] is not True
            or type(state["changed_files"]) is not int
            or any(state[key] != value for key, value in event.items())
        ):
            return INCOMPLETE
    count = snapshot["before"]["changed_files"]
    pages = snapshot["pages"]
    if count <= 0 or snapshot["after"]["changed_files"] != count or not isinstance(pages, list):
        return INCOMPLETE
    changes = []
    seen = set()
    for number, page in enumerate(pages, 1):
        if (
            not isinstance(page, dict)
            or page.keys() != {"number", "base", "head", "files"}
            or type(page["number"]) is not int
            or page["number"] != number
            or page["base"] != event["merge_base"]
            or page["head"] != event["head"]
            or not isinstance(page["files"], list)
            or not page["files"]
        ):
            return INCOMPLETE
        for item in page["files"]:
            if not isinstance(item, dict) or len(changes) >= count:
                return INCOMPLETE
            keys = (
                ("filename", "previous_filename")
                if item.get("status") == "renamed"
                else ("filename",)
            )
            for key in keys:
                path = item.get(key)
                if not isinstance(path, str) or path in seen:
                    return INCOMPLETE
                seen.add(path)
            changes.append(item)
    return classify(changes, complete=len(changes) == count)
