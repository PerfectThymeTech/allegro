"""Owned-process and readiness-identity regressions for the local smoke harness."""

import importlib.util
import json
import socket
import sys
from contextlib import nullcontext
from pathlib import Path
from types import SimpleNamespace

import httpx
import psutil
import pytest

SPECIFICATION = importlib.util.spec_from_file_location(
    "caller_smoke",
    Path(__file__).resolve().parents[1] / "scripts/smoke.py",
)
assert SPECIFICATION is not None and SPECIFICATION.loader is not None
SMOKE = importlib.util.module_from_spec(SPECIFICATION)
sys.modules[SPECIFICATION.name] = SMOKE
SPECIFICATION.loader.exec_module(SMOKE)


def test_smoke_loads_local_settings_without_shell_activation(monkeypatch, tmp_path):
    monkeypatch.setattr(SMOKE, "ROOT", tmp_path)
    for key in (
        "UV_DEFAULT_INDEX",
        "NPM_CONFIG_REGISTRY",
        "BUN_CONFIG_DEFAULT_REGISTRY",
        "CI",
        "GITHUB_ACTIONS",
    ):
        monkeypatch.delenv(key, raising=False)
    settings = tmp_path / "code/.local/feeds.toml"
    settings.parent.mkdir(parents=True)
    settings.write_text(
        '[environment]\nUV_DEFAULT_INDEX = "https://mirror.example.invalid/simple"\n'
        'NPM_CONFIG_REGISTRY = "https://mirror.example.invalid/npm/"\n'
    )
    values = SMOKE.build_environment()
    assert values["UV_DEFAULT_INDEX"] == "https://mirror.example.invalid/simple"
    assert values["NPM_CONFIG_REGISTRY"] == "https://mirror.example.invalid/npm/"
    assert values["UV_NO_SYNC"] == "1"
    monkeypatch.setenv("BUN_CONFIG_DEFAULT_REGISTRY", "https://explicit.example.invalid/bun/")
    assert (
        SMOKE.build_environment()["BUN_CONFIG_DEFAULT_REGISTRY"]
        == "https://explicit.example.invalid/bun/"
    )


def test_allocated_ports_are_distinct_and_released() -> None:
    ports = SMOKE.free_ports(3)
    assert len(set(ports)) == 3
    listeners = []
    try:
        for port in ports:
            listener = socket.socket()
            listeners.append(listener)
            listener.bind(("127.0.0.1", port))
    finally:
        for listener in listeners:
            listener.close()


def test_foreign_application_cannot_satisfy_readiness(monkeypatch: pytest.MonkeyPatch) -> None:
    def response(request: httpx.Request) -> httpx.Response:
        return httpx.Response(
            200,
            json={"status": "ready"},
            headers={"X-Caller-Instance": "unowned"},
        )

    client = httpx.Client(transport=httpx.MockTransport(response))
    monkeypatch.setattr(SMOKE.httpx, "Client", lambda **arguments: client)
    with pytest.raises(RuntimeError, match="smoke_response_from_unowned_process"):
        SMOKE.wait_ready(
            {"runtime": "http://127.0.0.1:1", "management": "http://127.0.0.1:2"},
            "owned",
            [SimpleNamespace(poll=lambda: None)],
        )


def test_early_exit_is_not_ready() -> None:
    with pytest.raises(RuntimeError, match="smoke_application_exited_before_ready"):
        SMOKE.wait_ready({}, "owned", [SimpleNamespace(poll=lambda: 1)])


def test_unowned_frontend_port_is_rejected() -> None:
    with socket.socket() as listener:
        listener.bind(("127.0.0.1", 0))
        listener.listen()
        port = listener.getsockname()[1]
        assert SMOKE.owns_port([], port) is False
        assert SMOKE.owns_port([psutil.Process()], port) is True


def test_process_tree_is_cleaned(tmp_path: Path) -> None:
    marker = tmp_path / "child-pid.txt"
    source = (
        "import pathlib,subprocess,sys; from threading import Event; "
        "child=subprocess.Popen([sys.executable,'-c',"
        "'from threading import Event; Event().wait()']); "
        "pathlib.Path(sys.argv[1]).write_text(str(child.pid)); Event().wait()"
    )
    process = psutil.Popen([sys.executable, "-c", source, str(marker)])
    try:
        from threading import Event
        from time import monotonic

        deadline = monotonic() + 10
        while not marker.exists() and monotonic() < deadline:
            Event().wait(0.01)
        assert marker.exists()
        child = psutil.Process(int(marker.read_text()))
        SMOKE.stop([process])
        assert not process.is_running()
        assert not child.is_running() or child.status() == psutil.STATUS_ZOMBIE
    finally:
        SMOKE.stop([process])


