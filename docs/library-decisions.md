# Library decisions

Each capability below names the official or standard library in use, or the reason a small amount of
custom code is retained. Add a row when a dependency is added or custom code replaces one.

## Backend (`code/backend`)

| Capability | Library | Notes |
| --- | --- | --- |
| HTTP, SSE and WebSocket server | FastAPI, Uvicorn | Standard stack; no custom server code. |
| Settings | pydantic-settings | Typed environment settings. |
| Agent runtime (text and delegation) | `openai-agents` | Runs agents against Foundry; the `realtime` extra is not used. |
| GPT-Live transport | `openai` SDK `AsyncOpenAI(...).live.connect()` | `adapters/gpt_live.py` calls it through `sdk_socket`. Connection limits (256 KiB frames, one queued frame, TLS context, no proxy, no compression) are passed as `websocket_connection_options`. |
| GPT-Live event validation | Retained custom code (`GptLiveProtocol`) | The SDK parses events without schema checks. The runtime needs duplicate-key rejection, bounded sizes, exact started-session binding and closure receipts, and keeps them as a small validator over raw frames. |
| GPT-Live token | `azure-identity` credential, token read once per start | `get_bearer_token_provider` would hide the token expiry. The adapter must prove the token outlives the session boundary before it connects, so it reads the token itself and passes it as the SDK `api_key`. |
| WebSocket client/server | `websockets` (also used by the SDK and by tests) | Declared directly (`>=17.4,<18`) because the SDK `realtime` extra pins `<16` and the repository runs 17.4. |
| Cosmos DB | `azure-cosmos` | Authority container and text history container. |
| Azure credentials | `azure-identity` | Managed identity and workload identity. |
| Async HTTP transport for the Azure SDK | `aiohttp` | Required by `azure.identity.aio` and `azure.cosmos.aio`; without it the clients cannot be constructed and the start fails. azure-core's requests-based async transport does not work with the Cosmos client. |
| Permit and token verification | `PyJWT[crypto]` | Standard JWT library. |
| JSON schema checks | `jsonschema` | Capability argument validation. |
| Telemetry | OpenTelemetry API and SDK | Content-free events and metrics. |

## Management (`code/management`)

| Capability | Library | Notes |
| --- | --- | --- |
| Console UI and state | Reflex 0.11.0 | One framework for pages and state. |
| API surface | FastAPI, httpx | Configuration API and the in-process editor requests. |
| Entra sign-in | `msal`, `PyJWT[crypto]` | Official Microsoft library for the OIDC flow; JWT verification of access tokens. |
| Capability tools | `mcp` 2 | Official MCP client for approved tool calls. |
| HTTP client for capability tools | `httpx2` (direct, `>=2.16,<3`) | MCP SDK 2 accepts only `httpx2` clients and transports. `adapters/public_tools.py` and the transport in `composition.py` use it; its API matches `httpx`. The rest of management keeps `httpx`. |
| Backend upstream socket | `websockets` | See the decision below. |
| Cosmos DB and credentials | `azure-cosmos`, `azure-identity` | Configuration store and managed identity. |
| Keys of tools | `azure-keyvault-secrets` | Official client for the Key Vault that is only for the keys of tools. The console stores, disables and deletes keys while it runs, and a secret reference in Terraform could only read them. |
| Async HTTP transport for the Azure SDK | `aiohttp` | Same reason as for the backend. |
| Formatted text in the Test page chat | `markdown-it-py` (direct, `>=4.2,<5`; already locked through Reflex) | The text relay parses each completed reply with `html=False` into an allowlisted node tree (`services/formatted_text.py`). The browser builds DOM nodes from that tree with `textContent`, so no HTML string reaches the DOM. `rx.markdown` does not apply because chat rows are built by `components/live_audio_js.py`, not Reflex state. Browser-side Markdown with an HTML sanitizer, or server-side HTML through `nh3`, would add an HTML injection surface and a new dependency. |
| Accessibility check in browser tests | `axe-playwright-python` (dev only) | Bundles axe-core and runs it through the Playwright page the tests already use. The images install no development dependencies. |

### Management upstream `websockets` usage

