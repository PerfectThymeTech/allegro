"""Stubbed Docker tests for the shared image vulnerability scan (spec FR-007, SC-005).

The CI smoke run and the separate image audit scan every image they build with one helper, so the
pinned scanner, its arguments and the fail-closed report policy cannot drift apart. Docker is
replaced by a recorder; no image is built or scanned.
"""

import importlib.util
import json
import subprocess
from hashlib import sha256
from pathlib import Path

import pytest

SCRIPTS = Path(__file__).resolve().parents[1] / "scripts"
PINNED_SCANNER = (
    "aquasec/trivy:0.76.2@sha256:8f6bb947dbc528902e11f2f5be52f7b519f6a39d5d148f41166f2040499768fb"
)
CLEAN = json.dumps(
    {
        "Results": [
            {"Target": "alpine (alpine 3.24.4)", "Class": "os-pkgs", "Type": "alpine"},
            {
                "Target": "requirements.txt",
                "Class": "lang-pkgs",
                "Type": "python-pkg",
                "Vulnerabilities": None,
            },
        ]
    }
)
APPLICATION = {
    "Cmd": [
        "/app/.venv/bin/python",
        "-EB",
        "-c",
        "from evaluation.api import create_app; from evaluation.retention import purge",
    ],
    "User": "10001:10001",
}
FAILURES = {
    "scanner_error": None,
    "vulnerable": json.dumps(
        {
            "Results": [
                {"Target": "alpine", "Class": "os-pkgs", "Type": "alpine"},
                {"Target": "python", "Vulnerabilities": [{"VulnerabilityID": "CVE-1"}]},
            ]
        }
    ),
    "only_language_packages": json.dumps(
        {"Results": [{"Target": "python", "Class": "lang-pkgs", "Type": "python-pkg"}]}
    ),
    "different_os": json.dumps(
        {"Results": [{"Target": "debian", "Class": "os-pkgs", "Type": "debian"}]}
    ),
    "entry_not_object": json.dumps(
        {"Results": [{"Target": "alpine", "Class": "os-pkgs", "Type": "alpine"}, "alpine"]}
    ),
    "entry_without_target": json.dumps({"Results": [{"Class": "os-pkgs", "Type": "alpine"}]}),
    "vulnerabilities_wrong_type": json.dumps(
        {
            "Results": [
                {
                    "Target": "alpine (alpine 3.24.4)",
                    "Class": "os-pkgs",
                    "Type": "alpine",
                    "Vulnerabilities": {},
                }
            ]
        }
    ),
    "no_results_key": json.dumps({}),
    "empty_results": json.dumps({"Results": []}),
    "null_results": json.dumps({"Results": None}),
    "not_json": "scanner crashed",
    "not_an_object": json.dumps([]),
}


def load(monkeypatch: pytest.MonkeyPatch, name: str):
    monkeypatch.syspath_prepend(str(SCRIPTS))
    specification = importlib.util.spec_from_file_location(f"caller_{name}", SCRIPTS / f"{name}.py")
    assert specification is not None and specification.loader is not None
    module = importlib.util.module_from_spec(specification)
    specification.loader.exec_module(module)
    return module


class Docker:
    """Record Docker calls and answer scans with a fixed report or a scanner error."""

    def __init__(self, report: str | None = CLEAN) -> None:
        self.report = report
        self.calls: list[tuple[str, ...]] = []

    def __call__(self, *arguments: str) -> str:
        self.calls.append(arguments)
        if arguments[:1] == ("info",):
            return "linux"
        if "{{json .Config}}" in arguments:
            return json.dumps(APPLICATION)
        if "/app/.venv/bin/python" in arguments:
            project = SCRIPTS.parents[1] / "evaluation/src/evaluation"
            return "\n".join(
                sha256(path.read_bytes()).hexdigest() for path in sorted(project.glob("*.py"))
            )
        if PINNED_SCANNER in arguments:
            if self.report is None:
                raise subprocess.CalledProcessError(1, ["docker", *arguments])
            return self.report
        return ""

    def scans(self) -> list[tuple[str, ...]]:
        return [call for call in self.calls if PINNED_SCANNER in call]

    def builds(self) -> list[tuple[str, ...]]:
        return [call for call in self.calls if call[:1] == ("build",)]

    def removed_images(self) -> list[str]:
        return [call[2] for call in self.calls if call[:2] == ("image", "rm")]

    def removed_volumes(self) -> list[str]:
        return [call[-1] for call in self.calls if call[:2] == ("volume", "rm")]