@pytest.fixture
def images(monkeypatch: pytest.MonkeyPatch):
    monkeypatch.syspath_prepend(str(Path(__file__).resolve().parents[1] / "scripts"))
    specification = importlib.util.spec_from_file_location(
        "caller_images",
        Path(__file__).resolve().parents[1] / "scripts/test_images.py",
    )
    assert specification is not None and specification.loader is not None
    module = importlib.util.module_from_spec(specification)
    specification.loader.exec_module(module)
    return module


def test_image_creation_is_loopback_and_hardened(images, monkeypatch: pytest.MonkeyPatch) -> None:
    commands = []
    monkeypatch.setattr(
        images, "docker", lambda *arguments: commands.append(arguments) or "owned-id"
    )
    assert images.create("candidate", 12345, 3000, "a" * 32) == "owned-id"
    command = commands[0]
    assert command[0] == "create"
    assert command[command.index("--publish") + 1] == "127.0.0.1:12345:3000"
    assert command[command.index("--cap-drop") + 1] == "ALL"
    assert command[command.index("--security-opt") + 1] == "no-new-privileges:true"
    assert "--privileged" not in command
    assert "CALLER_INSTANCE_ID=" + "a" * 32 in command


def test_editor_build_module_override_survives_frontend_reinitialization(monkeypatch, tmp_path):
    commands = []
    restored = []
    child = SimpleNamespace(wait=lambda **kwargs: 1)

    def spawn(command, **options):
        commands.append(options["env"])
        assert options["stdin"] == SMOKE.subprocess.DEVNULL
        return child

    monkeypatch.setattr(SMOKE, "ROOT", tmp_path)
    monkeypatch.setattr(SMOKE, "free_ports", lambda count: [12345, 12346])
    monkeypatch.setattr(SMOKE.psutil, "Popen", spawn)
    monkeypatch.setattr(SMOKE, "stop", lambda processes: None)
    monkeypatch.setattr(SMOKE, "restore_frontend_lock", lambda: restored.append(True))
    with pytest.raises(RuntimeError, match="editor_frontend_build_failed"):
        with SMOKE.running_configuration_editor(
            graph={}, identities=("manager-one",), mode="local"
        ):
            pytest.fail("failed_editor_compile_was_accepted")
    assert len(commands) == 1
    assert commands[0]["APP_MODULE_IMPORT"] == "tests.editor_app"
    assert commands[0]["PYTHONUTF8"] == "1"
    assert commands[0]["PYTHONIOENCODING"] == "utf-8"
    encoded = SMOKE.subprocess.run(
        [sys.executable, "-c", "import sys; sys.stdout.write(chr(10003))"],
        env=commands[0],
        stdin=SMOKE.subprocess.DEVNULL,
        capture_output=True,
        check=True,
        timeout=10,
    )
    assert encoded.stdout == b"\xe2\x9c\x93"
    assert restored == [True]


