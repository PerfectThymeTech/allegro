"""Isolated application configuration and owned local browser-server fixtures."""

import asyncio
import contextlib
import copy
import importlib.util
import json
import os
import sys
import threading
from collections.abc import AsyncIterator, Callable, Iterator
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from pathlib import Path
from uuid import uuid4

import pytest

# CI runners are several times slower than a workstation; the assertions stay the same.
EXPECT_TIMEOUT_MS = 15000 if os.environ.get("CI") else 5000


def pytest_configure(config: pytest.Config) -> None:
    if (
        os.environ.get("ALLEGRO_MANAGEMENT_PROFILE")
        and Path(__file__).resolve().parents[4].name == ".local"
    ):
        from tests.profile_recorder import activate

        activate(config)


@pytest.fixture(scope="session", autouse=True)
def browser_expectation_timeout() -> None:
    from playwright.sync_api import expect

    expect.set_options(timeout=EXPECT_TIMEOUT_MS)


def pytest_collection_modifyitems(items: list[pytest.Item]) -> None:
    """Keep Playwright's session greenlet after ordinary asyncio.run-based checks."""
    items.sort(key=lambda item: item.get_closest_marker("browser") is not None)
    for item in items:
        parts = item.path.parts
        # The quick tier is unit and contract tests that build no frontend and start no host.
        if (
            ("unit" in parts or "contract" in parts)
            and item.get_closest_marker("browser") is None
            and "editor_host_factory" not in item.fixturenames
        ):
            item.add_marker(pytest.mark.quick)


@pytest.fixture(name="validator")
def configuration_validator():
    from management_app.models.capabilities import ApprovedCapabilities
    from management_app.services.configuration_validation import ConfigurationValidator

    return ConfigurationValidator(
        policy=json.loads(
            (
                Path(__file__).resolve().parents[2] / "contracts/secret-detection-policy.json"
            ).read_text()
        ),
        approved_secret_aliases=frozenset({"fixture-connection"}),
        approved_destination_refs=frozenset({"fixture-public-endpoint"}),
        reviewed=ApprovedCapabilities.from_reviewed(capability_graph_document()),
        console_servers=True,
    )


def configuration_graph_document() -> dict:
    members = [
        ("agent-welcome", "welcome", None),
        ("agent-routing", "routing", None),
        ("agent-goodbye", "goodbye", None),
        ("agent-alpha", "ordinary", "community-alpha"),
        ("agent-beta", "ordinary", "community-beta"),
    ]
    return {
        "schemaVersion": "2.1.0",
        "agents": [
            {
                "agentId": identifier,
                "name": identifier,
                "prompt": "Synthetic approved prompt",
                "enabled": True,
                "role": role,
                "communityId": community,
                "capabilityAssignments": [],
            }
            for identifier, role, community in members
        ],
        "communities": [
            {
                "communityId": f"community-{name}",
                "name": name,
                "routingDescription": f"Synthetic {name} routing",
                "enabled": True,
                "entryAgentId": f"agent-{name}",
                "routable": True,
            }
            for name in ("alpha", "beta")
        ],
        "relationships": [],
        "communityConnections": [],
        "layout": {"communities": [], "agentsByCommunity": {}},
        "tools": [],
        "mcpConnections": [],
    }


@pytest.fixture
def configuration_graph() -> dict:
    return configuration_graph_document()