def tag(build: tuple[str, ...]) -> str:
    return build[build.index("--tag") + 1]


def shape(scan: tuple[str, ...]) -> tuple[str, ...]:
    """A scan command with the per-run image and cache names replaced."""
    return tuple(
        "<cache>:/root/.cache" if item.endswith(":/root/.cache") else item for item in scan[:-1]
    ) + ("<image>",)


class Halt(Exception):
    """Stops the smoke run right after the scans so no container or browser is needed."""


@pytest.fixture
def smoke(monkeypatch: pytest.MonkeyPatch):
    images = load(monkeypatch, "test_images")

    def halt(image: str, service: str) -> None:
        raise Halt

    monkeypatch.setattr(images, "offline", halt)
    return images


def test_smoke_scans_each_actual_built_image_before_removal(smoke, monkeypatch) -> None:
    docker = Docker()
    monkeypatch.setattr(smoke, "docker", docker)
    with pytest.raises(Halt):
        smoke.main()
    builds = docker.builds()
    assert len(builds) == 3
    runtime, management, evaluation = (tag(build) for build in builds)
    assert builds[0][-1] == "code/backend"
    assert builds[1][-1] == "code/management"
    assert any(item.startswith("PUBLIC_API_URL=http://127.0.0.1:") for item in builds[1])
    assert builds[2][-1] == "code/evaluation"
    assert "--target" not in builds[2]
    assert [scan[-1] for scan in docker.scans()] == [runtime, management, evaluation]
    boot, probe = [
        c for c in docker.calls if c[0] == "run" and evaluation in c and PINNED_SCANNER not in c
    ]
    assert boot[-1] == evaluation and "--entrypoint" not in boot
    assert "/app/.venv/bin/python" in probe
    assert "sys.addaudithook" in probe[-1] and "socket.connect" in probe[-1]
    assert "create_app(" in probe[-1] and "await purge(" in probe[-1]
    for call in (boot, probe):
        assert call[call.index("--network") + 1] == "none"
        assert "--read-only" in call
        assert docker.calls.index(docker.scans()[-1]) < docker.calls.index(call)
    last_scan = max(index for index, call in enumerate(docker.calls) if PINNED_SCANNER in call)
    first_removal = min(
        index for index, call in enumerate(docker.calls) if call[:2] == ("image", "rm")
    )
    assert last_scan < first_removal
    assert sorted(docker.removed_images()) == sorted([runtime, management, evaluation])
    assert len(docker.removed_volumes()) == 1
    assert ("volume", "create", docker.removed_volumes()[0]) in docker.calls
    cache_creation = ("volume", "create", docker.removed_volumes()[0])
    assert docker.calls.index(cache_creation) < docker.calls.index(builds[0])


@pytest.mark.parametrize(
    "change",
    [
        {"Cmd": ["python"]},
        {"Cmd": ["/bin/true"]},
        {"Env": ["EVALUATION_ALLOW_REAL_PERSONAL_DATA=true"]},
        {"Env": ["AZURE_OPENAI_ENDPOINT=unexpected"]},
        {"Entrypoint": ["sh"]},
        {"User": "root"},
        {"ExposedPorts": {"80/tcp": {}}},
        {"Healthcheck": {"Test": ["CMD", "python"]}},
    ],
)
def test_evaluation_refuses_unexpected_configuration_before_boot(
    smoke, monkeypatch, change
) -> None:
    def inspect(*args):
        assert args[:2] == ("image", "inspect")
        return json.dumps(APPLICATION | change)

    monkeypatch.setattr(smoke, "docker", inspect)
    with pytest.raises(RuntimeError, match="unexpected_evaluation_configuration"):
        smoke.verify_evaluation("candidate")


def test_evaluation_requires_matching_packaged_content(smoke, monkeypatch) -> None:
    def stale(*args):
        return "stale" if "--entrypoint" in args else Docker()(*args)

    monkeypatch.setattr(smoke, "docker", stale)
    with pytest.raises(RuntimeError, match="evaluation_image_content_mismatch"):
        smoke.verify_evaluation("candidate")


