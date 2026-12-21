"""Synthetic-only provider and supervisor contracts, without Azure credentials or network."""

import json
import signal
from datetime import UTC, datetime
from functools import partial
from io import BytesIO
from pathlib import Path
from types import SimpleNamespace

import httpx
import pytest
from synthetic_fixtures import (
    REFUSED,
    combined_sizing,
    fixed_clock,
    portable_timer,
    redaction_sentinels,
    reviewed_release,
    substituted_release,
)
from test_synthetic_controller import control as control


@pytest.fixture
def worker(monkeypatch):
    monkeypatch.syspath_prepend(str(Path(__file__).resolve().parents[1]))
    from synthetic_evaluation import worker

    return worker


@pytest.fixture
def supervisor(worker):
    from synthetic_evaluation import supervisor

    return supervisor


@pytest.mark.parametrize(
    ("account", "suffix"),
    [("model", "openai.azure.com"), ("language", "cognitiveservices.azure.com")],
)
@pytest.mark.parametrize("length", [1, 2, 63, 64])
def test_synthetic_account_label_boundary_with_matching_dns(worker, account, suffix, length):
    host = "a" * length + "." + suffix
    args = ("https://" + host, "10.0.0.1", account, ["10.0.0.1"])
    if length in (2, 63):
        assert worker.private_host(*args) == host
    else:
        with pytest.raises(ValueError, match="^synthetic_request_refused$"):
            worker.private_host(*args)


@pytest.mark.parametrize(
    ("account", "suffix"),
    [("model", "openai.azure.com"), ("language", "cognitiveservices.azure.com")],
)
@pytest.mark.parametrize(("label", "valid"), [("a-b", True), ("a-", False), ("-a", False)])
def test_synthetic_account_label_ends_are_alphanumeric(worker, account, suffix, label, valid):
    host = label + "." + suffix
    args = ("https://" + host, "10.0.0.1", account, ["10.0.0.1"])
    if valid:
        assert worker.private_host(*args) == host
    else:
        with pytest.raises(ValueError, match="^synthetic_request_refused$"):
            worker.private_host(*args)


@pytest.mark.parametrize("answers", [[], ["1.1.1.1"], ["10.0.0.2"], ["10.0.0.1", "1.1.1.1"]])
def test_only_exact_private_addresses(worker, answers):
    url = "https://fixture.openai.azure.com"
    assert worker.private_host(url, "10.0.0.1", "model", ["10.0.0.1"]) == url[8:]
    with pytest.raises(ValueError):
        worker.private_host(url, "10.0.0.1", "model", answers)
    with pytest.raises(ValueError):
        worker.private_host(url + ".example.invalid", "10.0.0.1", "model", ["10.0.0.1"])


def test_stalled_private_lookup_cannot_block_the_monitor(worker, monkeypatch):
    import threading
    import time

    import synthetic_protocol as protocol

    started, release = threading.Event(), threading.Event()

    def stalled(*args, **kwargs):
        started.set()
        release.wait(2)
        return [(None, None, None, None, ("10.0.0.1", 443))]

    monkeypatch.setattr(protocol.socket, "getaddrinfo", stalled)
    try:
        with protocol._azure_deadline.set(time.monotonic() + 0.25):
            with pytest.raises(TimeoutError, match="synthetic_exchange_timeout"):
                protocol.private_host("https://fixture.blob.core.windows.net", "10.0.0.1", "blob")
        assert started.is_set()
    finally:
        release.set()


def responses():
    return {
        "model": {
            "model": "gpt-6-luna-2026-09-22",
            "choices": [{"finish_reason": "stop", "message": {"content": "OK"}}],
        },
        "detection": {
            "results": {
                "errors": [],
                "documents": [{"id": "1", "detectedLanguage": {"iso6391Name": "en"}}],
            }
        },
        "pii": {
            "results": {
                "errors": [],
                "documents": [
                    {
                        "id": "1",
                        "entities": [{"category": "Email", "text": "fixture@example.invalid"}],
                    }
                ],
            }
        },
    }


