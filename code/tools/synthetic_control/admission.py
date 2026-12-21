"""Single-use evaluation admission. Only conditional state changes can grant work."""

import re
from collections.abc import Callable, Mapping
from dataclasses import dataclass
from fractions import Fraction
from threading import Lock
from typing import Any, Protocol

import synthetic_protocol as protocol
from synthetic_protocol import REF, Record, digest, encoded, reference, require

JOB_ROUTES = {"/v1/" + name for name in ("claim", "reserve", "check", "settle", "receipt")}
RUN = re.compile(r"/v1/runs/([a-f0-9]{32})(/cancel|/confirm)?")
RATES = {"model": "r", "detection": "d", "pii": "p"}
CONTINUITY_SECONDS = 60
type RateHistory = list[tuple[str, float]]


@dataclass(frozen=True, repr=False)
class Continuity:
    """An injected offline witness of the current slot. No live verifier exists until #250."""

    environment: str
    controller: str
    slot: str
    observe: Callable[[str], Record]


class Unproven(ValueError):
    """The slot read is not independently proven current. Nothing may repair or resume it."""

    def __init__(self, run: Record | None = None, state_digest: str = "") -> None:
        super().__init__("synthetic_continuity_unproven")
        self.run, self.state_digest = run, state_digest


@dataclass(frozen=True, repr=False)
class PendingStart:
    handle: str
    wait: int

    def __post_init__(self) -> None:
        require(REF.fullmatch(self.handle) and type(self.wait) is int and 1 <= self.wait <= 60)


class StartObserver(Protocol):
    def start(self, job: str, before_start: Callable[[], None]) -> PendingStart | Record: ...

    def read(self, job: str, handle: str, timeout: float) -> PendingStart | Record: ...


def execution_id(job: str, result: Record) -> str:
    name = result.get("name", "")
    require(re.fullmatch("[a-z0-9-]{1,128}", name) and result["id"] == job + "/executions/" + name)
    return result["id"]


def authorize(path: str, claims: Record, settings: Mapping[str, str]) -> None:
    require(claims.get("idtyp") == "app" and "scp" not in claims)
    if path in JOB_ROUTES:
        require(claims.get("oid") == settings["JOB_PRINCIPAL"])
    elif path == "/v1/maintenance":
        require(claims.get("azp") == settings["DELIVERY_CLIENT_ID"])
    else:
        require(
            (path == "/v1/runs" or RUN.fullmatch(path))
            and claims.get("oid") == settings["DISPATCH_PRINCIPAL"]
        )


def signal(run: Record, event: str, **metrics: float) -> None:
    ref = run["binding"]["execution_ref"]
    require(REF.fullmatch(ref))
    protocol.emit("controller", event, ref, **metrics)


def idle(state: Record) -> bool:
    run = state["run"]
    return run is None or (
        run["cleanup"] == "confirmed"
        and run["status"] in ("pass", "fail")
        and not run["pending_calls"]
        and not run.get("uncertain")
    )


def has_operation(run: Record) -> bool:
    return "operation" in run or "operation_digest" in run


def joint_decision(run: Record) -> str:
    return digest(
        [
            run["binding"],
            run["fence"],
            run["host_id"],
            run["receipt"],
            run["receipt_at"],
            run["terminal_proof"],
            run["terminated_at"],
            run["confirmation"],
        ]
    )