Kept. The voice bridge in `adapters/test_session_client.py` relays audio frames between the browser
gateway and the backend `caller.voice.v1` endpoint. The backend endpoint is a plain WebSocket
contract, not an OpenAI Live session, so the OpenAI SDK client does not apply. The text relay uses
`httpx` streaming and needs no socket. The upstream socket sets the same bounds the backend
enforces (frame size, queue, no proxy, no redirects), so no second client library is warranted.

## Tools (`code/tools`)

| Capability | Library | Notes |
| --- | --- | --- |
| Lint, format, types | ruff, mypy | Standard tooling. |
| Secret scanning, hooks | detect-secrets, pre-commit | Standard tooling. |
| Dependency advisories | pip-audit | Python advisories; image and frontend gates are in `scripts/audit_dependencies.py`. |
| Tests | pytest, psutil | Shared fixtures. |
| Parallel tests | `pytest-xdist` (not adopted) | Available on the approved mirror and it cut the backend suite from about 65 s to about 40 s locally with all 510 tests passing. Adding it needs lock entries whose artifact URLs point at the public file host; that host is unreachable from the workstation, so the lock cannot be produced and verified here. Add `pytest-xdist` to the backend dev group and `-n auto` to its `addopts` in a change that can run `check_publication.py relocate`. The management and tools suites stay serial: their browser and process cases share ports and builds. |
| Config and docs parsing | pyyaml, json5, markdown-it-py, cel-python | Workflow, Terraform JSON and doc link checks. |

## Retained custom code

- `GptLiveProtocol` validation and closure-receipt handling (above).
- Management gateway relay and per-turn permit builder: they implement the console boundary (the
  browser never reaches the backend directly) and have no library equivalent.
- Terraform delivery helpers in `code/tools/scripts/terraform_delivery.py`: thin wrappers over the
  Terraform CLI that enforce state-key and approval checks.

## Infrastructure (code/infra)