@pytest.fixture
def graph_v2(configuration_graph):
    graph = copy.deepcopy(configuration_graph)
    graph["schemaVersion"] = "2.1.0"
    graph["agents"].append(
        {**graph["agents"][3], "agentId": "agent-alpha-peer", "name": "Alpha peer"}
    )
    graph["relationships"] = [
        {
            "relationshipId": "alpha-handover",
            "sourceAgentId": "agent-alpha",
            "targetAgentId": "agent-alpha-peer",
            "allowedContextFields": ["request_summary", "transfer_reason"],
        }
    ]
    graph["communityConnections"] = [
        {
            "connectionId": "alpha-to-beta",
            "sourceCommunityId": "community-alpha",
            "targetCommunityId": "community-beta",
            "allowedContextFields": ["request_summary", "transfer_reason"],
        }
    ]
    graph["layout"] = {
        "communities": [
            {"nodeId": "community-alpha", "x": 0, "y": 0},
            {"nodeId": "community-beta", "x": 240, "y": 0},
        ],
        "agentsByCommunity": {
            "community-alpha": [
                {"nodeId": "agent-alpha", "x": 0, "y": 0},
                {"nodeId": "agent-alpha-peer", "x": 240, "y": 0},
            ]
        },
    }
    return graph


@pytest.fixture(autouse=True)
def isolated_configuration(monkeypatch: pytest.MonkeyPatch) -> None:
    for name in tuple(os.environ):
        if name.startswith(("CALLER_", "AZURE_", "OPENAI_")) and name != "CALLER_UI_URL":
            monkeypatch.delenv(name)


def capability_graph_document() -> dict:
    configuration_graph = configuration_graph_document()
    configuration_graph["tools"] = [
        {
            "toolId": "tool-public",
            "name": "Public lookup",
            "description": "Synthetic public lookup",
            "schemaVersion": "1.0.0",
            "inputSchema": {"type": "object", "additionalProperties": False},
            "outputAllowlist": ["name"],
            "enabled": True,
            "approvedDestinationRef": "fixture-public-endpoint",
            "mcpConnectionId": "connection-one",
            "effect": "read_only",
            "classification": "public",
        }
    ]
    configuration_graph["mcpConnections"] = [
        {
            "connectionId": "connection-one",
            "name": "Reviewed connection",
            "approvedEndpointRef": "fixture-public-endpoint",
            "enabled": True,
            "credentialRef": "secret://fixture-connection",
            "reviewedCapabilityCatalog": [
                {
                    "actionName": "lookup",
                    "inputSchema": {"type": "object"},
                    "outputAllowlist": ["name"],
                    "effect": "read_only",
                    "classification": "public",
                }
            ],
        }
    ]
    configuration_graph["agents"][3]["capabilityAssignments"] = [
        {
            "agentId": "agent-alpha",
            "toolId": "tool-public",
            "permittedActionNames": ["lookup"],
            "allowedInputConstraints": {},
        }
    ]
    return configuration_graph


CONSOLE_ADDRESS = "https://docs.example.invalid/mcp"


def with_console_server(graph: dict, address: str = CONSOLE_ADDRESS, **descriptions: str) -> dict:
    """Return the graph with an allowed server from the console; agent-alpha gets its tools."""
    from management_app.models.capabilities import allowed_action, console_tool, server_identifier

    graph = copy.deepcopy(graph)
    identifier = server_identifier(address)
    connection = {
        "connectionId": identifier,
        "name": "Synthetic docs",
        "approvedEndpointRef": identifier,
        "enabled": True,
        "address": address,
        "reviewedCapabilityCatalog": [
            allowed_action(
                name,
                {"type": "object", "properties": {"query": {"type": "string"}}},
                {
                    "description": description,
                    "readOnly": True,
                    "allowedBy": "editor-fixture",
                    "allowedAt": "2027-01-02T09:00:00Z",
                },
            )
            for name, description in (descriptions or {"search": "Search the docs"}).items()
        ],
    }
    graph["mcpConnections"].append(connection)
    for action in connection["reviewedCapabilityCatalog"]:
        tool = console_tool(connection, action)
        graph["tools"].append(tool)
        graph["agents"][3]["capabilityAssignments"].append(
            {
                "agentId": "agent-alpha",
                "toolId": tool["toolId"],
                "permittedActionNames": [action["actionName"]],
                "allowedInputConstraints": {},
            }
        )
    return graph


@pytest.fixture
def console_graph(configuration_graph) -> dict:
    return with_console_server(configuration_graph)