def test_smoke_and_audit_use_identical_scanner_arguments(smoke, monkeypatch) -> None:
    smoke_docker = Docker()
    monkeypatch.setattr(smoke, "docker", smoke_docker)
    with pytest.raises(Halt):
        smoke.main()
    audits = load(monkeypatch, "audit_dependencies")
    audit_docker = Docker()
    monkeypatch.setattr(audits, "docker", audit_docker)
    assert audits.audit_images() == {"images": 4, "high_or_critical": 0}
    (evaluation,) = [build for build in audit_docker.builds() if build[-1] == "code/evaluation"]
    assert "--target" not in evaluation
    assert tag(evaluation) in [scan[-1] for scan in audit_docker.scans()]
    assert tag(evaluation) in audit_docker.removed_images()
    smoke_shapes = {shape(scan) for scan in smoke_docker.scans()}
    audit_shapes = {shape(scan) for scan in audit_docker.scans()}
    assert len(smoke_shapes) == 1
    assert smoke_shapes == audit_shapes
    (command,) = smoke_shapes
    for expected in (
        PINNED_SCANNER,
        "--scanners",
        "vuln",
        "HIGH,CRITICAL",
        "--exit-code",
        "1",
        "json",
    ):
        assert expected in command
    assert audits.SCANNER == PINNED_SCANNER


@pytest.mark.parametrize("failure", sorted(FAILURES))
def test_smoke_fails_closed_and_still_removes_images_on_scan_failure(
    smoke, monkeypatch, failure: str
) -> None:
    docker = Docker(FAILURES[failure])
    monkeypatch.setattr(smoke, "docker", docker)
    with pytest.raises((RuntimeError, subprocess.CalledProcessError)) as raised:
        smoke.main()
    assert not isinstance(raised.value, Halt)
    assert not [call for call in docker.calls if call[:1] in {("create",), ("start",)}]
    assert sorted(docker.removed_images()) == sorted(tag(build) for build in docker.builds())
    assert len(docker.removed_images()) == 1
    assert len(docker.removed_volumes()) == 1


@pytest.mark.parametrize("failure", sorted(FAILURES))
def test_audit_fails_closed_and_still_removes_images_on_scan_failure(
    monkeypatch, failure: str
) -> None:
    audits = load(monkeypatch, "audit_dependencies")
    docker = Docker(FAILURES[failure])
    monkeypatch.setattr(audits, "docker", docker)
    with pytest.raises((RuntimeError, subprocess.CalledProcessError)):
        audits.audit_images()
    assert len(docker.removed_images()) == 1
    assert len(docker.removed_volumes()) == 1


@pytest.mark.parametrize("failed_build", ["code/backend", "code/management", "code/evaluation"])
def test_smoke_removes_images_when_a_build_fails(smoke, monkeypatch, failed_build) -> None:
    docker = Docker()
    build_error = subprocess.CalledProcessError(1, ["docker", "build", failed_build])

    def failing(*arguments: str) -> str:
        if arguments[:1] == ("build",) and arguments[-1] == failed_build:
            docker.calls.append(arguments)
            raise build_error
        return docker(*arguments)

    monkeypatch.setattr(smoke, "docker", failing)
    with pytest.raises(subprocess.CalledProcessError) as raised:
        smoke.main()
    assert raised.value is build_error
    expected_images = [tag(build) for build in docker.builds()[:-1]]
    assert docker.removed_images() == expected_images[::-1]
    assert [scan[-1] for scan in docker.scans()] == expected_images
    assert len(docker.removed_volumes()) == 1


@pytest.mark.parametrize("caller", ["smoke", "audit"])
def test_cache_creation_failure_prevents_builds_and_cleanup(monkeypatch, smoke, caller) -> None:
    module = smoke if caller == "smoke" else load(monkeypatch, "audit_dependencies")
    docker = Docker()
    cache_error = subprocess.CalledProcessError(1, ["docker", "volume", "create"])

    def failing(*arguments: str) -> str:
        if arguments[:2] == ("volume", "create"):
            docker.calls.append(arguments)
            raise cache_error
        return docker(*arguments)

    monkeypatch.setattr(module, "docker", failing)
    with pytest.raises(subprocess.CalledProcessError) as raised:
        module.main() if caller == "smoke" else module.audit_images()
    assert raised.value is cache_error
    assert not docker.builds()
    assert not docker.scans()
    assert not docker.removed_images()
    assert not docker.removed_volumes()