def account(state: Record, limits: Record, now: float, *, admitting: bool = False) -> bool:
    """Keep the current reservation until settlement, even outside the rolling window."""
    cutoff = now - 3600 * limits["period_hours"]
    charges = state.setdefault("charges", [])
    if (
        (
            not charges
            and (state["exposure"] or (state["fence"] and "discarded_through" not in state))
        )
        or state.setdefault("currency", limits["currency"]) != limits["currency"]
        or state.get("discarded_through", cutoff) > cutoff
    ):
        state["frozen"] = True
        return False
    retained = []
    for index, (at, amount) in enumerate(charges):
        require(0 < at <= now and amount > 0)
        if at > cutoff or (not idle(state) and index == len(charges) - 1):
            retained.append([at, amount])
        else:
            state["discarded_through"] = at
    total = sum((Fraction(str(value)) for _, value in retained), Fraction())
    if admitting:
        total += Fraction(str(limits["planned_run"]))
        retained.append([now, limits["planned_run"]])
    else:
        run = state["run"]
        end = run.get("terminated_at", now) if run["cleanup"] == "confirmed" else now
        elapsed = max(0, end - run["priced_until"])
        if elapsed and end > cutoff:
            residual = Fraction(str(elapsed)) * Fraction(str(run["residual_per_hour"])) / 3600
            total += residual
            if idle(state):
                retained.append([end, float(residual)])
    state["exposure"] = float(total)
    breach = total >= Fraction(str(limits["alert_threshold"]))
    if not (admitting and breach):
        state["charges"] = retained
    if breach:
        state["frozen"] = True
    return not breach


def normalize(template: Record) -> Record:
    require(
        set(template) <= {"containers", "initContainers", "volumes"}
        and not template.get("initContainers")
        and not template.get("volumes")
        and len(template["containers"]) == 1
    )
    container = dict(template["containers"][0])
    for field in ("volumeMounts", "args", "probes"):
        require(not container.pop(field, None))
    container["env"] = sorted(container.get("env", []), key=lambda entry: entry["name"])
    return container


def verify_job(actual: Record, expected: Record) -> None:
    require(actual["id"] == expected["id"])
    props = actual["properties"]
    require(normalize(props["template"]) == normalize(expected["properties"]["template"]))
    if "identity" in expected:
        identity = actual["identity"]
        require(
            identity["type"] == "UserAssigned"
            and list(identity["userAssignedIdentities"]) == [expected["identity"]]
        )
        config = props["configuration"]
        for key, value in expected["properties"]["configuration"].items():
            require(config[key] == value)
        require(
            not config.get("registries")
            and not config.get("secrets")
            and not config.get("eventTriggerConfig")
            and not config.get("scheduleTriggerConfig")
        )