@pytest.fixture
def capability_graph() -> dict:
    return capability_graph_document()


@dataclass(eq=False)
class _Waiter:
    due: float
    loop: asyncio.AbstractEventLoop
    fire: Callable[[], None]


class ManualClock:
    """The injected draft clock: `now`, `sleep` and `timeout` move only when it advances.

    `advance` may run on any thread; due waiters wake on their own loop. Nothing here reads
    real or loop time.
    """

    def __init__(self, start: float) -> None:
        self._now = float(start)
        self._lock = threading.Lock()
        self._waiters: list[_Waiter] = []

    def now(self) -> float:
        return self._now

    def advance(self, duration: float | timedelta) -> None:
        seconds = duration.total_seconds() if isinstance(duration, timedelta) else duration
        if seconds < 0:
            raise ValueError("clock_cannot_go_back")
        with self._lock:
            self._now += seconds
        self._wake()

    def next_due(self) -> float | None:
        loop = asyncio.get_running_loop()
        with self._lock:
            return min((w.due for w in self._waiters if w.loop is loop), default=None)

    def _register(self, seconds: float, fire: Callable[[], None]) -> _Waiter:
        waiter = _Waiter(self._now + max(seconds, 0), asyncio.get_running_loop(), fire)
        with self._lock:
            self._waiters.append(waiter)
        self._wake()
        return waiter

    def _discard(self, waiter: _Waiter) -> None:
        with self._lock:
            if waiter in self._waiters:
                self._waiters.remove(waiter)

    def _wake(self) -> None:
        with self._lock:
            due = [w for w in self._waiters if w.due <= self._now or w.loop.is_closed()]
            self._waiters = [w for w in self._waiters if w not in due]
        for waiter in due:
            if not waiter.loop.is_closed():
                waiter.loop.call_soon_threadsafe(waiter.fire)

    async def sleep(self, seconds: float) -> None:
        future = asyncio.get_running_loop().create_future()

        def fire() -> None:
            if not future.done():
                future.set_result(None)

        waiter = self._register(seconds, fire)
        try:
            await future
        finally:
            self._discard(waiter)

    @contextlib.asynccontextmanager
    async def timeout(self, seconds: float) -> AsyncIterator[None]:
        loop = asyncio.get_running_loop()
        async with asyncio.timeout(None) as scope:
            entered = [True]

            def fire() -> None:
                if entered[0]:
                    scope.reschedule(loop.time())

            waiter = self._register(seconds, fire)
            try:
                yield
            finally:
                entered[0] = False
                self._discard(waiter)

    async def settle(self) -> None:
        """Yield until no ready callback or due loop timer remains on this loop.

        A clock timeout fires through `reschedule(loop.time())`, a loop timer that is due at
        once, so due timers count as work too. Real-time timers set in the future do not.
        """
        loop = asyncio.get_running_loop()
        for _ in range(100_000):
            await asyncio.sleep(0)
            now = loop.time()
            if not loop._ready and not any(  # type: ignore[attr-defined]
                not handle.cancelled() and handle.when() <= now
                for handle in loop._scheduled  # type: ignore[attr-defined]
            ):
                return
        raise AssertionError("loop_never_settled")

    async def run_until(self, target: float) -> None:
        """Advance to each due waiter in turn on this loop, then to `target`."""
        await self.settle()
        while (due := self.next_due()) is not None and due <= target:
            self.advance(max(due - self._now, 0))
            await self.settle()
        if target > self._now:
            self.advance(target - self._now)
            await self.settle()

    async def run_for(self, seconds: float) -> None:
        await self.run_until(self._now + seconds)


