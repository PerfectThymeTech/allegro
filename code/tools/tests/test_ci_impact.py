"""Offline draft impact examples, independent of Git, Actions and test execution."""

from pathlib import Path

import pytest

CONTRACT = (
    Path(__file__).resolve().parents[3] / "specs/226-ci-delivery-latency/contracts/delivery.md"
)


def change(filename, status="modified"):
    return {"status": status, "filename": filename}


def rename(old, new):
    return {**change(new, "renamed"), "previous_filename": old}


BACKEND = "code/backend/src/caller_runtime/main.py"
MANAGEMENT = "code/management/management_app/pages/home.py"
DOC = "docs/testing.md"

# Group inputs by the contract row they exercise. Each inner list is one complete diff.
AREAS = {
    "backend": [
        [change(BACKEND)],
        [change("code/backend/tests/contract/test_health.py", "added")],
        [change(BACKEND, "removed"), change("code/backend/tests/unit/test_session.py")],
    ],
    "management": [
        [change(MANAGEMENT)],
        [change("code/management/assets/favicon.ico")],
        [change("code/management/tests/browser/test_controls.py")],
        [rename("code/management/assets/old.svg", "code/management/assets/new.svg")],
    ],
    "journey": [[change("code/e2e/tests/test_live_journey.py")]],
    "terraform": [
        [change("code/infra/terraform/app_environment/main.tf")],
        [change("code/infra/terraform/bootstrap/tests/composition.tftest.hcl")],
        [change("code/infra/environments/int/int.tfvars.json")],
        [change("code/infra/scripts/identity/tests/Initialize-Identity.Tests.ps1")],
    ],
    "images": [
        [change("code/backend/Dockerfile")],
        [change("code/management/Dockerfile", "removed")],
    ],
    "docs": [[change(DOC)], [rename("docs/old.md", "docs/runbooks/updated.md")]],
}
FALLBACKS = {
    "incomplete": [
        [],
        [{}],
        [change(DOC, "renamed")],
        [{"status": "renamed", "previous_filename": DOC}],
        [change(DOC, "unknown")],
        [{**change(DOC), "previous_filename": BACKEND}],
    ],
    "unsafe": [
        [change(path)]
        for path in (
            "",
            "/docs/private.md",
            "docs/../private.md",
            "docs/./file.md",
            "docs//file.md",
            "docs\\private.md",
            "docs/line\nbreak.md",
            "docs/file\0.md",
            "docs/%2e%2e/file.md",
            "docs/$(command).md",
            "docs/fake.md:stream.md",
        )
    ]
    + [[rename("../old.md", DOC)], [rename(DOC, "docs/../new.md")]],
    "dependency": [
        [change(path)]
        for path in (
            "code/backend/pyproject.toml",
            "code/management/uv.lock",
            "code/management/assets/package.json",
            "code/management/management_app/bun.lock",
            "code/backend/src/requirements-dev.txt",
            "code/backend/src/setup.py",
            "code/infra/terraform/bootstrap/.terraform.lock.hcl",
            "code/infra/terraform/modules/key-vault/versions.tf",
        )
    ],
    "control": [
        [change(path)]
        for path in (
            ".github/workflows/ci.yml",
            ".specify/memory/constitution.md",
            "code/backend/src/caller_runtime/settings.py",
            "code/management/management_app/config.py",
            "code/management/assets/settings.json",
            "code/e2e/tests/pytest.ini",
            "code/infra/terraform/bootstrap/providers.tf",
            "code/infra/environments/int/bootstrap.azurerm.tfbackend.json",
            "docs/.github/workflows/example.md",
        )
    ],
    "shared": [
        [change("code/contracts/foundation.openapi.json")],
        [change("code/tools/scripts/ci.py")],
        [change("code/backend/tests/conftest.py")],
        [change("code/management/tests/fixtures/common.py")],
        [change("code/e2e/tests/shared/clock.py")],
    ],
    "unknown": [
        [change("README.md")],
        [change("docs/diagram.svg")],
        [change("code/backend/src-other/module.py")],
        [change("code/management/assets/unrecognized.bin")],
        [change("code/infra/scripts/identity/Initialize-Identity.ps1")],
        [rename("private/unknown.md", DOC)],
        [rename(DOC, "private/unknown.md")],
    ],
    "mixed": [
        [change(BACKEND), change(MANAGEMENT)],
        [change("code/backend/Dockerfile"), change(BACKEND)],
        [rename(DOC, BACKEND)],
        [change(DOC, "removed"), change("code/e2e/tests/doubles.py")],
    ],
}


def test_fixture_roots_cover_the_contract_table():
    table = CONTRACT.read_text(encoding="utf-8").split("| Single area, after exclusions |")[1]
    table = table.split("\n\n", 1)[0]
    rows = [line.split("|")[1] for line in table.splitlines()[2:]]
    assert len(rows) == len(AREAS)
    for row, changes in zip(rows, AREAS.values(), strict=True):
        paths = [item["filename"] for case in changes for item in case]
        for root in row.split("`")[1::2]:
            assert any(path.startswith(root) for path in paths), root
    assert {case[0]["filename"] for case in AREAS["images"]} == {
        "code/backend/Dockerfile",
        "code/management/Dockerfile",
    }


@pytest.mark.parametrize("area", AREAS)
def test_mapped_inputs_have_complete_change_records(area):
    for case in AREAS[area]:
        assert case
        for item in case:
            assert item["status"] in ("added", "modified", "removed", "renamed")
            assert item["filename"]
            if item["status"] == "renamed":
                assert item["previous_filename"] and item["previous_filename"] != item["filename"]
            else:
                assert "previous_filename" not in item


def test_rename_fixtures_distinguish_missing_sides_from_cross_area_moves():
    missing = [
        set(item)
        for case in FALLBACKS["incomplete"]
        for item in case
        if item.get("status") == "renamed"
    ]
    assert {"status", "filename"} in missing
    assert {"status", "previous_filename"} in missing
    assert any(
        item.get("previous_filename", "").startswith("docs/")
        and item["filename"].startswith("code/")
        for case in FALLBACKS["mixed"]
        for item in case
    )