@pytest.mark.parametrize(
    "fault", ["wrong_model", "empty", "truncated", "language", "pii", "error", "none"]
)
def test_only_complete_smoke_passes(worker, fault):
    data = responses()
    if fault == "wrong_model":
        data["model"]["model"] = "unknown"
    elif fault == "empty":
        data["model"]["choices"] = []
    elif fault == "truncated":
        data["model"]["choices"][0]["finish_reason"] = "length"
    elif fault == "language":
        data["detection"]["results"]["documents"] = []
    elif fault == "pii":
        data["pii"]["results"]["documents"][0]["entities"] = []
    elif fault == "error":
        data["pii"]["results"]["errors"].append({"message": "must not echo"})
    if fault == "none":
        assert worker.score(data) == {"model": True, "detection": True, "pii": True}
        payloads = worker.payloads()
        assert payloads["model"]["store"] is False
        assert payloads["pii"]["parameters"]["loggingOptOut"] is True
        assert payloads["detection"]["parameters"]["loggingOptOut"] is True
    else:
        with pytest.raises(ValueError):
            worker.score(data)


@pytest.mark.parametrize("position", [0, 1], ids=["before", "after"])
@pytest.mark.parametrize(
    "entity",
    [
        None,
        "sentinel",
        {"text": "sentinel"},
        {"category": "Email"},
        {"category": 1, "text": "sentinel"},
        {"category": "Email", "text": []},
        {"category": " ", "text": "sentinel"},
        {"category": "Email", "text": ""},
    ],
)
def test_malformed_pii_invalidates_the_entire_match(worker, position, entity):
    data = responses()
    data["pii"]["results"]["documents"][0]["entities"].insert(position, entity)
    with pytest.raises(ValueError, match="synthetic_request_refused"):
        worker.score(data)


def test_valid_pii_match_with_other_entities(worker):
    data = responses()
    entities = data["pii"]["results"]["documents"][0]["entities"]
    entities.insert(0, {"category": "DateTime", "text": "Monday"})
    assert worker.score(data) == {"model": True, "detection": True, "pii": True}


@pytest.mark.parametrize("fault", ["startup", "paused", "cancel", "lost", "outstanding", "none"])
def test_final_send_checks_deadline_fence_and_never_retries(worker, fault):
    now = [1800 if fault == "startup" else 1799]
    events = []
    settlements = []

    def message(operation, body):
        events.append(operation)
        if operation == "settle":
            settlements.append(body)
        if operation == "reserve":
            return {"operation_id": "a" * 32, "ordinal": 500}
        if operation == "check" and fault == "cancel":
            raise ValueError("cancelled")
        return {"ok": True}

    def transport(kind, payload, before_send):
        if fault == "paused":
            now[0] += 1
        before_send()
        events.append("write")
        if fault == "lost":
            raise TimeoutError()
        if fault == "outstanding":
            now[0] += 2
        return responses()[kind]

    client = worker.Client(message, transport, lambda: now[0], 1800)
    if fault == "none":
        assert client.call("model", {}) == responses()["model"]
        assert events == ["reserve", "check", "write", "settle"]
    else:
        with pytest.raises((ValueError, TimeoutError)):
            client.call("model", {})
        assert events.count("write") == int(fault in ("lost", "outstanding"))
    if fault in ("lost", "startup"):
        assert not settlements
    else:
        outcome = "unsent" if fault in ("paused", "cancel") else "completed"
        assert settlements == [{"operation_id": "a" * 32, "outcome": outcome}]


