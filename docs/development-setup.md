# Development Setup

## Scope and Prerequisites

Use native Windows PowerShell or a Linux shell, Git, uv 0.13.10, Python 3.15.2 for the applications
(`code/backend`, `code/management`, `code/e2e`) and Python 3.14.10 for the development tools (`code/tools`).
The tools stay on 3.14 because `google-re2` publishes no CPython 3.15 wheel; see
[library decisions](library-decisions.md#versions-kept-below-the-latest).
Each application and the development tools have independent environments and committed locks.
Do not substitute a shared uv workspace or a WSL-only result for native Windows verification.
Docker with Linux containers is needed later for actual image verification, not for native tests.

Terraform needs no installation: the tools prepare a pinned, hash-verified Terraform 1.17.2 binary
(`verify_terraform.py prepare`) and run every Terraform test with mocked providers and no credential. Docker is also
used for the pinned Trivy configuration scan in `verify_terraform.py check`. Deploying an environment is described
in [Environment bring-up](runbooks/environment-bring-up.md).

Dependency and browser preparation may use the internet. Once prepared, local application
verification must require no Azure login, Cosmos emulator, phone number, model endpoint or
external-service credentials. Do not disable TLS verification to resolve download failures.

The repository is `PerfectThymeTech/allegro` (formerly `marvinbuss/allegro`; GitHub redirects the old address).
Point an existing clone at the new name once:

```text
git remote set-url origin https://github.com/PerfectThymeTech/allegro.git
```

## Published Browser Test Setup

Maintained guidance lives at repository-root `docs/`; application contracts remain under
`code/contracts/` and feature specifications under `specs/`. The documentation verifier scans
all three, checks local links/images/assets/heading fragments and refuses a second maintained
`code/docs/` tree. Earlier path literals and acceptance counts below are historical evidence.

For the isolated generated-identity HTTPS/WSS editor and console fixture, run from root:

```powershell
uv run --directory code/tools --locked --no-sync python scripts/smoke.py --editor
```

The helper builds the normal Reflex frontend within a 300-second budget and starts
both owned apps under one 120-second readiness deadline. Open its emitted HTTPS URL, sign in
through the fixture-only declared manager route and use the sidebar: Community and Agent, Test,
Status and Settings. On the Test page, start is explicit;
text acquires no microphone, shows a notice that only their owner can see text test conversations
and that they are deleted automatically, and that editors can see a short summary if summaries are on,
speech permission precedes tickets, and Ctrl+C disposes
owned processes and temporary test keys/trust. No actual provider, cloud identity/store or physical
device qualification is performed by this controlled fixture. Do not load fixture logins or
keys into the shipped app.

For a real reviewed environment, follow the exact [test composition contract](configuration-guide.md#explicit-test-composition).
Both services require explicit independently authorized factories; a URL, reference, environment
toggle or successful local test supplies no authority. The operator must separately approve
existing Foundry deployment/model/version, identity, quota, lifecycle/residency/retention and
spend/device scope before T062/T086/T087. Default startup discovers no credentials and mounts
no ambient runtime test endpoint. Pending cleanup remains occupied until independently verified.

Current feature-specific local results and remaining gates are maintained in
[feature 002 tasks](../specs/002-multimodal-agent-management/tasks.md).

## Current Verification Profiles

See [release gates](acceptance/release-gates.md) and [runbooks](runbooks/README.md). Default apps
still keep business/live routes disabled.

The user approved `types-psutil` for the independent tools environment only; its locked
typeshed stubs match psutil 7.2.2. No selected-editor interpreter or application lock was changed.
The editor test host now uses supported `APP_MODULE_IMPORT=tests.editor_app` across frontend
reinitialization. Its unattended compiler and the Mermaid renderer also close inherited stdin
with `subprocess.DEVNULL`; output logs and owned process cleanup remain unchanged. Red-first
invocation checks pass and earlier full suites/27 diagram renders passed. The later full
management suite again has 24 prerender errors, so stdin hardening is not a complete fix;
no SSR/profile/timeout or assertion was changed to conceal failures.

## Preview Module Initialization

The management config's `PreviewWarmupPlugin` uses Reflex's supported pre-compile modify
task to add a Vite `configurePreviewServer` hook. It imports the completed server bundle
before the preview server begins handling timed prerender requests. React Router otherwise
performs that import lazily inside its first request; a fresh retained-bundle import on this
Windows host took 34,037 ms, exceeding the unchanged 10-second page-request budget.

Module initialization remains inside the original 180-second build budget. The hook changes
no SSR setting, package manager, dependencies, page handlers or request timeout. Template
changes fail closed rather than silently skipping the hook. Unit and real-Node regressions
verify registration, idempotency, template drift and that removing the import `await` permits
requests before initialization. The first complete Windows run after this change passes all
405 then-collected cases, without skips/deselection; final cross-platform acceptance still
requires observed CI for this source revision.

```mermaid
sequenceDiagram
	participant Build as Frontend build
	participant Preview as Vite preview startup
	participant Module as Server module
	participant Page as Prerender request
	Build->>Preview: Initialize under original build budget
	Preview->>Module: Await server bundle import
	Module-->>Preview: Module initialized
	Preview-->>Build: Preview ready
	Build->>Page: Fetch page under original request budget
	Page->>Module: Reuse initialized handler
	Module-->>Page: Rendered page
```

The final combined profile also passes all 407 management cases, including the real Node
ordering tests, plus 384 runtime and 149 tooling cases. Remote verification is still required
before foundation acceptance; earlier failing runs are retained in the evidence record.

Hosted Windows additionally exposes a temporary-directory path-identity issue: its DOS 8.3
alias is treated differently by Vite output and React Router manifest lookup. The editor
harness now resolves its owned temporary root before deriving fixture, web and certificate
paths, keeping one canonical identity across Python and Node. A red-first regression checks
absolute canonical child paths. This does not change temp isolation, SSR, dependencies or
budgets. The user-approved compiler diagnostic identified this mismatch; temporary upload
steps were removed and its remote artifact was deleted early after local retrieval.

## Public and Local Feeds

Publishable Python locks use public PyPI artifact metadata and the frontend lock uses
registry-relative, integrity-pinned packages. Shared builds default to public registries.
Private workstation feed addresses belong only in the Git-ignored `code/.local/` directory
or process environment, never in locks, source, workflow YAML, documentation or image settings.

PowerShell:

```powershell
$env:UV_DEFAULT_INDEX = "https://pypi.org/simple"
$env:NPM_CONFIG_REGISTRY = "https://registry.npmjs.org/"
```

Linux:

```bash
export UV_DEFAULT_INDEX=https://pypi.org/simple
export NPM_CONFIG_REGISTRY=https://registry.npmjs.org/
```

On this workstation, the approved private values are already stored in the ignored
`code/.local/feeds.toml` file. Tooling, frontend preparation and direct smoke/editor helpers load
it automatically: no shell activation or extra environment-setting step is required. Explicit
process variables still take precedence. CI ignores the local file and retains public defaults.
Only the three registry variables are accepted; malformed/unsafe URLs fail with a fixed error
without echoing their values. Do not commit this file or local lock backups. TLS stays verified.

For local preparation, the helper exports exact hashed requirements from the checked public
locks, installs through the automatically configured mirror into each project's own environment,
and installs the two editable local applications without changing dependency versions. The real
three-environment preparation and Terraform preparation passed with all public Python locks
byte-identical afterward. Prepared verification uses no-sync internally, while `ci.py check`
still explicitly validates all three public locks offline. No frozen/stale-lock bypass is used.
Frontend, management test and smoke/editor commands use the same process-local mirror
settings, but generate files only in [disposable projects](#frontend-and-browser-preparation).
The publication guard remains independent and rejects private origins even if someone
force-stages ignored local settings.

For the initial relocation, each Python artifact's filename, SHA-256 and size matched public
PyPI metadata before its URL changed. All three relocated locks pass uv's offline check;
Bun accepts its registry-relative lock with every version/integrity retained. Public artifact
downloads are not inferred from metadata validation. The Windows native HTTPS client fetched
Python metadata; local uv/OpenSSL and npm public metadata TLS attempts failed, with no trust
bypass. Private originals and generated metadata remain ignored. Subsequent relocation uses
`check_publication.py relocate --metadata <local-metadata.json>` and rejects missing/mismatched
artifacts before writing. Do not guess URLs or remove lock/integrity checks to make CI pass.

## Package origin checks

[Install the hooks](#install-publication-hooks) before committing. Each diamond blocks
on a match or an incomplete check. Frontend downloads stay outside the publication
path: `ci.py frontend`, management tests (`quick` and `test`) and smoke/editor hosts
discard generated locks rather than writing them back to the checkout.

```mermaid
flowchart LR
    S[Staged content] --> C{Commit hook}
    C -->|Clean| O[Outgoing commits]
    O --> P{Push hook}
    P -->|Clean| H{PR history}
    H -->|Clean| M{Full merge candidate}
    M -->|Clean| R[Review]
    L[Tracked lock] -->|Read only copy| W[Ignored disposable workspace]
    D[Private downloads] --> W
    W --> G[Generation and tests]
    G --> X[Discard generated lock]
```

Run the local check from the repository root with the prepared tools:

```text
uv run --project code/tools --no-sync python code/tools/scripts/check_publication.py check
```

| Entry point | What `check_publication.py` checks | What a pass does not prove |
|---|---|---|
| Local command above or `publication-origins` in pre-commit | `check`: tracked and nonignored untracked files, the exact index (including binary blobs), and history reachable from local refs | No coverage of unfetched refs or changes staged later |
| Same command in a shallow checkout | `check` sees only available history | A clean tip says nothing about missing ancestors |
| Contributor or agent commit hook | `index`: the active staged snapshot after earlier listeners, including binary blobs and files absent on disk | Not unstaged changes or prior commits |
| Contributor or agent push hook | `outbound`: each proposed tip minus its advertised destination history. A new ref needs every reachable commit; deletions send none | Stale tracking refs and other remotes cannot establish a baseline. Running without Git's update stream tests no updates |
| CI **Candidate package history** | `candidate`: PR commits outside the base first, then `check` on the exact test merge and a blob scan of its full ancestry, including the base | Not unrelated branches or tags |
| CI **Repository package history** (manual dispatch) | `check --require-complete` in a separate full checkout of all branches and tags | The flag proves completeness of fetched history, not that an arbitrary local checkout fetched every ref |

For `publication_history_incomplete`, run `git fetch --unshallow origin` for a shallow
checkout or `git fetch --refetch --no-filter origin` for missing objects. Confirm the
required refs are present and retry. Restore unavailable Git before retrying a failed
or timed-out check. Diagnostics omit unsafe filenames, matching values and Git errors.
For a committed match, stop and follow [package origin recovery](security.md#package-origin-recovery).

## Locked Python Preparation

Run from repository root, using either native shell:

```text
uv python install 3.15.2 3.14.10
uv sync --project code/backend --locked --group dev
uv sync --project code/management --locked --group dev
uv sync --project code/tools --locked
```

The portable helper automatically selects local mirrors where the ignored settings file exists.
Its bootstrap uses only standard-library Python before installing the tools dependencies:

```text
uv run --no-project --python 3.14.10 python code/tools/scripts/ci.py prepare
```

The direct `uv sync` commands above are the public-registry/CI alternative, not the local mirror
bootstrap. Use the helper here to keep private registry URLs out of canonical locks. No `.env`
file is evaluated as shell code and no workstation configuration is loaded by the shipped apps.

Missing or stale locks must fail. Do not replace `--locked` with an implicit dependency update.
The backend alone includes the OpenAI Agents SDK; configuration CRUD does not require that
dependency in management. Neither preparation nor imports prove live SDK or Azure compatibility.

## Frontend and Browser Preparation

After preparing the locked environments, run from the repository root on Windows or Linux:

```text
uv run --project code/tools --no-sync python code/tools/scripts/ci.py frontend
```

The helper initializes and exports the existing app in one fresh project and installs
Chromium. Do not run Reflex directly in the checkout: even a separate web directory
does not isolate its saved `reflex.lock/`. Waiting for a restore at shutdown would
still let a concurrent commit capture an intermediate lock.

Each invocation copies current tracked and nonignored untracked inputs under ignored
`code/.local/`, without copying virtual environments, build caches or local settings.
It uses the prepared project interpreters. Generated locks and web assets are
discarded, never copied back. A subsequent [test run](testing.md) prepares its own
project; it does not rely on a `.web/` left by an earlier command.

`frontend_lock_conflict` means the original lock directory changed during the run.
Keep the contributor's edits, review additions, deletions and changed bytes, then rerun.
For `frontend_workspace_invalid`, check that the reviewed lock files are present,
`code/.local/` is ignored and writable, and inputs are not links or junctions.
After a forced shutdown, remove only the abandoned directory you own, once its
children have stopped. Never clear other runs or restore the tracked lock wholesale.

Reflex 0.11.0, Bun 1.4.4 and Node 24.22.3 completed export on native Windows through the
approved feeds. Reflex 0.11.0 downloads Bun 1.4.4 itself; it falls back to npm when that download
is blocked, so prepare Bun 1.4.4 first on a restricted network. A Bun 1.4.4 or later on `PATH`
skips the download, which is how CI and the management image get it. A failed download is reported
as `bun_download_failed` with its HTTP status. npm loosens the saved pins and
replaces the Bun lock with its own **only in the disposable project**. The reviewed versions
and integrity hashes in the checkout must remain byte-identical. Chromium installation and Linux
system-library preparation are separate requirements, not implied by that successful export.
Provision Playwright's Linux browser libraries using the official platform prerequisites;
any administrator-only installation must be performed by the operator, not hidden behind an
interactive elevation prompt. Browser tests may not silently skip missing prerequisites.

## Static Checks and Tooling Tests

### Install publication hooks

After preparing the environments, run these commands from the repository root on Windows
or Linux, **before the first commit**. Install the full contributor checks first, then wrap
them with the publication guard. On repeat installs run only the last two commands.

```text
uv run --project code/tools --no-sync pre-commit install --config code/.pre-commit-config.yaml
uv run --project code/tools --no-sync python code/tools/scripts/publication_hooks.py install
uv run --project code/tools --no-sync python code/tools/scripts/publication_hooks.py verify
```

The installer uses the prepared tools interpreter without downloading packages. It preserves
existing listeners beside the hooks as `*.before-publication`. The commit guard reads the
final Git index after earlier checks, not the working files. If blocked, correct the file and
re-stage it. The push guard checks every outgoing update, including reverted changes, before
passing the original arguments and input to an existing push listener. It scans the full
history on first push. For missing history, run the indicated fetch command and retry.
Listener output is suppressed to protect settings. If a pre-commit listener fails, the guard
reports `publication_checks_failed` and the command that shows the details; reinstalling the
hooks doesn't help. For a failed push listener, run its checks separately.

`install` never overwrites a hook that another process changes while it runs, and a hook stays
in place throughout. Linux exchanges the old hook and the guard in one step (`renameat2`) and
puts the old one back if it isn't exactly what was inspected. Windows locks other writers out
and rewrites the hook in place. After such a change, or where neither works, `install` fails;
run it again once the other writer has finished. If it reports `publication_hook_kept`, or was
killed, a displaced hook can remain as `<hook>.publication-*` in the hooks directory. Compare it
with the current hook and restore anything you need before deleting it.

Cloud setup installs only the guard pair. Session start repeats installation and verification
in Git's active hook directory after any agent redirection. Each guard names its own hooks
directory, so when an agent listener runs setup's `.git/hooks` guard, that guard rechecks its
own input and chains only to its own listener. While another directory is active, `install`
also refreshes setup's guards there, and `verify` checks them. Session start leaves the
commit-message trailer and Spec Kit hooks alone. On `publication_hooks_unavailable`,
**stop checkpointing**. Check `git rev-parse --git-path hooks`: use a writable, private hooks
directory directly under this checkout's `.git`, not a shared directory or linked worktree.
Restore missing listeners and the prepared environment, then repeat `install` and `verify`.
Do not discard backups, bypass hooks or change global Git settings. Verify again after any
hook-path change. If a hosted checkpoint skips the hooks, report the integration gap rather
than publishing.

### Run checks

```text
uv run --project code/tools --locked python code/tools/scripts/ci.py check
uv run --project code/tools --locked pre-commit run --config code/.pre-commit-config.yaml --all-files
uv run --project code/tools --locked pytest code/tools/tests -q
```

The portable check helper includes tracked and untracked source files without staging them.
By contrast, pre-commit's `--all-files` includes Git-tracked files only. Hooks run from repository
root and invoke locked lint/format, both application type checks, whitespace checks and offline
secret detection. They do not need cloud credentials. Whitespace checks never mutate files;
explicit formatting can use `check_whitespace.py --fix` with reviewed text-file paths.
Secret failures report only file, line and detector type, never candidate values. Missing scan
inputs or scanner errors are failures, not clean results.
The scan skips the evidence lines that `gates.py log` writes only in `specs/<feature>/gates.md`,
where commit SHAs and digests look like secrets. A `final-reassessment` input digest map must
be in a recognized snapshot and include every expected key exactly once. The spec, plan, tasks,
and constitution require 64-character file digests; implementation, tests, and configuration can
use 40-character Git SHAs or 64-character content digests. Lines with other long values or unusual
text are still scanned. In `specs/<feature>/spec.md`, the scan skips only a line that holds nothing
but the `"revision"` key and a 40-character commit SHA, which the `sdd-scope` block requires.

Only Reflex's generated `reflex.lock/package.json` is exempt from whitespace checks because
the framework rewrites it without a final newline on compilation. It remains secret-scanned;
authored files and other locks retain the normal whitespace gate.

## Owned Local Smoke

```text
uv run --project code/tools --no-sync python code/tools/scripts/smoke.py --browser
```

The harness allocates three free loopback ports, removes inherited live-service settings,
starts both real applications, and allows at most 120 seconds for readiness after dependency
preparation. A generated `CALLER_INSTANCE_ID` is returned as `X-Caller-Instance` so an unrelated
existing server cannot satisfy its probes. Post-ready health requests have a one-second budget.
The UI's listening port must also belong to an owned child process, not merely return HTML.
Browser mode exercises the actual Reflex shell at 360/768/1440 widths. Screenshots stay
in the disposable project. Management, smoke and editor commands start in dedicated
POSIX process groups or suspended in Windows until assigned to a Job Object. Cleanup
terminates the group or job and waits for exit before disposal, even when the parent
exits first, fails, times out or is interrupted. Nested POSIX hosts have separate
groups in the outer command's session, so a pytest timeout also stops its editors
and runtime workers before their disposable directories are removed.

Combined child output is drained in memory, never spooled to a raw log. Classification
uses a 64 KiB tail. Browser diagnostics keep at most 64 events with fixed event, outcome
and reason values; the field privacy test checks the unfiltered stream across read
boundaries and again at shutdown, not just these summaries.

Management's compiled frontend requires an absolute API URL: an empty value failed Node
prerendering when checked with Reflex 0.10.0. Image builds accept `PUBLIC_API_URL`, defaulting to
`http://localhost:3000`. Set it to the browser-visible URL when publishing a different host
port or deploying behind HTTPS; changing the runtime environment cannot rewrite compiled
assets. Native development still uses Reflex CLI port overrides independently.

Application tests block external socket connections. Only `127.0.0.1`, `::1` and Unix
sockets are allowed for owned test processes and asyncio's internal socketpair; Windows
asyncio cannot run with socket construction disabled altogether. Explicit regression tests
verify an external connection is rejected before any network operation.

## Start and Recover

For a local health and readiness check on either platform, run the owned harness:

```text
uv run --project code/tools --no-sync python code/tools/scripts/smoke.py
```

The harness exits after the checks. For an interactive session, use the
[isolated editor fixture](#published-browser-test-setup) and stop it with Ctrl+C.
Images publish runtime port 8000 and unified management port 3000, not development API port
8001; see [container verification](containers.md). Management images require an absolute
build-time `PUBLIC_API_URL` matching the browser-visible origin.

Both health endpoints are `/healthz` and `/readyz`; local readiness reports the business capability
flags false and configuration editing unavailable. Never treat a shell or probe acknowledgment as a real conversation.
Occupied ports must fail rather than silently selecting a different process. Stop only owned
processes; the smoke harness selects free ports and cleans children on failed startup.
Invalid `CALLER_MODE`, missing live configuration and missing/stale locks are errors, not
permission to fall back or resolve unreviewed dependencies. Reprepare an environment only
through its approved-feed locked commands. Recovery integration tests cover these outcomes.

The Spec Kit hooks are described in [spec workflow hooks](spec-workflow-hooks.md); the
development cycle and its harness are described in [process](process.md) and
[harness setup](setup.md). The Spec Kit scripts are bash scripts: on Windows, run them from Git
Bash, and install the Specify CLI version in `tooling/speckit/VERSION`.

## Failure Gate and Diagrams

Ubuntu GitHub CI uses the explicitly approved runner Chrome executable at
`/opt/google/chrome/chrome`, whose AppArmor profile permits normal sandbox operation.
The renderer validates and records its four-part version and fails if the binary/version is
unavailable. The runner image, not the application lock, supplies that CI-only browser version.
Windows GitHub CI also uses its explicitly approved fixed installed Chrome path. Before
rendering, existing Playwright launches it with `chromium_sandbox=True` to verify its actual
four-part version; absent or invalid results fail closed. The user approved a 30-second
Windows-only launch/version-probe limit after run 40595697117 exceeded the earlier 10 seconds.
Linux's version probe remains 10 seconds and each actual diagram render remains 300 seconds;
application build/request/test limits are unchanged. Local environments retain prepared
Playwright Chromium. No sandbox-disabling arguments, ACL/host AppArmor/sysctl changes,
elevation, browser installation or deprecated setuid installation are used.

Build failures report only fixed categories derived from the final bounded 64 KiB of owned
logs, never raw log text. The first diagnostic CI run identified Ubuntu's missing browser
sandbox; Windows remained unclassified. Tail-based classification retains errors after long
compiler progress output without increasing memory bounds or disclosing payloads. Missing
categories remain failed gates, not permission to retry indefinitely or weaken assertions.

The renderer prepares pinned Mermaid CLI 12.0.0 once and verifies its reported version before
rendering. Only that explicit preparation may resolve packages through the approved registry;
every diagram runs with npm `--offline`, so registry access cannot consume its render deadline.
On Windows the owned child starts `node.exe` with npm's adjacent `npx-cli.js` as a separate
argument instead of implicitly executing `npx.cmd` through a command interpreter. Both Node
and that script must exist; missing components fail without a batch fallback. Linux retains
its native `npx` launcher. Offline flags follow the complete executable/script prefix, and
installation paths containing spaces remain individual arguments. This removes the owned
batch-launch boundary but does not certify the historical stall's root cause.
Preparation and each render retain the existing 300-second child-process cap; the CI job cap,
30-second Windows/10-second Linux browser probes and application limits are unchanged.
Owned npm requests have a 30-second fetch timeout and zero retries, so default package-fetch
timeouts/backoff cannot silently consume that entire outer preparation budget.
Missing cached packages or a wrong CLI version fail rather than falling back online.

Fixed JSON events identify preparation and each diagram index starting/passing. Timeout errors
report only `diagram_renderer_timeout:launcher_or_package` or `mermaid_started`, based on a
bounded 16 KiB log tail; they expose neither raw npm/browser diagnostics nor registry URLs.
Both subprocess and psutil timeouts still clean owned processes. The intermittent hosted
timeout was not reproduced locally; removing package I/O from rendering is a verified launch-
path repair, not proof that npm caused every historical failure. Do not waive a remaining
failure or increase a budget on that assumption.

The owned editor compiler/server children explicitly set `PYTHONUTF8=1` and
`PYTHONIOENCODING=utf-8` to match their UTF-8 log files. A clean redirected Windows Python
child was observed using cp1252 and failing on a checkmark; a real-process regression now
verifies correct UTF-8 bytes without changing the user terminal or interpreter selection.
The subsequent full local management run still reports 379 passes/24 prerender setup errors;
this I/O repair is not claimed to fix the remaining framework preview timeout. SSR, dependency
versions, package manager, assertions and deadlines remain unchanged.

```text
uv run --project code/tools --locked python code/tools/scripts/verify_failure_gate.py
uv run --project code/tools --locked python code/tools/scripts/verify_docs.py
```

The first command proves baseline pass, deliberate assertion failure and restored pass in a
temporary test against the real runtime, without editing genuine tests. The second parses
Markdown/local links and actually renders every Mermaid block with Mermaid CLI 12.0.0
obtained through the approved npm registry. It reuses prepared Chromium without another
browser download and performs actual renders offline after version-checked preparation.
Rendered SVGs are ignored artifacts under `code/tools/test-results/diagrams`.
Both checks are wired into native CI. Earlier advisory findings were remediated, but workflow
wiring and local execution are not observed remote-CI evidence.

### Diagnose a slow or failed Mermaid validation

To see where time went, run the same full check with `MERMAID_DIAGNOSTICS=1`.
Only the exact value `1` adds diagnostics. Unset, empty or other values keep ordinary
output. Neither mode skips references, diagrams or SVG checks. Run separately from
the [editor suites](testing.md). On a prepared mirror workstation, use `--no-sync`
instead of `--locked` for the outer tools command.

```powershell
$env:MERMAID_DIAGNOSTICS = '1'
try {
    uv run --project code/tools --locked python code/tools/scripts/verify_docs.py
} finally {
    Remove-Item Env:MERMAID_DIAGNOSTICS
}
```

In Bash, prefix the command with `MERMAID_DIAGNOSTICS=1` to enable it for that
invocation only. If you exported it earlier, use `unset MERMAID_DIAGNOSTICS`.

```mermaid
flowchart TD
    A[Check all documents and references] --> B[Prepare renderer once via approved registry]
    B --> C[Launch next diagram offline]
    C --> D[Start fresh browser and render]
    D --> E[Check fresh SVG]
    E -->|More diagrams| C
    E -->|All passed| F[Full verification summary]
    A -->|Error| G[Fail with available context]
    B -->|Error| G
    C -->|Error| G
    D -->|Error| G
    E -->|Error| G
```

Read the JSON lines with `event: documentation_timing`. Start with `total` and
compare `documents`, `preparation` and `rendering` in milliseconds. The rendering
interval already includes each diagram's `launcher`, `browser_startup`, `render`
(export through process exit) and `svg` checks. Do not add these to the totals.
Startup uses the rendering browser's observed readiness, not the version probe.
`poll_ms` gives the polling interval. If a boundary was missed, `elapsed_ms: null`
and `outcome: unavailable` mean unknown, not zero or a failed render.

Only `documentation_verified` with a successful exit confirms the full run.
On failure, read the final `documentation_failed` category. When available,
`document` is repository-relative, `line` is the one-based opening fence line and
`diagram_index` is zero-based across the full run. Correct the indicated link,
heading or diagram; for preparation failures check the approved feed, pinned CLI
and prepared browser. For a timeout, inspect the last entered phase and stop any
competing editor suite before running the full check again. Don't raise the deadline,
enable network access during rendering or reuse an old SVG. Share the category and
location, not raw child logs, commands or diagram source.

If cleanup also fails, `category` keeps the original cause and `cleanup_failures`
lists the affected process or profile cleanup steps. A cleanup failure alone also
fails the run. Check that the validator's own processes have exited and released
their temporary files before continuing. Do not stop unrelated browser sessions.

## Mode and Tracing

Runtime settings use the `CALLER_` prefix and are immutable after startup. Local is the
default; `int` runs in live mode. SDK tracing
defaults off using `OPENAI_AGENTS_DISABLE_TRACING=1`, the SDK's disabled switch and an empty
processor list. Explicit `CALLER_AGENTS_SDK_TRACING_ENABLED=true` permits only the in-memory
metadata processor, which does not inspect or export SDK names, metadata or span payloads.
Changing that process-wide policy requires a restart. Content capture and external trace
destinations are rejected, independently of whether tracing is enabled.

`CALLER_REALTIME_TRACING_ENABLED=true` is currently rejected with
`realtime_tracing_destination_unsupported`: the locked SDK exposes provider-side tracing but
no approved metadata-only destination/content control. Realtime options explicitly retain
`tracing_disabled=true` and `tracing=null`. This is a fail-closed privacy restriction, not
qualification of provider tracing; a future supported facility requires separate review.

Management resolves its own frozen `CALLER_MODE`, `CALLER_TRACE_DESTINATION` and
`CALLER_TRACE_INCLUDE_CONTENT` settings. It has no agent SDK dependency or credential
discovery path. In live mode, both services refuse to start when a
required setting is missing or invalid, and never fall back to local adapters.

## CI and Evidence Boundary

The first published Windows job failed in `actions/setup-python`: Python 3.12.15 was not
available for that action's Windows 2022 cache/download source. CI now runs every helper via
`uv run --project code/tools --locked python`, using the existing SHA-pinned uv action and
the exact tools `.python-version` pin. No Python patch downgrade, shared environment or global
dependency install is substituted. This also ensures dependency-using scripts run in the tools
environment. The red-first workflow regression passes; a new remote run must establish actual
bootstrap and test success. The initial setup failure does not satisfy the deliberate T028
assertion gate or native second-platform acceptance.

Foundation CI runs native Ubuntu 24.04 checks in three parallel jobs. [Windows validation](testing.md#windows-validation)
runs only the preparation, the checks and the console tests without a browser on Windows Server
2022, nightly and on demand. All of these jobs use
read-only repository permissions and no publication, deployment, cloud identity or privileged
PR checkout. Executable helpers remain under `code/`.

Action references were resolved from the official repositories' latest releases on
2026-11-30 (feature 008); each `uses:` line carries its release as a comment:

| Action | Release | Pinned Commit |
|--------|---------|---------------|
| actions/checkout | v7.0.1 | 3d3c42e5aac5ba805825da76410c181273ba90b1 |
| actions/setup-python | v7.1.0 | 6d4fd22b20465ccc0f7354476588e8df7c9ca0e0 |
| astral-sh/setup-uv | v10.4.0 | 1db35dd8eee11c5894872e0b383ae6c406cf738d |
| actions/setup-node | v7.1.0 | 949feb2413d6458794dcd2491c4babbbce0c15c1 |
| oven-sh/setup-bun | v2.2.0 | 0c5077e51419868618aeaa5fe8019c62421857d6 |
| azure/login | v3.1.0 | a641126d1b8aa4d1fa005f4f92df94a3a4c4c906 |

Local locked preparation, static checks, 49 runtime tests, 30 management tests and 25 tooling
tests have passed on Windows. Management includes the actual responsive browser shell and
server-backed event connection. Workflow assertions are not a remote GitHub Actions result.
Actual Docker build/run and image browser checks now pass on Docker Desktop's Linux engine.
The disposable assertion gate passed locally with 0/1/0 exits and cleanup; its remote CI
evidence is pending. Two-platform host execution and complete foundation acceptance are
pending. Approved-feed fixes were installed on 2026-10-26: tools now locks virtualenv
21.14.11 and filelock 4.2.4 with security floors, and strict Python/frontend audits pass.
After the user restarted Docker, the complete T026 audit passes all three actual runtime/
build-stage images with zero HIGH/CRITICAL findings, following curl/libcurl >=8.23.0-r0 floors
for the management builder. Current non-root/offline image startup and browser shell checks
also pass at all three widths. The image-only browser profile excludes unrelated native editor
fixtures; full management discovery remains unchanged and its prior export failures are open.
See [local evidence](acceptance/foundation.md) and [security gates](security.md).
The earlier independent-work authorization did not waive this gate. Both actual-process recovery suites
pass, and both architecture Mermaid diagrams have been rendered and visually reviewed.
No live provider connection, configuration editor, cloud provisioning or production readiness is claimed.