| Capability | Library | Notes |
| --- | --- | --- |
| Azure resources | hashicorp/azurerm 5.15.0 | Pinned exactly in every module and root. |
| Key Vault secret writes and read-only data sources | Azure/azapi 2.14.0 | Used only to write vault secrets through the management API (a GitHub-hosted runner cannot reach a private vault's data plane) and for read-only data sources that azurerm lacks. The Foundry account and model deployments use `azurerm` resources. The secret value goes through the provider's sensitive body input. |
| Permit signing key pair | hashicorp/tls 4.4.2 | Used only by the permit-key module (FR-051). The private key reaches the vault and the remote state, as the owner approved. |
| Directory objects | none in Terraform | azuread is not used (FR-042). The identity script administers directory objects. |
| Terraform security scan | Trivy config | Same digest-pinned Trivy image (0.76.2) as the image scan, in scripts/audit_dependencies.py. |
| Script tests | Pester 5 | For code/infra/scripts/identity/. |

## Versions kept below the latest

Checked on 2026-11-30 against PyPI, npm, nodejs.org and the HashiCorp release index. Every other
locked package, image, action, provider and tool is on its newest release. Most rows are releases
that the approved package mirror does not serve yet: the mirror holds new releases back for about
seven days, and the locks are resolved through it. They need no code change; take them at the next
lock refresh after the revisit date.

| Ecosystem | Package | Kept | Latest | Reason | Revisit |
| --- | --- | --- | --- | --- | --- |
| Python | CPython for `code/tools` | 3.14.10 | 3.15.2 | `cel-python` needs `google-re2`, which publishes no CPython 3.15 wheel (newest wheels are cp314). The applications run 3.15.2. | When `google-re2` ships cp315 wheels. |
| Node.js | Node in CI and the management build image | 24.22.3 | 26.13.1 | Owner decision for feature 008: Node stays on the 24 line, latest patch (spec FR-004). | Next dependency review. |
| npm | `minimatch` | 10.2.6 | 11.0.18 | GHSA-g3hv-75wg-m249 is fixed in 11.0.1, but even 11.0.18 lacks `makeRe`, imported by `@react-router/fs-routes` through 8.5.5. No 10.x fix exists. | When a compatible fix appears. |
| npm | `minimatch` | 10.2.6 | 11.0.18 | GHSA-c859-jr93-m5j4 is fixed in 11.0.8; the same `makeRe` incompatibility applies. | When a compatible fix appears. |
| PyPI | `httpx` | 0.28.1 | 0.29.0 | Published 2026-11-26; not yet on the approved mirror. All four projects. | 2026-12-04 |
| PyPI | `httpx2`, `httpcore2` | 2.16.2 | 2.17.0 | Published 2026-11-30; not yet on the approved mirror. Backend, management, e2e. | 2026-12-08 |
| PyPI | `openai` | 3.57.0 | 3.60.0 | Published 2026-11-26; not yet on the approved mirror. Backend, e2e. | 2026-12-04 |
| PyPI | `uvicorn` | 0.54.0 | 0.55.0 | Published 2026-11-28; not yet on the approved mirror. Backend, management, e2e. | 2026-12-06 |
| PyPI | `packaging` | 26.3 | 26.4 | Published 2026-11-23; not yet on the approved mirror. All four projects. | 2026-12-01 |
| PyPI | `platformdirs` | 4.14.8 | 4.14.9 | Published 2026-11-27; not yet on the approved mirror. Management, tools, e2e. | 2026-12-05 |
| PyPI | `reflex-build-sdk`, `reflex-hosting-cli` | 0.1.1, 0.2.2 | 0.1.2, 0.2.2.post1 | Published 2026-11-23; not yet on the approved mirror. Management, e2e (through Reflex). | 2026-12-01 |
| PyPI | `cyclonedx-python-lib`, `python-discovery` | 11.12.0, 1.9.6 | 11.14.0, 1.9.9 | Published 2026-11-30; not yet on the approved mirror. Tools only. | 2026-12-08 |
| PyPI | `filelock`, `virtualenv` | 4.3.0, 21.15.12 | 4.3.2, 21.15.14 | Published 2026-11-27; not yet on the approved mirror. Tools only. | 2026-12-05 |

No upgrade was reverted: every upgrade that failed a check was fixed in code without a behavior
change (Starlette 1.10 streaming in `api/text.py`, the MCP SDK 2 API and `httpx2` transport in
management). The images build on Python 3.15 on GitHub runners (probe P2, task T007), so no
application fell back to 3.14.

### Versions pinned above Reflex

Reflex 0.11.0 pins `react-router`, `@react-router/node`, `@react-router/dev` and
`@react-router/fs-routes` to 8.4.0, which has two HIGH advisories published on 2026-12-01
(GHSA-2rq8-3rm6-2w8f, GHSA-qhgm-jj2j-75wj; fixed in 8.5.1). `code/management/rxconfig.py` sets all four to
8.5.2, the newest 8.x release, as direct pins, not as overrides (npm rejects an override of a direct
dependency). Remove the pin when a Reflex release pins 8.5.1 or newer.

On 2026-12-01 OSV also published GHSA-37g9-w4hg-h9qr (HIGH, memory exhaustion through unbounded
automatic pong responses) for `ws` below 8.23.0. `engine.io-client` 6.6.8, the newest release (through
`socket.io-client` 4.8.4, which Reflex pins), still requires `ws ~8.21.0`, so `rxconfig.py` adds a
framework override (`PackageJson.OVERRIDES`; `ws` is not a direct dependency). On 2026-12-30 two more
HIGH advisories followed (GHSA-rx28-c24h-x234, memory exhaustion, and GHSA-w7p6-25gg-jppr, a crash
while parsing frames; both fixed in 8.23.2), so the override is now `ws: 8.23.4`, the newest release. The
browser bundle uses the native `WebSocket`; `ws` serves only the Node side. Remove the override when
`engine.io-client` accepts `ws` 8.23.2 or newer.

On 2026-12-22 GHSA-67xj-gfww-g738 (Moderate, CPU exhaustion while parsing selectors) was published for
`postcss-selector-parser` 7 below 7.1.8. `@tailwindcss/typography` 0.5.20 pins 6.0.10, which an earlier
advisory already made us override to 7.1.6; `rxconfig.py` now sets that override to 7.1.8. Remove it when
`@tailwindcss/typography` accepts a fixed release.