@pytest.mark.parametrize("fault", ["refused", "late", "lost", "settle_lost", "throttle", "http"])
def test_signed_cleanup_preserves_failed_verdict_and_charges(control, worker, fault):
    from test_synthetic_controller import claim

    from synthetic_protocol import Throttled

    signer = claim(control)
    deadline = control.now() + 1
    settlements = []

    def message(operation, body):
        if operation == "settle":
            settlements.append(body)
            if fault == "settle_lost":
                raise TimeoutError()
        return control.message(operation, signer.message(operation, body))

    def transport(kind, payload, before_send):
        if fault == "refused":
            control.cancel(control.binding)
        before_send()
        assert fault != "refused"
        control.cancel(control.binding)
        control.clock[0] = deadline
        if fault == "lost":
            raise TimeoutError()
        if fault == "throttle":
            raise Throttled()
        if fault == "http":
            raise httpx.ReadError("incomplete_response")
        return responses()[kind]

    client = worker.Client(message, transport, control.now, deadline)
    with pytest.raises((ValueError, TimeoutError, Throttled, httpx.ReadError)):
        client.call("model", {})
    run = control.store.value["run"]
    assert run["status"] == "fail" and not run["receipt"] and run["model_calls"] == 1
    assert not run.get("completed")
    assert len(control.store.value["rate_history"]) == 1
    assert len(settlements) == int(fault not in ("lost", "throttle", "http"))
    if settlements:
        assert settlements[0]["outcome"] == ("unsent" if fault == "refused" else "completed")
    ambiguous = fault in ("lost", "settle_lost", "throttle", "http")
    assert bool(run["pending_calls"]) == ambiguous
    control.clock[0] = fixed_clock(541).timestamp()
    control.reconcile()
    assert (control.store.value["run"]["cleanup"] == "confirmed") == (not ambiguous)
    assert control.store.value["run"]["status"] == "fail"


@pytest.fixture(params=["portable", "native"] if hasattr(signal, "setitimer") else ["portable"])
def timer(request, supervisor, monkeypatch):
    if request.param == "portable":
        yield portable_timer(supervisor, monkeypatch)
        return

    handlers = {sig: signal.getsignal(sig) for sig in (signal.SIGALRM, signal.SIGTERM)}
    try:
        yield signal
    finally:
        for sig, handler in handlers.items():
            signal.signal(sig, handler)


@pytest.mark.parametrize("pause", ["expiry", "revoked", "alarm", "lost_response", "slow_check"])
def test_supervisor_fences_real_http_payload(worker, supervisor, monkeypatch, pause, timer):
    from unittest.mock import MagicMock

    import synthetic_protocol as protocol

    events = []
    clock = [100]
    monkeypatch.setenv("WORKLOAD_LIMITS", '{"time_budget":20,"maxima":{"seconds_per_case":10}}')
    monkeypatch.setenv("SCHEDULE", '{"evaluation_seconds":20,"cancellation_margin_seconds":1}')
    monkeypatch.setenv("MODEL_PRIVATE_IP", "10.0.0.1")
    monkeypatch.setenv("MODEL_ENDPOINT", "https://fixture.openai.azure.com")
    monkeypatch.setattr(worker, "smoke_limit", lambda *_: None)
    monkeypatch.setattr(worker, "private_host", lambda *_: "fixture.openai.azure.com")
    monkeypatch.setattr(worker, "identity", lambda *_: "fixture")
    monkeypatch.setattr(supervisor, "time", MagicMock())
    supervisor.time.time.side_effect = supervisor.time.monotonic.side_effect = lambda: clock[0]
    monkeypatch.setattr(protocol, "time", SimpleNamespace(monotonic=lambda: clock[0]))

    def write(data):
        if data.startswith(b"POST "):
            assert data.endswith(b"\r\n\r\n")
            events.append("headers")
            if pause == "expiry":
                clock[0] += 10
            if pause == "alarm":
                timer.raise_signal(timer.SIGALRM)
        else:
            assert data == worker.encoded(worker.payloads()["model"])
            events.append("payload")

    tls = MagicMock()
    tls.sendall.side_effect = write
    tls.makefile.return_value.readline.side_effect = TimeoutError
    context = MagicMock()
    context.wrap_socket.return_value.__enter__.return_value = tls
    monkeypatch.setattr(protocol.ssl, "create_default_context", lambda: context)
    monkeypatch.setattr(protocol.socket, "create_connection", MagicMock())

    def message(operation, body):
        events.append(operation)
        if operation == "reserve":
            return {"operation_id": "a" * 32, "ordinal": 1}
        if operation == "check" and pause == "slow_check":
            clock[0] += 5
        if operation == "settle":
            assert body == {"operation_id": "a" * 32, "outcome": "unsent"}
            if timer is signal:
                assert 0 < timer.getitimer(timer.ITIMER_REAL)[0] <= 5
            else:
                timer.setitimer.assert_called_with(timer.ITIMER_REAL, 5)
            return {"ok": True}
        return {"ok": not (pause == "revoked" and "headers" in events)}

    with pytest.raises((ValueError, TimeoutError)):
        supervisor.smoke({"deadline": 200, "release": {}, "execution_ref": "a" * 32}, message)
    expected = ["reserve", "headers"]
    if pause in ("revoked", "lost_response", "slow_check"):
        expected.append("check")
    if pause == "lost_response":
        expected.append("payload")
    else:
        expected.append("settle")
    assert events == expected