class CosmosStandIn:
    """One Cosmos container with one partition: ETags, batches, expiry and the known queries.

    It returns the store's own fields with every item, as the real one does. `items` holds what was
    written, so that tests can compare it.
    """

    def __init__(self, clock):
        self.clock = clock
        self.items = {}
        self.written = {}
        self.batches = []
        self.reads = []
        self.queries = []
        self.sequence = 0
        self.fail_operation = None
        self.authority_conflict = False
        self.concurrent_writes = []
        self.pending_receipts = {}

    def _stored(self, key):
        """The item with the store's fields, or None if it is missing or its time is over."""
        item = self.items.get(key)
        if item is None:
            return None
        written = self.written.setdefault(key, int(self.clock()))
        if (item.get("ttl") or -1) > 0 and written + item["ttl"] <= self.clock():
            del self.items[key], self.written[key]
            return None
        own = {"_rid": "rid", "_self": "self", "_attachments": "attachments/", "_ts": written}
        return copy.deepcopy(item) | own

    async def read_item(self, *, item, partition_key, initial_headers):
        from azure.cosmos.exceptions import CosmosResourceNotFoundError

        assert partition_key == "default"
        assert initial_headers == {"x-ms-consistency-level": "Strong"}
        self.reads.append(item)
        await asyncio.sleep(0)
        if (stored := self._stored(item)) is None:
            raise CosmosResourceNotFoundError(status_code=404, message="synthetic-private-details")
        return stored

    async def execute_item_batch(self, *, batch_operations, partition_key, retry_write):
        from azure.cosmos.exceptions import CosmosBatchOperationError

        assert partition_key == "default" and retry_write == 0
        await asyncio.sleep(0)
        if self.authority_conflict and "security-authority" in self.items:
            self.authority_conflict = False
            self.items["security-authority"]["admissionSequence"] += 1
            self.items["security-authority"]["_etag"] = '"concurrent-admission"'
            self.concurrent_writes.append("security-authority")
        changed, results = {}, []
        for index, (action, args, *options) in enumerate(batch_operations):
            key = args[0]["id"] if action == "create" else args[0]
            current = changed[key] if key in changed else self._stored(key)
            status = 200
            if index == self.fail_operation:
                status = 500
            elif action == "create":
                status = 409 if current else 201
            elif current is None:
                status = 404
            elif current["_etag"] != options[0]["if_match_etag"]:
                status = 412
            if status >= 400:
                raise CosmosBatchOperationError(
                    error_index=index, status_code=status, headers={}, message="synthetic-private"
                )
            if action == "delete":
                changed[key] = None
                results.append({"statusCode": 204})
                continue
            self.sequence += 1
            changed[key] = copy.deepcopy(args[-1]) | {"_etag": f'"stored-{self.sequence}"'}
            results.append(
                {"statusCode": status, "eTag": changed[key]["_etag"], "resourceBody": changed[key]}
            )
        for key, item in changed.items():
            self.items.pop(key, None)
            self.written.pop(key, None)
            if item is not None:
                self.items[key] = item
                self.written[key] = int(self.clock())
        self.batches.append(copy.deepcopy(batch_operations))
        return copy.deepcopy(results)

    async def query_items(self, *, query, parameters, partition_key, max_item_count):
        from management_app.adapters import draft_partition
        from management_app.adapters.configuration_repository import (
            COMMAND_PREFIX,
            REVISIONS_QUERY,
            listed_revisions,
        )

        assert partition_key == "default"
        values = {item["name"].removeprefix("@"): item["value"] for item in parameters}
        self.queries.append((query, values))
        await asyncio.sleep(0)
        rows = [row for key in list(self.items) if (row := self._stored(key)) is not None]
        if query == REVISIONS_QUERY:
            for row in listed_revisions(rows, **values):
                yield row
            return
        limit = values["limit"]
        assert max_item_count == limit
        if query in (draft_partition.DRAFTS_QUERY, draft_partition.OVERLAPS_QUERY):
            rows = [
                row
                for row in rows
                if row.get("kind") == "draft-v1"
                and row["namespace"] == values["group"]
                and row["owner"] != values.get("own")
                and row["expires"] > values["now"]
            ]
            if query == draft_partition.OVERLAPS_QUERY:
                fields = ("kind", "namespace", "owner", "stamps", "expires")
                rows = [{name: row[name] for name in fields} for row in rows]
        else:
            rows = [row for row in rows if row["id"].startswith(COMMAND_PREFIX)]
            if query in (draft_partition.RECEIPTS_QUERY, draft_partition.ENDED_QUERY):
                rows = [row for row in rows if row.get("draftId") == values["draft"]]
                if query == draft_partition.ENDED_QUERY:
                    rows = [row for row in rows if row.get("ended") is True]
                else:
                    rows.sort(key=lambda row: row["receipt"]["timestamp"], reverse=True)
            elif query in (draft_partition.WAITING_QUERY, draft_partition.OWNER_WAITING_QUERY):
                deadlines = (
                    {"id": row["id"], "owner": row.get("owner")}
                    | {"deadline": row["receipt"].get("audit_deadline")}
                    for row in sorted(rows, key=lambda row: row["id"])
                    if row["id"] > values["after"]
                    and "acknowledged" not in row
                    and row.get("owner") == values.get("owner", row.get("owner"))
                )
                rows = list(deadlines)
            elif query == draft_partition.URGENT_QUERY:
                rows = sorted(
                    (
                        {"id": row["id"], "owner": row.get("owner"), "deadline": deadline}
                        for row in rows
                        if "acknowledged" not in row
                        and isinstance(deadline := row["receipt"].get("audit_deadline"), str)
                        and values["start"] <= deadline < values["end"]
                    ),
                    key=lambda row: row["deadline"],
                )
            else:
                raise AssertionError("unknown_query")
        for row in rows[:limit]:
            yield row