def test_editor_rebuilds_for_each_origin_and_discards_failed_host_state(monkeypatch, tmp_path):
    inputs = [(1, "one"), (1, "one"), (2, "one"), (2, "two")]
    ports = iter((12000 + 2 * i, 12001 + 2 * i) for i in range(len(inputs)))
    roots, instances, children, events = [], set(), [], []

    def spawn(command, *, env, **options):
        fixture = Path(env["CALLER_EDITOR_TEST_FIXTURE"])
        root = fixture.parent
        data = json.loads(fixture.read_text())
        web = Path(env["REFLEX_WEB_WORKDIR"])
        assert web == root / "web"
        assert data["origin"] == env["API_URL"] == f"https://127.0.0.1:{data['port']}"
        if "compile_frontend" in command[-1]:
            assert not children and root not in roots
            assert env["CALLER_INSTANCE_ID"] not in instances
            instances.add(env["CALLER_INSTANCE_ID"])
            revision, identity = inputs[len(roots)]
            assert data["graph"] == {"revision": revision} and data["identities"] == [identity]
            roots.append(root)
            events.append("compile")

            def wait(*, timeout):
                web.mkdir()
                (web / "origin").write_text(data["origin"])
                events.append("built")
                return 0

            child = SimpleNamespace(wait=wait)
        else:
            assert "run_server" in command[-1] and env["__REFLEX_SKIP_COMPILE"] == "true"
            assert (web / "origin").read_text() == data["origin"]
            assert root == roots[-1] and len(children) == 1
            with (root / "sessions.json").open("x") as stream:
                json.dump({data["identities"][0]: {}}, stream)
            events.append("serve")
            child = SimpleNamespace(poll=lambda: None, instance=env["CALLER_INSTANCE_ID"])
        children.append(child)
        return child

    def client(*, verify, trust_env, **options):
        assert verify == str(roots[-1] / "certificate.pem") and not trust_env
        response = SimpleNamespace(
            headers={"X-Caller-Instance": children[-1].instance}, raise_for_status=lambda: None
        )
        return nullcontext(SimpleNamespace(get=lambda url: response))

    def stop(processes):
        assert processes == children and len(children) == 2
        children.clear()
        events.append("stop")

    monkeypatch.setattr(SMOKE, "ROOT", tmp_path)
    monkeypatch.setattr(SMOKE, "free_ports", lambda count: next(ports))
    monkeypatch.setattr(SMOKE.psutil, "Popen", spawn)
    monkeypatch.setattr(SMOKE.ssl, "create_default_context", lambda *, cafile: cafile)
    monkeypatch.setattr(SMOKE.httpx, "Client", client)
    monkeypatch.setattr(SMOKE, "owns_port", lambda processes, port: processes == children)
    monkeypatch.setattr(SMOKE, "stop", stop)
    monkeypatch.setattr(SMOKE, "restore_frontend_lock", lambda: events.append("restore"))
    for i, (revision, identity) in enumerate(inputs):
        with pytest.raises(RuntimeError, match="body failed") if i == 0 else nullcontext():
            with SMOKE.running_configuration_editor(
                graph={"revision": revision}, identities=(identity,), mode="local"
            ) as host:
                assert host["ui"] == host["management"] == f"https://127.0.0.1:{12000 + 2 * i}"
                assert host["runtime"] == f"https://127.0.0.1:{12001 + 2 * i}"
                assert host["certificate"] == str(roots[-1] / "certificate.pem")
                assert host["sessions"] == {identity: {}}
                host["sessions"][identity]["dirty"] = True
                if i == 0:
                    raise RuntimeError("body failed")
        assert not roots[-1].exists() and not children
    assert events == ["compile", "built", "serve", "stop", "restore"] * len(inputs)


def test_editor_build_failure_reports_only_safe_category(monkeypatch, tmp_path):
    candidate = "sensitive-editor-fixture-must-not-leak"
    child = SimpleNamespace(wait=lambda **options: 1)

    def spawn(*arguments, **options):
        options["stdout"].write("Prerender: Request failed for /: timeout\n" + candidate)
        return child

    monkeypatch.setattr(SMOKE, "ROOT", tmp_path)
    monkeypatch.setattr(SMOKE, "free_ports", lambda count: [12345, 12346])
    monkeypatch.setattr(SMOKE.psutil, "Popen", spawn)
    monkeypatch.setattr(SMOKE, "stop", lambda processes: None)
    monkeypatch.setattr(SMOKE, "restore_frontend_lock", lambda: None)
    with pytest.raises(
        RuntimeError, match="editor_frontend_build_failed:frontend_prerender_failed"
    ) as rejected:
        with SMOKE.running_configuration_editor(
            graph={}, identities=("manager-one",), mode="local"
        ):
            pytest.fail("failed_build_was_accepted")
    assert candidate not in str(rejected.value)
    assert '"phase":"prerender"' in str(rejected.value)
    assert '"log_bytes":' in str(rejected.value)
    assert '"node_error":"none"' in str(rejected.value)


def test_editor_server_exit_reports_safe_metadata_without_retry(monkeypatch, tmp_path):
    from contextlib import nullcontext

    candidate = "sensitive-server-fixture-must-not-leak"
    children = []
    cleaned = []

    def spawn(*arguments, **options):
        child = SimpleNamespace(wait=lambda **keywords: 0, poll=lambda: 1)
        children.append(child)
        if len(children) == 2:
            options["stdout"].write("Traceback (most recent call last):\n" + candidate)
        return child

    monkeypatch.setattr(SMOKE, "ROOT", tmp_path)
    monkeypatch.setattr(SMOKE, "free_ports", lambda count: [12345, 12346])
    monkeypatch.setattr(SMOKE.psutil, "Popen", spawn)
    monkeypatch.setattr(SMOKE, "stop", lambda processes: cleaned.extend(processes))
    monkeypatch.setattr(SMOKE, "restore_frontend_lock", lambda: None)
    monkeypatch.setattr(SMOKE.ssl, "create_default_context", lambda **keywords: object())
    monkeypatch.setattr(SMOKE.httpx, "Client", lambda **keywords: nullcontext())
    with pytest.raises(
        RuntimeError, match="editor_process_exited_before_ready:unclassified:"
    ) as rejected:
        with SMOKE.running_configuration_editor(
            graph={}, identities=("manager-one",), mode="local"
        ):
            pytest.fail("exited_editor_server_was_accepted")
    assert candidate not in str(rejected.value)
    assert '"python_traceback":true' in str(rejected.value)
    assert '"log_bytes":' in str(rejected.value)
    assert len(children) == 2 and cleaned == children