@pytest.fixture
def private_reply(worker, monkeypatch):
    from unittest.mock import MagicMock

    import synthetic_protocol as protocol

    context = MagicMock()
    tls = context.wrap_socket.return_value.__enter__.return_value
    monkeypatch.setattr(protocol.ssl, "create_default_context", lambda: context)
    monkeypatch.setattr(protocol.socket, "create_connection", MagicMock())

    def reply(headers, data):
        tls.makefile.return_value = BytesIO(
            b'HTTP/1.1 200 OK\r\nETag: "1"\r\n' + headers + b"\r\n" + data
        )
        return tls

    return reply


@pytest.mark.parametrize(
    "fault",
    [
        "short",
        "oversized",
        "missing",
        "invalid",
        "duplicate",
        "conflicting",
        "both",
        "unsupported",
        "duplicate_encoding",
        "bad_separator",
        "no_terminator",
        "short_trailer",
        "conflicting_trailer",
        "oversized_chunk",
    ],
)
def test_incomplete_private_response_never_settles(
    worker, supervisor, private_reply, monkeypatch, capsys, fault
):
    from unittest.mock import Mock

    monkeypatch.setenv("MODEL_PRIVATE_IP", "10.0.0.1")
    monkeypatch.setenv("MODEL_ENDPOINT", "https://fixture.openai.azure.com")
    monkeypatch.setattr(worker, "private_host", lambda *_: "fixture.openai.azure.com")
    monkeypatch.setattr(worker, "identity", lambda *_: "fixture")
    data = worker.encoded({**responses()["model"], "diagnostic": "sentinel"})
    length = b"Content-Length: %d\r\n" % len(data)
    chunked = b"Transfer-Encoding: chunked\r\n"
    chunk = b"%x\r\n" % len(data) + data
    complete = chunk + b"\r\n0\r\n\r\n"
    headers, body = {
        "short": (b"Content-Length: %d\r\n" % (len(data) + 1), data),
        "oversized": (b"Content-Length: 999999\r\n", data),
        "missing": (b"", data),
        "invalid": (b"Content-Length: +%d\r\n" % len(data), data),
        "duplicate": (length * 2, data),
        "conflicting": (length + b"Content-Length: 1\r\n", data),
        "both": (length + chunked, complete),
        "unsupported": (b"Transfer-Encoding: gzip\r\n", data),
        "duplicate_encoding": (chunked * 2, complete),
        "bad_separator": (chunked, chunk + b"xx0\r\n\r\n"),
        "no_terminator": (chunked, chunk + b"\r\n"),
        "short_trailer": (chunked, chunk + b"\r\n0\r\n"),
        "conflicting_trailer": (chunked, chunk + b"\r\n0\r\n" + length + b"\r\n"),
        "oversized_chunk": (chunked, b"10001\r\n"),
    }[fault]
    tls = private_reply(headers, body)
    release = reviewed_release()
    binding = {
        "release": release,
        "execution_ref": "a" * 32,
        "fingerprint": "fixture",
        "requested_at": 100,
        "deadline": 1900,
    }
    monkeypatch.setenv("RELEASE", json.dumps(release))
    monkeypatch.setenv("SIZING_FINGERPRINT", "fixture")
    monkeypatch.setattr(supervisor, "Signer", Mock())
    monkeypatch.setattr(supervisor.time, "time", lambda: 120)
    confirmed = {"binding": binding, "fence": 1}
    request = Mock(
        side_effect=[
            {**confirmed, "host_id": "/executions/job"},
            confirmed,
            {"operation_id": "a" * 32, "ordinal": 1},
            {"ok": True},
            {"ok": True},
        ]
    )
    score = Mock()

    def evaluate(_, message):
        client = worker.Client(message, worker.send, lambda: 100, 200)
        return score(client.call("model", worker.payloads()["model"]))

    assert supervisor.run("job", request, evaluate) == 1
    assert [call.args[0] for call in request.call_args_list] == [
        "claim",
        "claim",
        "reserve",
        "check",
    ]
    score.assert_not_called()
    assert tls.sendall.call_count == 2
    assert tls.makefile.return_value.closed
    assert "sentinel" not in str(capsys.readouterr())