def live_partition(env, store=None):
    """The partition of the live console over a stand-in, which shows the stand-in's state."""
    from management_app.adapters.draft_partition import DraftPartition

    class Partition(DraftPartition):
        def __getattr__(self, name):
            return getattr(self.__dict__["_container"], name)

        def __setattr__(self, name, value):
            store = self.__dict__.get("_container")
            shown = store is not None and name in vars(store) and name not in vars(self)
            object.__setattr__(store if shown and name != "clock" else self, name, value)

    return Partition(
        CosmosStandIn(env.clock) if store is None else store,
        environment_ref=env.environment_ref,
        signing_key=b"synthetic signing key",
        clock=env.clock,
    )


def compose_drafts(app, access, repository, sink, clock, **policies):
    """The draft host over either partition; the builder of the test host takes only its own."""
    from management_app import composition
    from management_app.adapters.configuration_repository import SyntheticPartition

    memory = isinstance(repository.writer.container, SyntheticPartition)
    build = composition.compose_synthetic_drafts if memory else composition.compose_live_drafts
    return build(app, access, repository, sink, clock, **{"environment": "INT"} | policies)


@pytest.fixture
def draft_environments():
    from management_app.security import Principal
    from tests.integration.test_configuration_persistence import ContainerDouble
    from tests.unit.test_security import TENANT

    start = datetime(2030, 1, 1, tzinfo=UTC)
    expiry = int((start + timedelta(hours=1)).timestamp())
    owners = tuple(
        Principal(str(uuid4()), TENANT, expiry, ("Configuration.Manager",)) for _ in range(2)
    )

    class Environment:
        def __init__(self, reference):
            from management_app.adapters.configuration_repository import SyntheticBinding

            self.environment_ref = reference
            # The one binding this host's authority, partition and audit sink all share.
            self.binding = SyntheticBinding(reference)
            self.owners = owners
            self.manual = ManualClock(start.timestamp())
            # The repository, partition and recovery task all read this one clock.
            self.clock = self.manual.now
            self.container = ContainerDouble(clock=self.clock, binding=self.binding)
            self.grants = {(owner.tenant_id, owner.actor_id) for owner in owners}
            self.listeners = []

        @property
        def now(self):
            return datetime.fromtimestamp(self.manual.now(), UTC)

        def authorized(self, principal, role=None):
            person = (principal.tenant_id, principal.actor_id)
            return person in self.grants and (
                role is None
                or any(
                    role in owner.roles
                    for owner in self.owners
                    if (owner.tenant_id, owner.actor_id) == person
                )
            )

        def bind_revocation(self, listener):
            self.listeners.append(listener)

        def revoke(self, principal):
            self.grants.discard((principal.tenant_id, principal.actor_id))
            for listener in self.listeners:
                listener(principal)

        def advance(self, duration):
            self.manual.advance(duration)

    environments = Environment("draft-fixture-one"), Environment("draft-fixture-two")
    try:
        yield environments
    finally:
        for environment in environments:
            environment.container.items.clear()
            environment.container.pending_receipts.clear()
            environment.container.batches.clear()
            environment.grants.clear()