class Controller:
    def __init__(
        self,
        store: Any,
        arm: Callable[..., Record],
        job: str,
        record: Record,
        now: Callable[[], float],
        *,
        offline: StartObserver | None = None,
        event_time: Callable[[], float] | None = None,
        continuity: Continuity | None = None,
    ):
        self.store, self.arm, self.job, self.record, self.now = store, arm, job, record, now
        self.event_time = event_time if event_time is not None else now
        self.offline = offline
        self.continuity = continuity
        self.owner = reference()
        self.start_publication = Lock()
        self.operation_ack: str | None = None
        self.sizing = record["sizing"]
        self.expected: Record = {}
        self.high_water = 0
        self.generation = 0
        self.escalated: str | None = None
        self.refusals = Lock()
        self.refused: dict[str, int] = {}
        self.stop_lock = Lock()
        self.unsent_stops: set[str] = set()

    def scope(self) -> Record:
        continuity = self.continuity
        require(continuity is not None)
        return {
            "deployment": digest(self.record),
            "environment": continuity.environment,
            "controller": continuity.controller,
            "job": self.job,
            "slot": continuity.slot,
            "release": digest(self.record["release"]),
        }

    def prove(self, state: Record, etag: Any) -> float:
        """Accept only a one-use, current, independent observation of these exact bytes."""
        try:
            continuity = self.continuity
            require(continuity is not None)
            challenge = reference()
            asked = self.now()
            proof = continuity.observe(challenge)
            now = self.now()
            version, freshness = proof["version"], proof["freshness"]
            require(
                set(proof) == {"scope", "version", "state_digest", "freshness"}
                and encoded(proof["scope"]) == encoded(self.scope())
                and set(version) == {"generation", "etag", "lease"}
                and type(version["generation"]) is int
                and version["generation"] >= self.generation
                and version["etag"] == etag
                and version["lease"] == self.store.lease(etag)
                and proof["state_digest"] == digest(state)
                and set(freshness) == {"challenge", "issued_at", "expires_at"}
                and freshness["challenge"] == challenge
                and asked <= freshness["issued_at"] <= now < freshness["expires_at"]
                and freshness["expires_at"] - freshness["issued_at"] <= CONTINUITY_SECONDS
            )
        except Exception:
            raise Unproven() from None
        self.generation = version["generation"]
        expires: float = freshness["expires_at"]
        return expires

    def current(self, expires: float | None) -> None:
        """Recheck proof freshness at the conditional transition it authorizes."""
        if expires is None or not self.now() < expires:
            raise Unproven()

    def read(self) -> tuple[Record, Any]:
        state, etag, _ = self.load()
        return state, etag

    def load(self, *, proven: bool = False) -> tuple[Record, Any, float | None]:
        """Every process start is untrusted: another owner's work needs current proof."""
        state, etag, modified = self.store.read()
        require(
            isinstance(state, dict)
            and state["fence"] >= self.high_water
            and isinstance(state.get("rate_history"), list)
            and etag
        )
        run = state["run"]
        if state["fence"]:
            require(run and run["fence"] == state["fence"])
        else:
            require(run is None)
        expires = None
        if proven or (run is not None and run.get("start_owner") != self.owner and not idle(state)):
            # Prove the stored bytes before any derived transition changes them.
            try:
                expires = self.prove(state, etag)
            except Unproven:
                raise Unproven(run, digest(state)) from None
        self.high_water = state["fence"]
        if run is not None:
            if run["status"] == "pending" and "decision" in run:
                # Only the timestamp of this exact committed Blob version counts. Allow
                # one second for HTTP date granularity and one for clock uncertainty.
                if (
                    modified is not None
                    and run["binding"]["requested_at"] <= modified
                    and run["decision_requested_at"] <= modified + 2
                    and modified + 2 < run["stop_at"]
                    and modified <= self.now()
                    and run["stop_at"] == run["binding"]["deadline"]
                    and run["host_id"]
                    and run["claim"]
                    and run["receipt"]
                    and not run["pending_calls"]
                    and not run.get("uncertain")
                    and run.get("terminal_proof")
                    and run["binding"]["requested_at"]
                    <= run["receipt_at"]
                    <= run["terminated_at"]
                    <= run["decision_requested_at"]
                    < run["stop_at"]
                    and run.get("confirmation") == digest(protocol.summary(run["binding"], "pass"))
                    and run["decision"] == joint_decision(run)
                ):
                    run.update(status="pass", decided_at=modified, cleanup="stopping")
                else:
                    run.update(
                        status="fail",
                        decided_at=min(self.now(), run["stop_at"]),
                        cleanup="quarantined",
                    )
        return state, etag, expires

    def write_run(
        self, state: Record, tag: Any, previous: str, *, rate_history: RateHistory | None = None
    ) -> None:
        """Merge a run update across unrelated cancellation markers, never a rival run."""
        run = state["run"]
        for attempt in range(3):
            if rate_history is not None:
                # Rate history changes only alongside a change to the signed run sequence.
                state["rate_history"] = rate_history
            try:
                self.store.write(state, tag)
                return
            except protocol.PreconditionFailed:
                if attempt == 2:
                    raise
                state, tag = self.read()
                require(state["fence"] == run["fence"] and digest(state["run"]) == previous)
                state["run"] = run

    def owns_start(self, run: Record) -> bool:
        return run.get("start_owner") == self.owner and (
            run["host_id"] is None or self.operation_ack == self.operation_digest(run)
        )

    def live(self, run: Record, *, claiming: bool = False) -> None:
        now = self.now()
        require(self.owns_start(run) and not run.get("uncertain"))
        if has_operation(run):
            require(self.offline is not None and self.intact(run))
            if claiming or not run["claim"]:
                require(now < run["operation"]["startup"])
        require(
            run["status"] == "pending"
            and not run.get("decision")
            and run["cleanup"] == "held"
            and run["binding"]["requested_at"] <= now < run["stop_at"]
            and run["stop_at"] == run["binding"]["deadline"]
        )

    def maintenance(self, operation: str) -> Record:
        # A freeze only narrows admission, so it needs no proof of the bytes it narrows.
        state, tag, expires = self.load(proven=operation == "unfreeze")
        require(idle(state) and operation in ("freeze", "unfreeze"))
        release = self.record["release"]
        if operation == "unfreeze":
            protocol.require_activation_ready()
            require(
                state["frozen"] is True
                and state["alerts_verified"] is True
                and state["reviewed"] == digest(self.record)
            )
            verify_job(self.arm("GET", self.job), self.expected)
            self.current(expires)
        state["frozen"] = operation == "freeze"
        self.store.write(state, tag)
        return {
            "idle": True,
            "job_id": self.job,
            "release": release,
            "frozen": state["frozen"],
            "consumers": state["consumers"],
            "alerts_verified": state["alerts_verified"],
            "sizing_fingerprint": self.sizing["fingerprint"],
        }

    def dispatch_keys(self, binding: Record, state: Record, now: float) -> tuple[str, str, str]:
        require(
            set(binding)
            == {
                "run_id",
                "attempt",
                "run_control_sha",
                "nonce",
                "execution_ref",
                "requested_at",
                "deadline",
                "fingerprint",
                "release",
            }
            and type(binding["run_id"]) is int
            and binding["run_id"] > 0
            and type(binding["attempt"]) is int
            and binding["attempt"] == 1
            and protocol.REVISION.fullmatch(binding["run_control_sha"])
            and binding["run_control_sha"] == self.record["run_control_sha"]
            and binding["run_control_sha"] != self.record["release"]["control_sha"]
            and REF.fullmatch(binding["nonce"])
            and REF.fullmatch(binding["execution_ref"])
            and encoded(binding["release"]) == encoded(self.record["release"])
            and binding["fingerprint"] == self.sizing["fingerprint"]
            and type(binding["requested_at"]) is int
            and type(binding["deadline"]) is int
            and binding["requested_at"] <= now < binding["deadline"]
            and binding["deadline"] == binding["requested_at"] + 1800
        )
        state["used"] = {key: end for key, end in state["used"].items() if end + 60 >= now}
        return str(binding["run_id"]), binding["nonce"], binding["execution_ref"]

    def deny(self, binding: Record) -> None:
        """Remember a cancellation locally, so a rolled-back slot cannot revive it here."""
        try:
            keys = self.dispatch_keys(binding, {"used": {}}, self.now())
        except Exception:
            return
        with self.refusals:
            self.refused.update(dict.fromkeys(keys, binding["deadline"]))

    def cancel_dispatch(self, binding: Record) -> None:
        # Retry only a rejected conditional write, never Start or an ambiguous request.
        try:
            for _ in range(3):
                state, tag, expires = self.load(proven=True)
                keys = self.dispatch_keys(binding, state, self.now())
                if state["run"] and encoded(state["run"]["binding"]) == encoded(binding):
                    self.cancel(binding, fence=state["fence"])
                    return
                require(not set(keys).intersection(state["used"]))
                state["used"].update(dict.fromkeys(keys, binding["deadline"]))
                self.current(expires)
                try:
                    self.store.write(state, tag)
                    return
                except protocol.PreconditionFailed:
                    continue
            raise ValueError("synthetic_cancellation_conflict")
        finally:
            self.deny(binding)

    def reserve_slot(self, binding: Record) -> Record:
        protocol.require_activation_ready()
        state, tag, expires = self.load(proven=True)
        require(idle(state) and state["frozen"] is False)
        require(state["reviewed"] == digest(self.record) and state["alerts_verified"] is True)
        now = self.now()
        keys = self.dispatch_keys(binding, state, now)
        with self.refusals:
            self.refused = {key: end for key, end in self.refused.items() if end + 60 >= now}
            require(not set(keys).intersection(self.refused))
        schedule = self.sizing["schedule"]
        require(
            now
            + sum(
                schedule[k]
                for k in (
                    "startup_seconds",
                    "evaluation_seconds",
                    "verification_seconds",
                    "cancellation_margin_seconds",
                )
            )
            < binding["deadline"]
        )
        require(not set(keys).intersection(state["used"]))
        limits = self.sizing["cost_controls"]
        previous = state["exposure"]
        if not account(state, limits, now, admitting=True):
            projected = state["exposure"]
            state["exposure"] = previous
            self.store.write(state, tag)
            signal({"binding": binding}, "failure", period_exposure=projected)
            raise ValueError("synthetic_cost_freeze")
        verify_job(self.arm("GET", self.job), self.expected)
        state["used"].update(dict.fromkeys(keys, binding["deadline"]))
        state["fence"] += 1
        run = {
            "binding": binding,
            "fence": state["fence"],
            "status": "pending",
            "cleanup": "held",
            "stop_at": binding["deadline"],
            "priced_until": now + schedule["evaluation_seconds"],
            "residual_per_hour": limits["residual_per_hour"],
            "start_owner": self.owner,
            "host_id": None,
            "claim": None,
            "challenge": None,
            "model_calls": 0,
            "pending_calls": {},
            "sequence": 0,
            "language_calls": {},
            "receipt": None,
        }
        state["run"] = run
        self.live(run)
        self.current(expires)
        self.store.write(state, tag)
        signal(
            run,
            "admitted",
            deadline_unix=run["stop_at"],
            period_exposure=state["exposure"],
            residual_per_hour=limits["residual_per_hour"],
        )
        return run

    def named(self, run: Record) -> Record:
        host = run["host_id"]
        require(
            host
            and host.startswith(self.job + "/executions/")
            and re.fullmatch("[a-z0-9-]{1,128}", host.rsplit("/", 1)[1])
        )
        response = self.arm("GET", host)
        require(response["id"] == host and response["name"] == host.rsplit("/", 1)[1])
        props: Record = response["properties"]
        require(normalize(props["template"]) == normalize(self.expected["properties"]["template"]))
        return props

    def operation_digest(self, run: Record) -> str:
        return digest(
            [
                self.job,
                run["binding"],
                run["fence"],
                run["start_owner"],
                run.get("operation"),
                run["host_id"],
            ]
        )

    def intact(self, run: Record) -> bool:
        return (
            isinstance(run.get("operation"), dict)
            and "start_owner" in run
            and run.get("operation_digest") == self.operation_digest(run)
            and run["stop_at"] == run["binding"]["deadline"]
            and encoded(run["binding"]["release"]) == encoded(self.record["release"])
            and run["binding"]["fingerprint"] == self.sizing["fingerprint"]
        )

    def write_operation(self, state: Record, tag: object) -> None:
        run = state["run"]
        run["operation_digest"] = self.operation_digest(run)
        with self.start_publication:
            self.store.write(state, tag)
            # A visible write with a lost acknowledgement must not enable a claim.
            self.operation_ack = run["operation_digest"]

    def accept_operation(self, reserved: Record, reply: PendingStart, sent: float) -> Record:
        accepted = self.now()
        cutoff = min(accepted + 60, reserved["stop_at"] + 60)
        require(accepted + reply.wait < cutoff)
        operation = {
            "handle": reply.handle,
            "accepted": accepted,
            "cutoff": cutoff,
            "startup": min(sent + self.sizing["schedule"]["startup_seconds"], reserved["stop_at"]),
            "next": accepted + reply.wait,
            "attempts": 0,
            "in_flight": None,
        }
        # Cancellation may win while Start is in flight. Preserve its decision
        # and still capture the original operation for named cleanup.
        for _ in range(3):
            state, tag = self.read()
            run = state["run"]
            require(
                not idle(state)
                and state["fence"] == reserved["fence"]
                and encoded(run["binding"]) == encoded(reserved["binding"])
                and run["host_id"] is None
                and not run["claim"]
                and run["start_owner"] == self.owner
                and not has_operation(run)
                and run["status"] in ("pending", "fail")
            )
            run["operation"] = operation
            try:
                self.write_operation(state, tag)
                return run
            except protocol.PreconditionFailed:
                continue
        raise ValueError("synthetic_operation_conflict")

    def start(self, binding: Record) -> Record:
        run = self.reserve_slot(binding)
        host = None
        attempted = False

        def before_start() -> None:
            nonlocal attempted
            require(not attempted)
            current, _ = self.read()
            require(current["fence"] == run["fence"] and encoded(current["run"]) == encoded(run))
            self.live(run)
            attempted = True

        try:
            state, tag = self.read()
            require(state["run"] == run)
            previous = digest(run)
            self.live(run)
            sent = self.now()
            started = (
                self.offline.start(self.job, before_start)
                if self.offline is not None
                else self.arm("POST", self.job + "/start", before_start=before_start)
            )
            require(attempted)
            if isinstance(started, PendingStart):
                require(self.offline is not None)
                self.live(self.accept_operation(run, started, sent))
                return {"status": "pending", "execution_ref": binding["execution_ref"]}
            host = execution_id(self.job, started)
            state["run"]["host_id"] = host
            with self.start_publication:
                self.write_run(state, tag, previous)
                self.operation_ack = self.operation_digest(state["run"])
            self.live(state["run"])
            self.named(state["run"])
            self.live(state["run"])
            return {"status": "pending", "execution_ref": binding["execution_ref"]}
        except Exception as error:
            signal(
                run, "throttled" if isinstance(error, protocol.Throttled) else "dependency_failure"
            )
            if not attempted:
                state, tag = self.read()
                current = state["run"]
                require(
                    state["fence"] == run["fence"]
                    and current["binding"] == binding
                    and current["start_owner"] == self.owner
                    and not has_operation(current)
                    and not current.get("uncertain")
                    and current["host_id"] is None
                    and not current["claim"]
                    and not current["pending_calls"]
                    and current["status"] in ("pending", "fail")
                )
                previous = digest(current)
                current.update(status="fail", cleanup="confirmed")
                current.setdefault("decided_at", min(self.now(), run["stop_at"]))
                self.write_run(state, tag, previous)
                signal(
                    current,
                    "failure",
                    elapsed_seconds=current["decided_at"] - binding["requested_at"],
                )
                raise ValueError("synthetic_not_launched") from None
            self.cancel(binding, host, fence=run["fence"])
            raise ValueError("synthetic_launch_uncertain") from None

    def challenge(self, identity: Record) -> Record:
        state, tag = self.read()
        run = state["run"]
        previous = digest(run)
        self.live(run)
        require(
            set(identity) == {"name", "key"}
            and re.fullmatch("[a-z0-9-]{1,128}", identity["name"])
            and re.fullmatch("[0-9a-f]{64}", identity["key"])
            and not run["challenge"]
            and not run["claim"]
        )
        if run["host_id"] is None:
            return {"status": "waiting_for_start"}
        require(run["host_id"] == self.job + "/executions/" + identity["name"])
        require(self.named(run)["status"] == "Running")
        challenge = {
            "identity": identity,
            "challenge": reference(),
            "host_id": run["host_id"],
            "binding": run["binding"],
            "fence": run["fence"],
        }
        run["challenge"] = challenge
        self.live(run)
        self.write_run(state, tag, previous)
        self.live(run)
        return challenge

    def claim(self, proof: Record) -> Record:
        state, tag = self.read()
        run = state["run"]
        previous = digest(run)
        self.live(run)
        challenge = run["challenge"]
        require(challenge and not run["claim"])
        key = challenge["identity"]["key"]
        require(encoded(protocol.verify(key, proof)) == encoded(challenge))
        require(self.named(run)["status"] == "Running")
        run["claim"] = {"key": key, "hash": digest(challenge)}
        run["challenge"] = None
        self.live(run, claiming=True)
        self.write_run(state, tag, previous)
        self.live(run, claiming=True)
        return {"binding": run["binding"], "fence": run["fence"]}

    def reserve(
        self, run: Record, body: Record, history: RateHistory
    ) -> tuple[Record, RateHistory]:
        require(set(body) == {"kind"} and not run["pending_calls"] and not run["receipt"])
        kind = body["kind"]
        require(kind in RATES)
        ci = self.sizing["workloads"]["ci"]
        maxima = ci["maxima"]
        count = self.sizing["schedule"]["model_calls"]
        now = self.now()
        require(all(service in RATES and 0 < at <= now for service, at in history))
        recent = [(service, at) for service, at in history if now - at < 60]
        matching = [at for service, at in recent if kind == service]
        used = run["model_calls"] if kind == "model" else run["language_calls"].get(kind, 0)
        limit = min(count, 500) if kind == "model" else count * maxima[kind + "_per_case"]
        require(
            used < limit
            and len(matching) < ci[RATES[kind]]
            and sum(now - at < 1 for at in matching) < maxima["burst_per_second"]
        )
        if kind == "model":
            require(maxima["input_tokens"] + maxima["output_tokens"] <= ci["k"])
            run["model_calls"] += 1
        else:
            run["language_calls"][kind] = used + 1
        op = reference()
        run["pending_calls"][op] = kind
        return {"operation_id": op, "ordinal": used + 1}, [*recent, (kind, now)]

    def message(self, operation: str, signed: Record) -> Record:
        state, tag = self.read()
        run = state["run"]
        require(run and run["claim"])
        previous = digest(run)
        message = protocol.verify(run["claim"]["key"], signed)
        body = message["body"]
        run["sequence"] += 1
        require(
            encoded(message)
            == encoded(
                {
                    "claim": run["claim"]["hash"],
                    "operation": operation,
                    "sequence": run["sequence"],
                    "body": body,
                }
            )
        )
        if operation not in ("settle", "check"):
            self.live(run)
        response: Record = {"ok": True}
        rate_history: RateHistory | None = None
        if operation == "reserve":
            response, rate_history = self.reserve(run, body, state["rate_history"])
        elif operation == "check":
            require(
                set(body) == {"operation_id"}
                and body["operation_id"] in run["pending_calls"]
                and not run.get("sending")
            )
            try:
                self.live(run)
            except ValueError:
                # Consume the authenticated refusal's sequence, not a send
                # permission. The next signed message can settle the non-send.
                self.write_run(state, tag, previous)
                raise
            run["sending"] = body["operation_id"]
        else:
            from synthetic_control.execution import finish

            finish(self, run, operation, body)
            if operation == "settle" and body["outcome"] != "unsent":
                *earlier, (kind, at) = state["rate_history"]
                # Settlement bounds the send time from above even if transport was delayed.
                rate_history = [*earlier, (kind, max(at, self.now()))]
        self.write_run(state, tag, previous, rate_history=rate_history)
        if operation != "settle":
            self.live(run)
        return response

    def cancel(self, binding: Record, host: str | None = None, *, fence: int | None = None) -> None:
        from synthetic_control.execution import revoke

        revoke(self, binding, host, fence=fence)