@pytest.mark.parametrize(
    ("method", "headers", "body", "expected"),
    [
        ("HEAD", b"Content-Length: 999999\r\n", b"", b""),
        ("HEAD", b"", b"", b""),
        ("PUT", b"Content-Length: 0\r\n", b"", b""),
        ("GET", b"Content-Length: 65536\r\n", b"x" * 65536, b"x" * 65536),
        (
            "GET",
            b"Transfer-Encoding: chunked\r\n",
            b"1;a=b\r\n{\r\n1\r\n}\r\n0\r\nX-Test: ok\r\n\r\n",
            b"{}",
        ),
    ],
    ids=["head-length", "head", "empty", "limit", "chunked"],
)
def test_complete_private_response(worker, private_reply, method, headers, body, expected):
    private_reply(headers, body)
    assert worker.private_request(
        "fixture.invalid", "10.0.0.1", method, "/", {}, b"", lambda: None
    ) == (expected, '"1"')


def test_short_blob_never_returns_decision_metadata(worker, private_reply):
    private_reply(b"Content-Length: 3\r\nLast-Modified: Thu, 15 Oct 2026 12:00:00 GMT\r\n", b"{}")
    metadata = {}
    with pytest.raises(ValueError, match="synthetic_request_refused"):
        worker.private_request(
            "fixture.invalid", "10.0.0.1", "GET", "/", {}, b"", lambda: None, metadata=metadata
        )
    assert not metadata


@pytest.mark.parametrize("slow", ["connect", "handshake", "write", "header", "body", "chunk", None])
def test_private_exchange_has_one_absolute_deadline(worker, monkeypatch, slow):
    from contextlib import nullcontext
    from io import BufferedReader, RawIOBase
    from unittest.mock import Mock

    import synthetic_protocol as protocol

    clock = [10.0]
    timeouts = []
    writes = []
    chunks = [b"HTTP/1.1 200 OK\r\n", b'ETag: "1"\r\n']
    if slow == "chunk":
        chunks += [b"Transfer-Encoding: chunked\r\n\r\n", b"2\r\n", b"{}", b"\r\n0\r\n\r\n"]
    else:
        chunks += [b"Content-Length: 2\r\n\r\n", b"{", b"}"]

    class TLS(RawIOBase):
        def readable(self):
            return True

        def makefile(self, mode):
            return BufferedReader(self)

        def settimeout(self, seconds):
            timeouts.append(seconds)

        def sendall(self, data):
            while data:
                data = data[self.send(data) :]

        def send(self, data, flags=0):
            writes.append(len(data))
            if slow == "write":
                clock[0] += 2
                return 1
            return len(data)

        def readinto(self, buffer):
            return self.recv_into(buffer)

        def recv_into(self, buffer, nbytes=None, flags=0):
            if not chunks:
                return 0
            chunk = chunks.pop(0)
            if slow == "header" or (
                slow in ("body", "chunk")
                and not chunk.startswith((b"HTTP", b"ETag", b"Content", b"Transfer"))
            ):
                clock[0] += 2
            buffer[: len(chunk)] = chunk
            return len(chunk)

    class Context:
        sslsocket_class = TLS

        def wrap_socket(self, raw, server_hostname):
            clock[0] += 4 if slow == "handshake" else 0.5
            return self.sslsocket_class()

    def connect(address, timeout):
        timeouts.append(timeout)
        clock[0] += 5 if slow == "connect" else 1
        return nullcontext(Mock())

    monkeypatch.setattr(protocol, "time", SimpleNamespace(monotonic=lambda: clock[0]))
    monkeypatch.setattr(protocol.socket, "create_connection", connect)
    monkeypatch.setattr(protocol.ssl, "create_default_context", Context)
    monkeypatch.setattr(protocol.ssl, "SSLSocket", TLS)
    metadata = {}

    def read():
        return worker.private_request(
            "fixture.invalid", "10.0.0.1", "GET", "/", {}, b"", lambda: None, metadata=metadata
        )

    if not slow:
        assert read() == (b"{}", '"1"')
        assert metadata == {"modified": ""}
    else:
        with pytest.raises(TimeoutError):
            read()
        assert not metadata
        if slow in ("connect", "handshake"):
            assert not writes
        elif slow == "write":
            assert len(writes) == 2
        else:
            assert chunks or slow == "body"
        if slow in ("write", "header", "body", "chunk"):
            assert timeouts[-1] == 1.5
    assert all(0 < seconds <= 5 for seconds in timeouts)
    assert timeouts == sorted(timeouts, reverse=True)


