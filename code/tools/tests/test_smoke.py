"""Owned-process and readiness-identity regressions for the local smoke harness."""

import importlib.util
import json
import os
import shutil
import socket
import subprocess
import sys
from contextlib import contextmanager, nullcontext
from io import StringIO
from pathlib import Path
from threading import Event
from time import monotonic
from types import SimpleNamespace
from unittest.mock import Mock

import httpx
import process_checks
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


@pytest.mark.parametrize("survives", [False, True])
def test_worker_check_on_windows_waits_and_reports_a_survivor(monkeypatch, survives):
    monkeypatch.setattr(process_checks, "os", SimpleNamespace(name="nt"), raising=False)
    worker = Mock(spec=psutil.Process)
    worker.status.return_value = psutil.STATUS_RUNNING
    if survives:
        worker.wait.side_effect = psutil.TimeoutExpired(5)
    with pytest.raises(psutil.TimeoutExpired) if survives else nullcontext():
        process_checks.assert_stopped(worker)
    worker.wait.assert_called_once_with(timeout=5)


def test_windows_check_accepts_already_gone_worker(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(process_checks, "os", SimpleNamespace(name="nt"))
    worker = Mock(spec=psutil.Process)
    worker.wait.side_effect = psutil.NoSuchProcess(123)

    process_checks.assert_stopped(worker)

    worker.wait.assert_called_once_with(timeout=5)


@pytest.mark.parametrize("outcome", ["success", "failure", "interrupt", "timeout"])
def test_owned_command_reaps_workers_before_disposal(checkout, outcome):
    tools = SMOKE.build_tools()
    marker = SMOKE.ROOT / "worker"
    worker = (
        "import socket,time,sys,pathlib,os; s=socket.socket(); s.bind(('127.0.0.1',0)); "
        "s.listen(); pathlib.Path(sys.argv[1]).write_text(f'{os.getpid()} {s.getsockname()[1]}'); "
        "time.sleep(60)"
    )
    source = (
        "import subprocess,sys,time,pathlib; "
        f"subprocess.Popen([sys.executable,'-c',{worker!r},sys.argv[1]]); "
        "print('registry=synthetic-setting',flush=True); "
        "p=pathlib.Path(sys.argv[1]);\nwhile not p.exists(): time.sleep(.01)\n"
        + {"success": "sys.exit(0)", "failure": "sys.exit(1)"}.get(outcome, "time.sleep(60)")
    )
    with socket.socket() as unrelated, tools.management_workspace() as work:
        unrelated.bind(("127.0.0.1", 0))
        unrelated.listen()
        try:
            with tools.owned_process(
                [sys.executable, "-c", source, str(marker)], cwd=work, env=dict(os.environ)
            ) as (process, output):
                deadline = monotonic() + 10
                while (not marker.exists() or not marker.stat().st_size) and monotonic() < deadline:
                    Event().wait(0.02)
                pid, port = map(int, marker.read_text().split())
                child = psutil.Process(pid)
                assert not list(work.rglob("*.log"))
                if outcome == "interrupt":
                    raise KeyboardInterrupt
                assert process.wait(timeout=0.1 if outcome == "timeout" else 5) == (
                    1 if outcome == "failure" else 0
                )
        except KeyboardInterrupt:
            assert outcome == "interrupt"
        except psutil.TimeoutExpired, subprocess.TimeoutExpired:
            assert outcome == "timeout"
        assert work.is_dir() and not process.is_running()
        process_checks.assert_stopped(child)
        assert unrelated.getsockopt(socket.SOL_SOCKET, socket.SO_ACCEPTCONN)
        with socket.socket() as probe:
            probe.bind(("127.0.0.1", port))
        assert output.size and not list(work.rglob("*.log"))
    assert not work.exists()


def test_stream_filters_split_and_oversized_records_without_losing_privacy_signal():
    output = SMOKE.build_tools().ChildOutput(b"private-marker")
    output.feed(b"raw=private-")
    output.feed(b'marker\n{"event":"test.re')
    output.feed(b'lay","outcome":"failure","reason_code":"raw-setting","secret":"x"}\n')
    output.feed(b'{"event":"test.relay","outcome":"failure","value":"')
    for _ in range(100):
        output.feed(b"x" * 8192)
    output.feed(b'"}\n{"event":"test.fake","outcome":"failure"}\n')
    output.feed(b'{"event":"test.relay.failure","outcome":"failure","browser_close":"1008",')
    output.feed(b'"error_code":"unapproved"}\n')
    assert output.events() == [
        {"event": "test.relay", "outcome": "failure"},
        {"event": "test.relay.failure", "outcome": "failure"},
    ]
    assert len(output.tail) == 65536
    with pytest.raises(RuntimeError, match="editor_private_marker_detected"):
        output.check_privacy()


@pytest.fixture
def windows_command(monkeypatch, tmp_path):
    tools = SMOKE.build_tools()
    job = Mock()
    process = Mock()
    process.poll.return_value = None
    reader = Mock(ident=1)
    monkeypatch.setattr(tools, "os", SimpleNamespace(name="nt"))
    monkeypatch.setattr(tools, "WindowsJob", lambda: job)
    monkeypatch.setattr(psutil, "Popen", lambda *args, **kwargs: process)
    monkeypatch.setattr(tools, "Thread", lambda **kwargs: reader)
    command = tools.owned_process(["worker"], cwd=tmp_path, env={}, marker=b"private-marker")
    return command, process, reader, job


@pytest.mark.parametrize("gone", [psutil.NoSuchProcess(123), ProcessLookupError()])
def test_fallback_kill_preserves_timeout_after_exit(windows_command, gone):
    command, process, reader, job = windows_command
    timeout = subprocess.TimeoutExpired("worker", 1)
    process.kill.side_effect = gone
    with pytest.raises(subprocess.TimeoutExpired) as caught:
        with command as (_, output):
            output.complete = True
            output.check_privacy = Mock(wraps=output.check_privacy)
            raise timeout

    assert caught.value is timeout
    job.terminate.assert_called_once_with()
    process.kill.assert_called_once_with()
    process.wait.assert_called_once_with(timeout=5)
    reader.join.assert_called_once_with(timeout=5)
    output.check_privacy.assert_called_once_with()
    job.kernel.CloseHandle.assert_called_once_with(job.handle)


def test_fallback_kill_propagates_denied_termination(windows_command):
    command, process, _, job = windows_command
    process.kill.side_effect = psutil.AccessDenied(123)
    with pytest.raises(psutil.AccessDenied):
        with command:
            raise subprocess.TimeoutExpired("worker", 1)
    job.kernel.CloseHandle.assert_called_once_with(job.handle)


@pytest.mark.parametrize("failure", ["process_output_incomplete", "editor_private_marker_detected"])
def test_fallback_kill_still_checks_output_after_exit(windows_command, failure):
    command, process, _, job = windows_command
    process.kill.side_effect = psutil.NoSuchProcess(123)
    with pytest.raises(RuntimeError, match=failure):
        with command as (_, output):
            if failure == "editor_private_marker_detected":
                output.feed(b"private-marker")
                output.complete = True
            raise subprocess.TimeoutExpired("worker", 1)
    job.kernel.CloseHandle.assert_called_once_with(job.handle)


def test_outer_timeout_reaps_nested_editor_group_before_disposal(checkout):
    tools = SMOKE.build_tools()
    marker = SMOKE.ROOT / "editor-worker"
    scripts = Path("code/tools/scripts")
    (SMOKE.ROOT / scripts).mkdir(parents=True)
    shutil.copyfile(tools.__file__, SMOKE.ROOT / scripts / "ci.py")
    worker = (
        "import os,pathlib,sys,time; "
        "pathlib.Path(sys.argv[1]).write_text(str(os.getpid())); time.sleep(30)"
    )
    editor = (
        "import subprocess,sys,time; "
        f"subprocess.Popen([sys.executable,'-c',{worker!r},sys.argv[1]]); time.sleep(30)"
    )
    parent = (
        "import os,sys,pathlib,time; sys.path.insert(0,sys.argv[1]); import ci\n"
        "with ci.management_workspace() as nested, "
        f"ci.owned_process([sys.executable,'-c',{editor!r},sys.argv[2]],"
        "cwd=nested,env=dict(os.environ)):\n"
        "    time.sleep(30)"
    )
    with tools.management_workspace() as work:
        with pytest.raises((subprocess.TimeoutExpired, psutil.TimeoutExpired)):
            with tools.owned_process(
                [sys.executable, "-c", parent, str(work / scripts), str(marker)],
                cwd=work,
                env=dict(os.environ),
            ) as (process, _):
                deadline = monotonic() + 10
                while not marker.exists() or not marker.stat().st_size:
                    assert process.poll() is None and monotonic() < deadline
                    Event().wait(0.02)
                child = psutil.Process(int(marker.read_text()))
                process.wait(timeout=0.1)
        assert work.exists()
        process_checks.assert_stopped(child)
    assert not work.exists() and not list((SMOKE.ROOT / "code/.local").iterdir())


@pytest.mark.parametrize("host", ["management", "smoke"])
def test_real_child_settings_never_reach_workspace_or_terminal(checkout, monkeypatch, capsys, host):
    tools = SMOKE.build_tools()
    monkeypatch.setattr(SMOKE, "build_tools", lambda: tools)
    monkeypatch.setattr(tools, "project_python", lambda project: Path(sys.executable))
    monkeypatch.setattr(tools, "run", lambda *args: None)
    monkeypatch.setenv("FIXTURE_SETTING", "https://" + "feedproxy" + ".example.invalid/")
    source = (
        "import os,sys,time,pathlib; "
        "print('registry=' + os.environ['FIXTURE_SETTING'],file=sys.stderr,flush=True); "
        "pathlib.Path('started').touch(); "
    )
    if host == "management":
        command = source + "sys.exit(1 if not pathlib.Path('../../process.log').exists() else 0)"
        with pytest.raises(RuntimeError, match="management_initialization_failed:unclassified"):
            tools.management(("-c", command))
    else:
        for project, module in (("backend/src", "uvicorn"), ("management", "reflex")):
            path = SMOKE.ROOT / "code" / project / (module + ".py")
            path.write_text(source + "time.sleep(30)")

        def ready(urls, instance, processes):
            deadline = monotonic() + 10
            while len(list(SMOKE.ROOT.rglob("started"))) < 2:
                assert all(process.poll() is None for process in processes)
                assert monotonic() < deadline
                Event().wait(0.02)

        monkeypatch.setattr(SMOKE, "wait_ready", ready)
        with SMOKE.running_apps():
            assert not list(SMOKE.ROOT.rglob("*.log"))
    assert not list(SMOKE.ROOT.rglob("*.log"))
    if any("feedproxy" in stream or "registry=" in stream for stream in capsys.readouterr()):
        pytest.fail("child_output_disclosed", pytrace=False)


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


@pytest.fixture
def checkout(monkeypatch, tmp_path):
    for key in list(os.environ):
        if key.startswith("GIT_"):
            monkeypatch.delenv(key)
    monkeypatch.setenv("GIT_CONFIG_GLOBAL", os.devnull)
    monkeypatch.setenv("GIT_CONFIG_NOSYSTEM", "1")
    subprocess.run(["git", "init", "-q", "--template="], cwd=tmp_path, check=True)
    (tmp_path / ".gitignore").write_text(".local/\n")
    lock = tmp_path / "code/management/reflex.lock/bun.lock"
    lock.parent.mkdir(parents=True)
    lock.write_bytes(b"reviewed")
    backend = tmp_path / "code/backend/src"
    backend.mkdir(parents=True)
    (backend / "input.py").touch()
    monkeypatch.setattr(SMOKE, "ROOT", tmp_path)
    return lock


def fake_commands(monkeypatch, spawn, stopped=None):
    original = SMOKE.build_tools

    def tools():
        module = original()

        @contextmanager
        def command(*args, **kwargs):
            stream = StringIO()
            process = spawn(*args, **kwargs, stdout=stream, stdin=subprocess.DEVNULL)
            output = module.ChildOutput()
            output.feed(stream.getvalue().encode())
            try:
                yield process, output
            finally:
                if stopped is not None:
                    assert kwargs["cwd"].is_dir()
                    stopped.append(process)

        module.owned_process = command
        return module

    monkeypatch.setattr(SMOKE, "build_tools", tools)


@pytest.mark.parametrize("nested", [False, True])
def test_smoke_host_owns_copy_until_children_stop(checkout, monkeypatch, nested):
    from contextlib import nullcontext

    root = SMOKE.ROOT
    tools = SMOKE.build_tools()
    started = []
    stopped = []

    def spawn(command, cwd, env, **options):
        assert cwd.is_relative_to(root / "code/.local")
        assert Path(command[0]).is_relative_to(root / "code" / cwd.name / ".venv")
        assert Path(env["UV_PROJECT_ENVIRONMENT"]) == root / "code" / cwd.name / ".venv"
        started.append(cwd)
        return cwd

    monkeypatch.setattr(SMOKE, "wait_ready", lambda *args: None)
    fake_commands(monkeypatch, spawn, stopped)
    with tools.management_workspace() if nested else nullcontext(root) as parent:
        monkeypatch.setattr(SMOKE, "ROOT", parent)
        with SMOKE.running_apps():
            project = started[-1]
            assert project.name == "management" and project != parent / "code/management"
            (project / "reflex.lock/bun.lock").write_bytes(b"generated")
            assert checkout.read_bytes() == b"reviewed"
            assert (parent / "code/management/reflex.lock/bun.lock").read_bytes() == b"reviewed"
        assert len(started) == 2 and stopped == started[::-1]
        assert not project.exists()


def test_smoke_shutdown_keeps_concurrent_edit(checkout, monkeypatch):
    stopped = []
    fake_commands(monkeypatch, lambda *args, **kwargs: object(), stopped)
    monkeypatch.setattr(SMOKE, "wait_ready", lambda *args: None)
    with pytest.raises(RuntimeError, match="^frontend_lock_conflict$"):
        with SMOKE.running_apps():
            checkout.write_bytes(b"edited")
    assert checkout.read_bytes() == b"edited" and len(stopped) == 2


def test_editor_build_module_override_survives_frontend_reinitialization(monkeypatch, checkout):
    commands = []
    child = SimpleNamespace(wait=lambda **kwargs: 1)

    def spawn(command, **options):
        commands.append(options["env"])
        assert options["cwd"].is_relative_to(SMOKE.ROOT / "code/.local")
        assert Path(command[0]).is_relative_to(checkout.parent.parent / ".venv")
        backend = Path(options["env"]["CALLER_EDITOR_BACKEND_PYTHON"])
        assert backend.is_relative_to(SMOKE.ROOT / "code/backend/.venv")
        (options["cwd"] / "reflex.lock/bun.lock").write_bytes(b"generated")
        return child

    monkeypatch.setattr(SMOKE, "free_ports", lambda count: [12345, 12346])
    fake_commands(monkeypatch, spawn)
    with pytest.raises(RuntimeError, match="editor_frontend_build_failed"):
        with SMOKE.running_configuration_editor(
            graph={}, identities=("manager-one",), mode="local"
        ):
            pytest.fail("failed_editor_compile_was_accepted")
    assert len(commands) == 1
    assert commands[0]["APP_MODULE_IMPORT"] == "tests.editor_app"
    assert commands[0]["PYTHONUTF8"] == "1"
    assert commands[0]["PYTHONIOENCODING"] == "utf-8"
    encoded = subprocess.run(
        [sys.executable, "-c", "import sys; sys.stdout.write(chr(10003))"],
        env=commands[0],
        stdin=subprocess.DEVNULL,
        capture_output=True,
        check=True,
        timeout=10,
    )
    assert encoded.stdout == b"\xe2\x9c\x93"
    assert checkout.read_bytes() == b"reviewed"
    assert not (SMOKE.ROOT / "code/management/test-results/editor-host.log").exists()


def test_editor_rebuilds_for_each_origin_and_discards_failed_host_state(monkeypatch, checkout):
    display = {"code": "TST", "name": "Test", "description": "Local", "tenant": "Synthetic"}
    inputs = [(1, "one"), (1, "one"), (2, "one"), (2, "two")]
    ports = iter((12000 + 2 * i, 12001 + 2 * i) for i in range(len(inputs)))
    roots, instances, children, events, stopped = [], set(), [], [], []

    def spawn(command, *, env, **options):
        fixture = Path(env["CALLER_EDITOR_TEST_FIXTURE"])
        root = fixture.parent
        data = json.loads(fixture.read_text())
        assert "test_lab" not in data
        web = Path(env["REFLEX_WEB_WORKDIR"])
        assert web == root / "web"
        assert data["origin"] == env["API_URL"] == f"https://127.0.0.1:{data['port']}"
        if "compile_frontend" in command[-1]:
            assert stopped == children and root not in roots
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
            assert root == roots[-1] and stopped == children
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

    monkeypatch.setattr(SMOKE, "free_ports", lambda count: next(ports))
    fake_commands(monkeypatch, spawn, stopped)
    monkeypatch.setattr(SMOKE.ssl, "create_default_context", lambda *, cafile: cafile)
    monkeypatch.setattr(SMOKE.httpx, "Client", client)
    monkeypatch.setattr(SMOKE, "owns_port", lambda processes, port: processes == children[-1:])
    for i, (revision, identity) in enumerate(inputs):
        with pytest.raises(RuntimeError, match="body failed") if i == 0 else nullcontext():
            with SMOKE.running_configuration_editor(
                graph={"revision": revision},
                identities=(identity,),
                mode="local",
                **({"shell_v2": display} if identity == "two" else {}),
            ) as host:
                assert host["ui"] == host["management"] == f"https://127.0.0.1:{12000 + 2 * i}"
                assert host["runtime"] == f"https://127.0.0.1:{12001 + 2 * i}"
                assert host["certificate"] == str(roots[-1] / "certificate.pem")
                assert host["sessions"] == {identity: {}}
                host["sessions"][identity]["dirty"] = True
                if i == 0:
                    raise RuntimeError("body failed")
        assert not roots[-1].exists() and stopped == children
        assert checkout.read_bytes() == b"reviewed"
    assert events == ["compile", "built", "serve"] * len(inputs)


def test_editor_build_failure_reports_only_safe_category(monkeypatch, checkout):
    candidate = "sensitive-editor-fixture-must-not-leak"
    child = SimpleNamespace(wait=lambda **options: 1)

    def spawn(*arguments, **options):
        options["stdout"].write("Prerender: Request failed for /: timeout\n" + candidate)
        return child

    monkeypatch.setattr(SMOKE, "free_ports", lambda count: [12345, 12346])
    fake_commands(monkeypatch, spawn)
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


@pytest.mark.parametrize("authorized", [True, False])
def test_nested_editor_failure_to_diagnostics_command(checkout, monkeypatch, authorized):
    from concurrent.futures import ThreadPoolExecutor

    root = SMOKE.ROOT
    scripts = root / "code/tools/scripts"
    scripts.mkdir(parents=True)
    for name in ("ci.py", "check_publication.py", "check_secrets.py"):
        shutil.copyfile(Path(SMOKE.__file__).with_name(name), scripts / name)
    tests = checkout.parents[1] / "tests"
    tests.mkdir()
    (tests / "__init__.py").touch()
    (tests / "editor_app.py").write_text(
        "import os, sys, time, pathlib\n"
        "def compile_frontend():\n"
        "    print('registry=' + os.environ['FIXTURE_SETTING'], flush=True)\n"
        "    print('Creating Production ', end='', flush=True)\n"
        "    gate = pathlib.Path(os.environ['FIXTURE_GATE'])\n"
        "    gate.touch()\n"
        "    deadline = time.monotonic() + 15\n"
        "    while gate.exists() and time.monotonic() < deadline: time.sleep(.01)\n"
        "    print('Build failed: ERR_MODULE_NOT_FOUND', file=sys.stderr)\n"
        "    sys.exit(1)\n"
    )
    gate = root / "ready"
    monkeypatch.setenv("FIXTURE_GATE", str(gate))
    monkeypatch.setenv("FIXTURE_SETTING", "https://" + "feedproxy" + ".example.invalid/")
    monkeypatch.setenv("GITHUB_ACTIONS", "true")
    monkeypatch.setenv("RUNNER_OS", "Windows" if authorized else "Linux")
    monkeypatch.setenv("GITHUB_RUN_ID", "123")
    monkeypatch.setenv("GITHUB_RUN_ATTEMPT", "2")
    tools = SMOKE.build_tools()
    source, target = tools.editor_paths()

    def fail_build():
        with SMOKE.running_configuration_editor(graph={}, identities=("test",), mode="local"):
            pytest.fail("failed build was accepted")

    with SMOKE.build_tools().management_workspace() as outer, ThreadPoolExecutor(1) as executor:
        tools.ROOT = outer
        monkeypatch.setattr(tools, "project_python", lambda project: Path(sys.executable))
        monkeypatch.setattr(SMOKE, "build_tools", lambda: tools)
        future = executor.submit(fail_build)
        try:
            deadline = monotonic() + 10
            while not gate.exists() and not future.done() and monotonic() < deadline:
                Event().wait(0.02)
            assert gate.exists()
            assert not list(root.rglob("*.log")) and not source.exists()
        finally:
            gate.unlink(missing_ok=True)
        with pytest.raises(RuntimeError, match="editor_frontend_build_failed") as failure:
            future.result(timeout=10)
        assert "registry=" not in str(failure.value) and "feedproxy" not in str(failure.value)
    assert source.exists() == authorized and not target.exists()
    result = subprocess.run(
        [sys.executable, str(scripts / "ci.py"), "diagnostics"],
        cwd=root,
        capture_output=True,
        timeout=30,
    )
    if authorized:
        assert result.returncode == 0 and not source.exists()
        assert json.loads(target.read_bytes())["node_error"] == "ERR_MODULE_NOT_FOUND"
        assert result.stdout.strip() == b"compiler_only_diagnostic_retained"
    else:
        assert result.returncode and not target.exists()
    for data in (result.stdout, result.stderr, *(p.read_bytes() for p in root.rglob("*.log"))):
        if b"feedproxy" in data or b"registry=" in data:
            pytest.fail("editor_output_disclosed", pytrace=False)


def test_editor_server_exit_reports_safe_metadata_without_retry(monkeypatch, checkout):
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

    monkeypatch.setattr(SMOKE, "free_ports", lambda count: [12345, 12346])
    fake_commands(monkeypatch, spawn, cleaned)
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


def test_editor_uses_canonical_absolute_temporary_paths(monkeypatch, tmp_path, checkout):
    monkeypatch.chdir(tmp_path)
    child = SimpleNamespace(wait=lambda **options: 1)
    environments = []

    def spawn(*arguments, **options):
        environments.append(options["env"])
        return child

    fake_commands(monkeypatch, spawn)
    monkeypatch.setattr(SMOKE, "free_ports", lambda count: [12345, 12346])
    with pytest.raises(RuntimeError, match="editor_frontend_build_failed"):
        with SMOKE.running_configuration_editor(
            graph={}, identities=("manager-one",), mode="local"
        ):
            pytest.fail("failed_build_was_accepted")
    temporary = Path(environments[0]["REFLEX_WEB_WORKDIR"]).parent
    assert temporary.is_relative_to(tmp_path.resolve() / "code/.local")
    assert temporary.is_absolute() and not temporary.exists()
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


def test_failed_image_build_names_the_step_and_category(images, monkeypatch) -> None:
    stderr = (
        "#20 ca-certificates installed\n" + "progress\n" * 1000 + "------\n"
        " > [prepared 18/18] RUN uv run --locked --no-dev reflex init --no-agents:\n"
        "1.203 Failed to download bun install script. private-detail\n"
        "1.203 Server error '503 Service Unavailable' for url 'https://private.invalid'\n"
        "------\nDockerfile:29\n--------------------\n"
    )

    def execute(arguments, **keywords):
        raise images.subprocess.CalledProcessError(1, arguments, stderr=stderr)

    monkeypatch.setattr(images.subprocess, "run", execute)
    with pytest.raises(images.subprocess.CalledProcessError) as raised:
        images.docker("build", "code/management")
    assert raised.value.__notes__ == ["image_build_failed:bun_download_failed:http_503:line_29"]


@pytest.mark.parametrize(
    ("failure", "message", "expected"),
    [
        ("", "", ["passed", "passed", "passed"]),
        ("compile", "editor_frontend_build_failed", ["failed", "passed"]),
        ("compile_timeout", "timeout", ["timeout", "passed"]),
        ("timeout", "editor_readiness_deadline_exceeded", ["passed", "timeout", "passed"]),
        ("exit", "editor_process_exited_before_ready", ["passed", "error", "passed"]),
        ("foreign", "editor_response_from_unowned_process", ["passed", "error", "passed"]),
        ("exit_cleanup", "cleanup failed", ["passed", "error", "error"]),
        ("cleanup", "cleanup failed", ["passed", "passed", "error"]),
        ("body", "body failed", ["passed", "passed", "passed"]),
    ],
)
def test_editor_spans_cover_owned_work(monkeypatch, checkout, failure, message, expected):
    events, children, roots = [], [], []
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

        child = SimpleNamespace(wait=wait, poll=lambda: 1 if failure.startswith("exit") else None)
        children.append(child)
        return child

    class Stopped(list):
        def append(self, child):
            super().append(child)
            if failure.endswith("cleanup") and len(self) == 2:
                raise RuntimeError("cleanup failed")

    def record(name, seconds, outcome):
        if outcome != "incomplete":
            assert seconds >= 0
            events.append((name, outcome, roots[0].exists()))

    response = SimpleNamespace(
        headers={"X-Caller-Instance": "other" if failure == "foreign" else "owned"},
        raise_for_status=lambda: None,
    )
    monkeypatch.setattr(SMOKE, "time", SimpleNamespace(monotonic=lambda: now[0]))
    monkeypatch.setattr(SMOKE, "uuid4", lambda: SimpleNamespace(hex="owned"))
    stopped = Stopped()
    fake_commands(monkeypatch, spawn, stopped)
    monkeypatch.setattr(SMOKE, "owns_port", lambda processes, port: processes == children[-1:])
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
    assert stopped == children and checkout.read_bytes() == b"reviewed"


@pytest.mark.parametrize("failure", [False, True])
def test_shell_spans_follow_each_host_through_cleanup(monkeypatch, checkout, failure):
    cleaned, roots = [], []

    def ready(urls, instance, processes):
        assert instance and len(processes) == 2
        if failure:
            raise TimeoutError("smoke_readiness_deadline_exceeded")

    def spawn(command, **options):
        roots.append(options["cwd"].parents[1])
        return object()

    fake_commands(monkeypatch, spawn, cleaned)
    monkeypatch.setattr(SMOKE, "wait_ready", ready)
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