def test_editor_uses_canonical_absolute_temporary_paths(monkeypatch, tmp_path):
    from contextlib import contextmanager

    monkeypatch.chdir(tmp_path)
    temporary = tmp_path / "relative-editor"
    temporary.mkdir()
    child = SimpleNamespace(wait=lambda **options: 1)
    environments = []

    @contextmanager
    def relative_directory(**options):
        yield "relative-editor"

    def spawn(*arguments, **options):
        environments.append(options["env"])
        return child

    monkeypatch.setattr(SMOKE, "ROOT", tmp_path)
    monkeypatch.setattr(SMOKE.tempfile, "TemporaryDirectory", relative_directory)
    monkeypatch.setattr(SMOKE.psutil, "Popen", spawn)
    monkeypatch.setattr(SMOKE, "free_ports", lambda count: [12345, 12346])
    monkeypatch.setattr(SMOKE, "stop", lambda processes: None)
    monkeypatch.setattr(SMOKE, "restore_frontend_lock", lambda: None)
    with pytest.raises(RuntimeError, match="editor_frontend_build_failed"):
        with SMOKE.running_configuration_editor(
            graph={}, identities=("manager-one",), mode="local"
        ):
            pytest.fail("failed_build_was_accepted")
    assert environments[0]["REFLEX_WEB_WORKDIR"] == str(temporary.resolve() / "web")
    assert environments[0]["CALLER_EDITOR_TEST_FIXTURE"] == str(
        temporary.resolve() / "fixture.json"
    )


def test_image_cleanup_targets_owned_ids_only(images, monkeypatch: pytest.MonkeyPatch) -> None:
    commands = []
    monkeypatch.setattr(images, "docker", lambda *arguments: commands.append(arguments) or "")
    images.cleanup(["owned-one", "owned-two"])
    assert commands == [("rm", "--force", "owned-two"), ("rm", "--force", "owned-one")]


@pytest.mark.parametrize("outcome", ["pass", "fail", "timeout"])
def test_image_browser_profile_and_owned_cleanup(images, monkeypatch, outcome):
    commands, cleaned = [], []

    class Child:
        def wait(self, *, timeout):
            assert timeout == 180
            if outcome == "timeout":
                raise images.subprocess.TimeoutExpired("owned-image-browser", timeout)
            return 1 if outcome == "fail" else 0

    child = Child()

    def spawn(command, **options):
        commands.append(command)
        assert options["env"]["CALLER_UI_URL"] == "http://127.0.0.1:12345"
        return child

    monkeypatch.setattr(images.psutil, "Popen", spawn)
    monkeypatch.setattr(images, "stop", lambda processes: cleaned.extend(processes))
    if outcome == "pass":
        images.verify_browser("http://127.0.0.1:12345")
    else:
        with pytest.raises((RuntimeError, images.subprocess.CalledProcessError)):
            images.verify_browser("http://127.0.0.1:12345")
    assert cleaned == [child]
    assert "tests/browser/test_shell.py" in commands[0]
    assert "tests/browser" not in commands[0]
    assert not any("test_configuration_editor" in value for value in commands[0])


def test_image_probe_rejects_foreign_response(images) -> None:
    response = httpx.Response(
        200,
        json={"status": "ready"},
        headers={"X-Caller-Instance": "foreign"},
        request=httpx.Request("GET", "http://127.0.0.1:12345/readyz"),
    )
    with pytest.raises(RuntimeError, match="image_response_from_unowned_container"):
        images.verify_response(response, "owned", "management")


def test_image_command_decodes_utf8_explicitly(images, monkeypatch: pytest.MonkeyPatch) -> None:
    def execute(arguments, **keywords):
        assert keywords["encoding"] == "utf-8"
        assert keywords["errors"] == "replace"
        return SimpleNamespace(stdout="docker-result\n")

    monkeypatch.setattr(images.subprocess, "run", execute)
    assert images.docker("version") == "docker-result"