def test_refuse_501_before_transport(worker):
    client = worker.Client(
        lambda *_: {"ordinal": 501, "operation_id": "a" * 32},
        lambda *_: pytest.fail("late send"),
        lambda: 1,
        1800,
    )
    with pytest.raises(ValueError):
        client.call("model", {})


def test_restart_or_missing_identity_never_runs(supervisor, monkeypatch, capsys):
    from unittest.mock import Mock

    monkeypatch.setattr(supervisor, "Signer", Mock())
    monkeypatch.delenv("CONTAINER_APP_JOB_EXECUTION_NAME", raising=False)
    assert supervisor.main() != 0
    calls = []

    def refused(*args):
        calls.append(args)
        raise ValueError(redaction_sentinels()["exception"])

    assert supervisor.run("fixture-job-1", refused, lambda *_: pytest.fail("not claimed")) != 0
    assert len(calls) == 1
    assert redaction_sentinels()["exception"] not in str(capsys.readouterr())


@pytest.mark.parametrize(
    "pause",
    ["expired", "identity", "connect", "headers", "blocked", "before", "at", "after", "rollback"],
)
def test_signed_receipt_cutoff(control, supervisor, timer, monkeypatch, capsys, pause):
    import synthetic_protocol as protocol

    binding = control.binding
    deadline = binding["deadline"]
    clock = [deadline - 5]
    monkeypatch.setattr(
        supervisor, "time", SimpleNamespace(time=lambda: clock[0], monotonic=lambda: clock[0])
    )
    monkeypatch.setenv("RELEASE", json.dumps(binding["release"]))
    monkeypatch.setenv("SIZING_FINGERPRINT", binding["fingerprint"])
    monkeypatch.setenv("CONTROL_ORIGIN", "https://job.test.swedencentral.azurecontainerapps.io")
    monkeypatch.setenv("CONTROL_AUDIENCE", "fixture")
    control.start(binding)
    control.responses["execution"]["properties"]["status"] = "Running"
    events = []
    verified = []

    def identity(_):
        events.append("identity")
        if pause == "identity":
            clock[0] = deadline
        return "fixture"

    def transport(request):
        events.append("connect")
        for phase in ("headers", "body"):
            if pause == events[-1]:
                clock[0] = deadline
            if trace := request.extensions.get("trace"):
                trace(f"http11.send_request_{phase}.started", {})
            events.append(phase)
        key = control.store.value["run"]["claim"]["key"]
        signed = protocol.verify(key, json.loads(request.content))
        verified.append((signed["operation"], signed["body"]["binding"]))
        if pause == "blocked":
            if timer is signal:
                if timer.getitimer(timer.ITIMER_REAL)[0] <= 0:
                    pytest.fail("receipt wait not armed")
            else:
                if timer.setitimer.call_args.args != (timer.ITIMER_REAL, 3):
                    pytest.fail("receipt timer did not account for scoring")
            timer.raise_signal(timer.SIGALRM)
            pytest.fail("receipt wait not interrupted")
        if pause == "rollback":
            supervisor.time.time = lambda: deadline - 0.5
        clock[0] = deadline + {"before": -0.01, "after": 1}.get(pause, 0)
        return httpx.Response(200, json={"ok": True})

    monkeypatch.setattr(supervisor, "identity", identity)
    monkeypatch.setattr(
        httpx, "Client", partial(httpx.Client, transport=httpx.MockTransport(transport))
    )

    def request(operation, body):
        if operation == "claim":
            return control.claim(body) if "signature" in body else control.challenge(body)
        return supervisor.post(operation, body)

    def evaluate(*_):
        clock[0] += 5 if pause == "expired" else 2
        return {"model": True, "detection": True, "pii": True}

    status = supervisor.run(control.responses["start"]["name"], request, evaluate)
    expected = ["identity", "connect", "headers", "body"]
    assert (
        events
        == expected[: {"expired": 0, "identity": 1, "connect": 2, "headers": 3}.get(pause, 4)]
    )
    assert verified == ([("receipt", binding)] if "body" in events else [])
    assert status == int(pause != "before")
    event = json.loads(capsys.readouterr().out.splitlines()[-1])
    assert event["event"] == ("completed" if pause == "before" else "failure")
    if timer is signal:
        assert timer.getitimer(timer.ITIMER_REAL)[0] == 0
    elif pause == "expired":
        timer.setitimer.assert_not_called()
    else:
        timer.setitimer.assert_called_with(timer.ITIMER_REAL, 0)