@pytest.fixture(scope="session")
def editor_host_factory(pytestconfig):
    path = Path(__file__).resolve().parents[2] / "tools/scripts/smoke.py"
    specification = importlib.util.spec_from_file_location("caller_editor_smoke", path)
    assert specification is not None and specification.loader is not None
    module = importlib.util.module_from_spec(specification)
    sys.modules[specification.name] = module
    specification.loader.exec_module(module)
    recorder = pytestconfig.pluginmanager.get_plugin("management-profile")
    if recorder is None:
        return module.running_configuration_editor

    def create_host(**kwargs):
        return module.running_configuration_editor(phase=recorder.host_phase, **kwargs)

    return create_host


@pytest.fixture
def editor_test_app(tmp_path, monkeypatch, configuration_graph):
    monkeypatch.chdir(tmp_path)
    monkeypatch.setenv("__REFLEX_SKIP_COMPILE", "true")
    monkeypatch.setenv("REFLEX_WEB_WORKDIR", str(tmp_path / "web"))

    def reject_frontend_install(*arguments, **keywords):
        pytest.fail("backend_editor_fixture_must_not_prepare_frontend_packages")

    monkeypatch.setattr(
        "reflex.utils.js_runtimes.install_frontend_packages", reject_frontend_install
    )
    fixture_path = tmp_path / "fixture.json"
    fixture_path.write_text(
        json.dumps(
            {
                "mode": "local",
                "graph": configuration_graph,
                "identities": ["manager-one", "manager-two"],
                "origin": "https://editor.example.invalid",
                "port": 9443,
            }
        ),
        encoding="utf-8",
    )
    monkeypatch.setenv("CALLER_EDITOR_TEST_FIXTURE", str(fixture_path))

    from reflex.config import get_config

    config = get_config()
    original_import = config.app_module_import
    name = "tests.editor_app"
    original_module = sys.modules.get(name)
    specification = importlib.util.spec_from_file_location(
        name, Path(__file__).with_name("editor_app.py")
    )
    assert specification is not None and specification.loader is not None
    module = importlib.util.module_from_spec(specification)
    sys.modules[name] = module
    try:
        specification.loader.exec_module(module)
        yield module
    finally:
        config.app_module_import = original_import
        if original_module is None:
            sys.modules.pop(name, None)
        else:
            sys.modules[name] = original_module


@pytest.fixture(scope="session")
def shell_url(pytestconfig) -> Iterator[str]:
    existing = os.environ.get("CALLER_UI_URL")
    if existing:
        yield existing
        return
    path = Path(__file__).resolve().parents[2] / "tools/scripts/smoke.py"
    specification = importlib.util.spec_from_file_location("caller_smoke", path)
    assert specification is not None and specification.loader is not None
    module = importlib.util.module_from_spec(specification)
    sys.modules[specification.name] = module
    specification.loader.exec_module(module)
    recorder = pytestconfig.pluginmanager.get_plugin("management-profile")
    with module.running_apps(phase=recorder.host_phase if recorder else None) as urls:
        yield urls["ui"]