@pytest.mark.parametrize(
    ("failure", "message", "expected"),
    [
        ("", "", ["passed", "passed", "passed"]),
        ("compile", "editor_frontend_build_failed", ["failed", "passed"]),
        ("compile_timeout", "timeout", ["timeout", "passed"]),
        ("timeout", "editor_readiness_deadline_exceeded", ["passed", "timeout", "passed"]),
        ("exit", "editor_process_exited_before_ready", ["passed", "error", "passed"]),
        ("foreign", "editor_response_from_unowned_process", ["passed", "error", "passed"]),
        ("cleanup", "cleanup failed", ["passed", "passed", "error"]),
        ("body", "body failed", ["passed", "passed", "passed"]),
    ],
)
def test_editor_spans_cover_owned_work(monkeypatch, tmp_path, failure, message, expected):
    events, children, stopped, roots, restored = [], [], [], [], []
    now = [10]

    def spawn(command, **options):
        fixture = Path(options["env"]["CALLER_EDITOR_TEST_FIXTURE"])
        roots.append(fixture.parent)
        if children:
            assert json.loads(fixture.read_text())["readiness_deadline"] == 130
            (fixture.parent / "sessions.json").write_text("{}")
            if failure == "timeout":
                now[0] += 121

        def wait(*, timeout):
            assert timeout == 300
            if failure == "compile_timeout":
                raise SMOKE.psutil.TimeoutExpired(timeout)
            return int(failure == "compile")

        child = SimpleNamespace(wait=wait, poll=lambda: 1 if failure == "exit" else None)
        children.append(child)
        return child

    def restore():
        restored.append(True)
        if failure == "cleanup":
            raise RuntimeError("cleanup failed")

    def record(name, seconds, outcome):
        if outcome != "incomplete":
            assert seconds >= 0
            events.append((name, outcome, roots[0].exists()))

    response = SimpleNamespace(
        headers={"X-Caller-Instance": "other" if failure == "foreign" else "owned"},
        raise_for_status=lambda: None,
    )
    monkeypatch.setattr(SMOKE, "ROOT", tmp_path)
    monkeypatch.setattr(SMOKE, "time", SimpleNamespace(monotonic=lambda: now[0]))
    monkeypatch.setattr(SMOKE, "uuid4", lambda: SimpleNamespace(hex="owned"))
    monkeypatch.setattr(SMOKE.psutil, "Popen", spawn)
    monkeypatch.setattr(SMOKE, "stop", lambda processes: stopped.extend(processes))
    monkeypatch.setattr(SMOKE, "restore_frontend_lock", restore)
    monkeypatch.setattr(SMOKE, "owns_port", lambda processes, port: processes == children)
    monkeypatch.setattr(SMOKE.ssl, "create_default_context", lambda **kwargs: object())
    client = SimpleNamespace(get=lambda url: response)
    monkeypatch.setattr(SMOKE.httpx, "Client", lambda **kwargs: nullcontext(client))
    error = SMOKE.psutil.TimeoutExpired if failure == "compile_timeout" else RuntimeError
    with pytest.raises(error, match=message) if failure else nullcontext():
        with SMOKE.running_configuration_editor(
            graph={}, identities=("one",), mode="local", phase=record
        ):
            if failure == "body":
                raise RuntimeError("body failed")
    names = ["compile", "cleanup"]
    if not failure.startswith("compile"):
        names.insert(1, "readiness")
    assert events == [(n, s, n != "cleanup") for n, s in zip(names, expected, strict=True)]
    assert stopped == children and restored == [True]


@pytest.mark.parametrize("failure", [False, True])
def test_shell_spans_follow_each_host_through_cleanup(monkeypatch, failure):
    cleaned, roots = [], []

    def ready(urls, instance, processes):
        assert instance and len(processes) == 2
        if failure:
            raise TimeoutError("smoke_readiness_deadline_exceeded")

    def spawn(command, **options):
        roots.append(Path(options["stdout"].name).parent)
        return object()

    monkeypatch.setattr(SMOKE.psutil, "Popen", spawn)
    monkeypatch.setattr(SMOKE, "wait_ready", ready)
    monkeypatch.setattr(SMOKE, "stop", lambda processes: cleaned.extend(processes))
    monkeypatch.setattr(SMOKE, "restore_frontend_lock", lambda: None)
    for _ in range(2):
        events = []
        with pytest.raises(TimeoutError, match="smoke_readiness") if failure else nullcontext():
            with SMOKE.running_apps(phase=lambda *args, log=events: log.append(args)):
                assert roots[-1].exists()
        assert [(name, status) for name, _, status in events if status != "incomplete"] == [
            ("readiness", "timeout" if failure else "passed"),
            ("cleanup", "passed"),
        ]
        assert not roots[-1].exists()
    assert len(cleaned) == 4