@pytest.mark.parametrize("delay", [6, 10, 11])
def test_alarm_setup_consumes_original_budget(supervisor, worker, monkeypatch, delay):
    from unittest.mock import Mock

    clock = [100]

    def install(*_):
        clock[0] = 100 + delay

    signals = Mock()
    signals.signal.side_effect = install
    monkeypatch.setattr(supervisor, "signal", signals)
    monkeypatch.setattr(supervisor, "time", Mock())
    supervisor.time.time.side_effect = supervisor.time.monotonic.side_effect = lambda: clock[0]
    monkeypatch.setenv("WORKLOAD_LIMITS", '{"time_budget":30,"maxima":{"seconds_per_case":30}}')
    monkeypatch.setenv("SCHEDULE", '{"evaluation_seconds":30,"cancellation_margin_seconds":1}')
    monkeypatch.setattr(worker, "smoke_limit", lambda *_: None)
    monkeypatch.setattr(worker, "send", Mock(side_effect=AssertionError))
    message = Mock(side_effect=TimeoutError)
    with pytest.raises((TimeoutError, ValueError)):
        supervisor.smoke({"deadline": 111, "release": {}, "execution_ref": "a" * 32}, message)
    if delay < 10:
        assert signals.setitimer.call_args_list[0].args == (signals.ITIMER_REAL, 10 - delay)
        assert signals.setitimer.call_args.args == (signals.ITIMER_REAL, 0)
        message.assert_called_once_with("reserve", {"kind": "model"})
    else:
        signals.setitimer.assert_not_called()
        message.assert_not_called()
    worker.send.assert_not_called()


def test_interrupt_during_child_start_reaps_child(supervisor, monkeypatch):
    from unittest.mock import Mock

    context = Mock()
    parent, child_end = Mock(), Mock()
    context.Pipe.return_value = parent, child_end
    child = context.Process.return_value
    child.start.side_effect = TimeoutError
    monkeypatch.setattr(supervisor.multiprocessing, "get_context", lambda _: context)
    with pytest.raises(TimeoutError):
        supervisor.bounded_score(Mock(), {}, 5)
    child.kill.assert_called_once()
    child.join.assert_called_once()
    parent.close.assert_called_once()
    child_end.close.assert_called_once()
    parent.send_bytes.assert_not_called()