@pytest.mark.parametrize("caller", ["smoke", "audit"])
@pytest.mark.parametrize("failure", ["first_scan", "later_build"])
def test_each_built_image_is_scanned_before_removal(monkeypatch, smoke, caller, failure) -> None:
    module = smoke if caller == "smoke" else load(monkeypatch, "audit_dependencies")
    docker = Docker(None if failure == "first_scan" else CLEAN)
    build_error = subprocess.CalledProcessError(1, ["docker", "build"])

    def failing(*arguments: str) -> str:
        if arguments[:1] == ("build",) and len(docker.builds()) == 1:
            docker.calls.append(arguments)
            raise build_error
        return docker(*arguments)

    monkeypatch.setattr(module, "docker", failing)
    with pytest.raises(subprocess.CalledProcessError):
        module.main() if caller == "smoke" else module.audit_images()
    builds = docker.builds()
    assert len(builds) == (1 if failure == "first_scan" else 2)
    built = tag(builds[0])
    assert [scan[-1] for scan in docker.scans()] == [built]
    assert docker.removed_images() == [built]
    assert docker.calls.index(docker.scans()[0]) < docker.calls.index(("image", "rm", built))
    assert not [call for call in docker.calls if call[:1] in {("create",), ("start",)}]


@pytest.mark.parametrize("fail_cache", [False, True])
def test_smoke_preserves_scan_error_and_attempts_all_cleanup(
    smoke, monkeypatch, fail_cache
) -> None:
    docker = Docker()
    scan_error = subprocess.CalledProcessError(1, ["docker", "scan"])

    def failing(*arguments: str) -> str:
        if PINNED_SCANNER in arguments and len(docker.scans()) == 1:
            docker.calls.append(arguments)
            raise scan_error
        if arguments[:2] == ("image", "rm") and not docker.removed_images():
            docker.calls.append(arguments)
            raise subprocess.CalledProcessError(2, ["docker", *arguments])
        if arguments[:2] == ("volume", "rm") and fail_cache:
            docker.calls.append(arguments)
            raise subprocess.CalledProcessError(3, ["docker", *arguments])
        return docker(*arguments)

    monkeypatch.setattr(smoke, "docker", failing)
    with pytest.raises(subprocess.CalledProcessError) as raised:
        smoke.main()
    assert raised.value is scan_error
    assert docker.removed_images() == [tag(build) for build in reversed(docker.builds())]
    assert len(docker.removed_volumes()) == 1
    assert len(raised.value.__notes__) == (2 if fail_cache else 1)
    assert "image" in raised.value.__notes__[0]
    if fail_cache:
        assert "volume" in raised.value.__notes__[1]


def test_smoke_fails_on_cleanup_error_without_a_primary_error(smoke, monkeypatch) -> None:
    docker = Docker()
    removal_error = subprocess.CalledProcessError(2, ["docker", "image", "rm"])

    def failing(*arguments: str) -> str:
        if "{{.Config.User}}" in arguments:
            return "10001:10001"
        if arguments[:2] == ("image", "rm") and not docker.removed_images():
            docker.calls.append(arguments)
            raise removal_error
        return docker(*arguments)

    class Client:
        def __init__(self, **kwargs):
            pass

        def __enter__(self):
            return self

        def __exit__(self, *args):
            pass

        def get(self, url):
            return self

        def raise_for_status(self):
            pass

    monkeypatch.setattr(smoke, "docker", failing)
    monkeypatch.setattr(smoke, "offline", lambda *args: None)
    monkeypatch.setattr(smoke, "create", lambda *args: "container")
    monkeypatch.setattr(smoke, "wait_ready", lambda *args: None)
    monkeypatch.setattr(smoke, "verify_response", lambda *args: None)
    monkeypatch.setattr(smoke, "verify_browser", lambda *args: None)
    monkeypatch.setattr(smoke, "verify_start_address", lambda *args: None)
    monkeypatch.setattr(smoke.httpx, "Client", Client)
    with pytest.raises(subprocess.CalledProcessError) as raised:
        smoke.main()
    assert raised.value is removal_error
    assert len(docker.removed_images()) == 3
    assert len(docker.removed_volumes()) == 1