def test_expired_child_input_never_scores(supervisor, monkeypatch):
    from unittest.mock import Mock

    connection, score = Mock(), Mock()
    connection.recv_bytes.return_value = b'{"data":{}}'
    monkeypatch.setattr(supervisor, "time", Mock())
    supervisor.time.monotonic.return_value = 100
    supervisor._score(connection, score, 100)
    score.assert_not_called()
    connection.send_bytes.assert_called_once_with(b"null")
    connection.close.assert_called_once()


def test_hung_scoring_is_terminated(supervisor):
    import time

    with pytest.raises(TimeoutError):
        supervisor.bounded_score(time.sleep, 30, 0.1)


def test_complete_scoring_returns_exactly_once(supervisor, worker):
    assert supervisor.bounded_score(worker.score, responses(), 5) == {
        "model": True,
        "detection": True,
        "pii": True,
    }


@pytest.mark.parametrize("fault", [None, *REFUSED])
def test_worker_evaluates_only_the_reviewed_smoke_profile(supervisor, worker, monkeypatch, fault):
    monkeypatch.setenv("MODEL_DEPLOYMENT", "gpt-6-luna")
    monkeypatch.setenv("LANGUAGE", "en")
    sizing = combined_sizing()
    schedule = {**sizing["schedule"], "model_calls": 1}
    release = reviewed_release() if fault is None else substituted_release(fault)
    binding = {"release": release, "execution_ref": "a" * 32}
    checks = {"model": True, "detection": True, "pii": True}
    if fault is None:
        worker.smoke_limit(release, sizing["workloads"]["ci"], schedule)
        assert supervisor.result(binding, 1, checks)["fixture_hash"] == release["fixture_hash"]
        return
    with pytest.raises((ValueError, KeyError)):
        worker.smoke_limit(release, sizing["workloads"]["ci"], schedule)
    if fault in ("suite", "profile", "missing", "counts"):
        with pytest.raises((ValueError, KeyError)):
            supervisor.result(binding, 1, checks)


def test_no_partial_receipt_or_sample_telemetry(supervisor, capsys):
    binding = {"release": reviewed_release(), "execution_ref": "a" * 32}
    with pytest.raises(ValueError):
        supervisor.result(binding, 1, {"model": True})
    supervisor.event(binding, "failure")
    entry = json.loads(capsys.readouterr().out)
    assert datetime.fromisoformat(entry.pop("timestamp")).tzinfo == UTC
    assert entry == {
        "severity": "ERROR",
        "service": "synthetic-supervisor",
        "environment": "int",
        "outcome": "failure",
        "event": "failure",
        "correlation_id": binding["execution_ref"],
        "trace_id": "",
        "span_id": "",
        "execution_ref": binding["execution_ref"],
    }


def test_regional_health_and_alert_inputs(supervisor, tmp_path, capsys):
    import synthetic_protocol as protocol

    ref = "f" * 32
    sample = protocol.Usage(tmp_path)
    assert sample.read(0) == {}
    for name, value in {
        "cpu.max": "25000 100000",
        "cpu.stat": "usage_usec 0\n",
        "memory.current": "90",
        "memory.max": "100",
    }.items():
        (tmp_path / name).write_text(value)
    assert sample.read(1) == {"memory_percent": 90}
    (tmp_path / "cpu.stat").write_text("usage_usec 200000\n")
    protocol.emit("controller", "health", ref, **sample.read(2))
    entry = json.loads(capsys.readouterr().out)
    assert entry["cpu_percent"] == 80 and entry["memory_percent"] == 90
    assert entry["outcome"] == "success" and entry["correlation_id"] == ref
    for name in ("dependency_failure", "throttled", "quarantine"):
        protocol.emit("controller", name, ref)
        assert json.loads(capsys.readouterr().out)["outcome"] == "failure"
    with pytest.raises(ValueError):
        protocol.emit("controller", "health", ref, output=redaction_sentinels()["output"])
    assert not capsys.readouterr().out
