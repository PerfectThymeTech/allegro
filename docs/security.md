# Foundation Security Gates

## Feature 008 security review

Reviewed on 2026-11-30, after the feature 008 dependency upgrades (Python 3.15.2 for the
applications, Reflex 0.11.0, MCP SDK 2, `websockets` 17, mypy 2, Terraform 1.17.2, azurerm
5.15.0, azapi 2.14.0, current actions and image digests, Trivy 0.76.2). The versions kept below
the latest are listed in [library decisions](library-decisions.md#versions-kept-below-the-latest).

| Source | Result |
| --- | --- |
| Dependabot alerts | 0 open alerts. |
| Code scanning | No analysis is configured on the repository (the API returns "no analysis found"); there is nothing to triage. |
| Secret scanning | Disabled on the repository. The offline secret detection hook (`detect-secrets`, run by `ci.py check` on every commit and in CI) passed on all tracked and untracked files. No leaked secret was found, so nothing was revoked or rotated. |
| Project audits (`audit_dependencies.py`) | Passed with one approved exception: `dependency_audits_passed_with_exceptions`. pip-audit found 0 vulnerabilities in backend (77 packages), management (103) and tools (69). OSV found one finding in the 314 frontend packages: `minimatch` 10.2.6, GHSA-g3hv-75wg-m249 (Moderate). |
| Image scan (`audit_dependencies.py --images`, Trivy) | The first CI run of the branch failed it: the backend runtime image carried the Python base image's `pip` 26.2.2, whose vendored `urllib3` 2.7.0 (CVE-2026-97687, CVE-2026-97689), `msgpack` 1.1.2 (CVE-2026-114613, GHSA-6v7p-g79w-8964) and `setuptools` 70.3.0 record (CVE-2025-47273) are HIGH. The images install with uv and never use `pip`, so every scanned stage now uninstalls it. With `pip` removed, a local Trivy 0.76.2 scan of the base image reports 0 HIGH or CRITICAL findings. The workstation cannot build the full images (its containers cannot reach PyPI or npm), so the full gate runs in CI: with `pip` removed it passed on 2026-12-01 (PR run 46542644858 and `main` run 46544629438), with 0 HIGH or CRITICAL findings in the three images, and the published images were scanned again before publishing (run 46544629333). The Trivy configuration scan of the Terraform code passed in `verify_terraform.py check`. |

**Findings fixed**: the `pip` findings in the images, by removing `pip` (above). On 2026-12-01 OSV
published two HIGH advisories for `react-router` 8.4.0, the version Reflex 0.11.0 pins:
GHSA-2rq8-3rm6-2w8f (denial of service through route-manifest path expansion during server rendering) and
GHSA-qhgm-jj2j-75wj (prototype pollution in the vendored turbo-stream deserializer). The management frontend
now pins the four `react-router` packages to 8.5.2 (see
[library decisions](library-decisions.md#versions-pinned-above-reflex)); the frontend audit then finds only the
`minimatch` exception in 315 packages. The int management image deployed on 2026-12-01 still carries 8.4.0
until the next image is published and deployed. Apart from those and the `minimatch` finding, none were
open. Reflex 0.11.0 pins Vite 8.3.4, which has no known advisory, so the earlier Vite 8.3.3 override was
removed.

Later on 2026-12-01 OSV published two more frontend advisories. GHSA-37g9-w4hg-h9qr (HIGH) affects
`ws` 8.21.3, which `engine.io-client` pins with `~8.21.0`; the management frontend now overrides `ws` to
the fixed 8.23.0 (see [library decisions](library-decisions.md#versions-pinned-above-reflex)).
GHSA-c859-jr93-m5j4 (Moderate, `minimatch.escape()` output that matches more or less than its input)
affects `minimatch` 10.2.6 and is fixed only in 11.0.8, which `@react-router/fs-routes` cannot use; it
is the second exception below. The frontend audit then finds only the two `minimatch` exceptions in
315 packages, and the Python audits find 0 vulnerabilities.

On 2026-12-02 the image scan of the `main` build failed (Publish Images run 46858176888): the pinned
Python 3.15.2 Alpine 3.24 base ships `busybox`, `busybox-binsh` and `ssl_client` 1.37.0-r31, which have
CVE-2026-140044 (HIGH, fixed in 1.37.0-r32). Docker Hub has not rebuilt the base, so every scanned Python
stage now upgrades the three packages to 1.37.0-r32, as it already does for `krb5-libs`. A local Trivy 0.76.2
scan of the base with those upgrades and without `pip` reports 0 HIGH or CRITICAL findings.

On 2026-12-09 the image scan failed again (Foundation CI run 48336231778): the same base ships `sqlite-libs`
3.53.4-r0, which has CVE-2026-119373, CVE-2026-119374 and CVE-2026-119379 (HIGH, fixed in 3.54.1-r0). Every
scanned Python stage now upgrades `sqlite-libs` to 3.54.1-r0. Remove that upgrade only after verifying that
a newly pinned base already contains `sqlite-libs` 3.54.1-r0 or later. A local Trivy 0.76.2 scan of the
runtime image, the management image and the management `build` target reports 0 HIGH or CRITICAL findings,
with no new exception.

On 2026-12-30 two HIGH advisories for `ws` 8 below 8.23.2 were published: GHSA-rx28-c24h-x234 (memory
exhaustion) and GHSA-w7p6-25gg-jppr (a crash while parsing frames). The override of the management
frontend goes from 8.23.0 to 8.23.4. The browser bundle doesn't contain `ws`; it is used only while the
frontend is built (see [library decisions](library-decisions.md#versions-pinned-above-reflex)).

**Exceptions**: two, both on `minimatch` 10.2.6. GHSA-g3hv-75wg-m249 (Moderate) stays because
`@react-router/fs-routes` 8.4.0 to 8.5.2, required by Reflex 0.11.0, still needs `^10.2.5`,
and the fixed 11.0.1 drops the `makeRe` export it imports. GHSA-c859-jr93-m5j4 (Moderate) has the same
blocker. Since #616 both are only reported and need no exception, see
[Approved Mirror-Gap Exceptions](#approved-mirror-gap-exceptions).
No critical or high finding exists, so no critical or high exception was needed.

**Open**: nothing. The int images `sha-45970809…` (Publish Images run 46871951991, scanned before publishing),
with `ws` 8.23.0 and BusyBox 1.37.0-r32, were deployed on 2026-12-03 (Terraform App Environment run
47001841219); the environment check passed.

## Feature 002 Current Advisory Blocker

On 2026-11-02 the current hashed Python advisory checks found no known vulnerabilities in
all three locked environments. The resolved frontend check **failed** for `minimatch` 10.2.6,
[GHSA-g3hv-75wg-m249](https://osv.dev/vulnerability/GHSA-g3hv-75wg-m249), alias
`CVE-2026-118764`. The reviewed advisory classifies it Moderate: attacker-controlled glob
patterns at optimization level >=2 can amplify preprocessing CPU/memory consumption.
It identifies 11.0.1 as fixed. Build-route tooling supplies the transitive 10.x dependency;
this feature introduces no user-authored glob API, but that is not an exploitability or
accepted-mitigation claim and does not waive the strict advisory gate.

The approved local registry's metadata did not contain 11.0.1; its version-specific endpoint
returned 404. One canonical public-registry check also failed with normal verified TLS.
No alternate unapproved feed, TLS bypass, fabricated artifact/integrity, advisory ignore,
cross-major override or package-pin change was applied. A security-only persisted Reflex
override is supported by the framework, but it requires an available verified fixed artifact
and actual router/build/browser compatibility checks before it can be accepted.

**T100 remains blocked** until the fixed artifact is available through an approved trusted
source (or a maintainer separately approves a constitutionally valid mitigation), followed
by exact targeted lock resolution, full compatibility checks and a clean advisory rerun.
That was the disposition before the owner's 2026-11-03 instruction below. Earlier clean
counts are historical and must not be copied as current frontend advisory evidence.

### Approved Mirror-Gap Exceptions

The dependency check blocks on findings rated HIGH or CRITICAL and on findings without a known rating,
and only reports LOW and MODERATE ones, so there are no exceptions anymore.

## Historical Feature 001 Security Evidence

Local startup constructs no live identity, Cosmos, phone, model or business-tool clients.
Live mode is unavailable rather than falling back to local adapters (feature 004 later added a reviewed live mode, see [Application live mode](runbooks/application-live-mode.md)). Both applications reject
sensitive telemetry attributes and content capture; SDK tracing is off by default. Its explicit
opt-in emits only fixed-operation in-memory metadata. Provider realtime tracing is rejected
until approved metadata-only controls exist. No production privacy/legal approval is implied.

## Dependency Audits

```text
uv run --project code/tools --locked python code/tools/scripts/audit_dependencies.py
uv run --project code/tools --locked python code/tools/scripts/audit_dependencies.py --images
```

On 2026-10-26 the approved Microsoft Python proxy supplies the previously unavailable fix.
The baseline strict audit found **13 findings in two development packages**: seven affecting
`virtualenv` 21.14.7 (including `CVE-2026-113722`, fixed at 21.14.9) and six affecting `filelock`
4.2.0 (fixed at 4.2.1). The tools manifest now retains security floors `virtualenv>=21.14.9`
and `filelock>=4.2.1`; targeted approved-feed resolution changed only those lock entries to
**virtualenv 21.14.11** and **filelock 4.2.4**. Application locks are unchanged. No alternate
feed, TLS bypass, advisory ignore, mitigation or vulnerability exception was used.

The subsequent actual strict hashed audits pass with **69 backend**, **92 management** and
**59 tools** Python packages and **294 frontend coordinates**, all reporting zero known
findings. This is current advisory evidence, not a guarantee that no vulnerability exists.
The existing audit's static/type/offline-secret/Terraform checks and all **97 then-existing
tooling tests** also passed after installing the two locked patches. Two added offline
regressions verify that the floors exclude vulnerable versions, accept the reported fixes,
cover the selected lock versions and retain the approved registry.
After the user restarted Docker, the engine reports Linux-container mode. The first full image
retry found HIGH `CVE-2026-92392` in actual management build-stage `curl` and `libcurl` 8.22.0-r0,
with 8.23.0-r0 reported fixed. The build now requires both APK packages `>=8.23.0-r0`; digest-
pinned bases, Python/npm feeds, TLS and scanner policy are unchanged. A red-first regression
guards those requirements. The complete unchanged `--images` gate then passes: all **three
actual runtime/build-stage images** have **zero HIGH/CRITICAL findings**, alongside the clean
Python/frontend audits. No ignored/unfixed finding or alternative scanner result is substituted.

**T026 is locally complete.** The final complete tooling suite passes **103 cases**, including
security-floor and image-browser ownership regressions. Real image smoke also passes non-root/
offline startup, health/readiness and Chromium shell/event checks at **360/768/1440** widths.
Owned image/container/cache artifacts are cleaned. This does not complete foundation, native
Linux host/remote CI, native editor-export, media, live-environment or release acceptance.

The initial extra image smoke attempt timed out because its browser-directory selector also
invoked native editor-export fixtures unrelated to the foundation image. The image profile now
selects the unchanged `test_shell.py` assertions against the published container URL and cleans
its owned subprocess tree on success, failure and timeout. The timeout remains 180 seconds.
Full management discovery still runs all editor tests and its earlier failure gate remains open;
the passing image shell is not a claim that native editor export was fixed.

```mermaid
flowchart TD
	Locked[Independent approved-feed locks] --> Checks[Static, type, secret checks and tooling tests]
	Checks --> Python[Hashed Python advisory audits]
	Locked --> Frontend[Resolved frontend advisory queries]
	Python --> NonImage[Current non-image gates pass]
	Frontend --> NonImage
	Images[Current runtime and build-stage images] --> Trivy[Three images, zero HIGH or CRITICAL findings]
	Trivy --> Passed[T026 advisory gate passes]
	NonImage --> Passed
	Passed --> Open[Other regression, platform and live release gates remain open]
```

The earlier independent-work authorization was not a waiver. T026 closure uses current executed
image evidence, not the older Scout snapshot. CI still runs strict audits after functional, failure-gate
and documentation checks. Failed Python audits print only public package/version/advisory/fix
identifiers before temporary reports are deleted; no candidate secrets are retained.

The helper first runs locked static/type checks and metadata-only offline secret detection.
It exports hashed exact Python requirements from each independent lock, excluding only the
local project itself, and runs strict pip-audit without dependency resolution. Missing package
advisories or failed collection are not clean results. Temporary requirements/reports are
deleted, and no secret candidate values are written into reports.

The Bun lock is parsed as JSON5. Resolved coordinates, not requested version ranges, are queried
against the public OSV npm advisory API. Every batch must return a complete response. HTTP,
schema, unknown-coordinate and advisory failures fail the gate. Findings expose only public
package/version/advisory identifiers. This does not change the approved package registries.

Image mode builds both real runtime images and management's real frontend build stage. An
official digest-pinned Trivy 0.76.2 container scans their OS/Python/npm contents with current
advisory data, without ignoring unfixed vulnerabilities or suppressing base findings. High or
critical findings block acceptance. The scanner uses the local Docker API socket and an owned
temporary cache volume; this is a trusted CI tooling operation, not an application privilege.
Owned audit image tags/cache are removed. A failed database fetch is failure, not zero findings.
The portable pinned Trivy path has now completed the current three-image gate. Historical
runtime/build-stage scans below used Docker Scout; they were not substituted for this result.

## Feed Publication Update: 2026-10-27

The user requires private mirror URLs to remain local-only. Shared config and build defaults
are now public; Python artifact relocation verifies public filenames/SHA-256/sizes, and Bun
retains registry-relative integrity-pinned coordinates. Private settings/backups are ignored.
The always-on publication guard checks worktree/index/local history without printing matching
URLs. A local compile regenerated private lock URLs and was correctly blocked until relocation.
The previous image/advisory passes above do not certify these changed Docker inputs: fresh
public download/build/scanner evidence remains pending. TLS failures are not bypassed. Full
management again has 24 root-prerender errors, so merge/release remains blocked despite the
passing source/private-URL guard and tools tests. Draft source review is separately authorized.

## Package origin recovery

**Stop publication.** A clean tip or a revert does not remove an origin from earlier
commits. Pause pushes, agent checkpoints, merges and releases for the affected branch.
Notify the maintainer and coordinate with everyone using the branch. Share only the
fixed diagnostic and commit IDs, never matching lines, local settings or raw logs.
If only the index is affected, correct and re-stage the file and repeat the
[commit check](development-setup.md#install-publication-hooks); no history repair is needed.

**If the only clue is `publication_history_contains_private_origin see
docs/security.md#package-origin-recovery`**, do not assume the current branch introduced
it. Use a restricted, complete checkout of the failing snapshot with all branches
and tags. Include the exact detached candidate SHA if applicable. Keep the output of
`git for-each-ref --format='%(objectname) %(refname)'` and `git rev-parse --verify HEAD`
private. Reconcile this inventory with the advertised remote heads and tags and the
tested SHA. Stop on missing objects, shallow history or ref drift. Do not print patches,
matching lines, configuration or raw ref names in CI.

For each distinct object ID (including HEAD), set `tip` to that full hex ID in Bash
or Git Bash. From the checkout root run this read-only probe with the reviewed guard
and Python 3.14.10. The zero destination asks for the entire ancestry, including
side parents; it does **not** contact a remote or move a ref.

```bash
printf 'HEAD %s refs/heads/recovery-probe %0*d\n' "$tip" "${#tip}" 0 |
  python -I -S code/tools/scripts/check_publication.py outbound
```

Exit 0 clears only that tip. On the fixed history failure, map the tip back to **all**
matching refs in the inventory and record the reported introducing SHA. The probe
peels annotated tags to commits and reports the first introduction per tip. Repeat
for every tip. Stop for maintainer investigation on any other failure, a non-commit
tag, no matching tip, or a discrepancy with the original scan. Keep affected tags
and detached merges frozen; identify their owning branches and never move the tags.
Use the recorded PR base if its probe passes. If that base is affected or there is
no PR, inspect `git rev-list --parents -n 1 INTRODUCING_SHA` (IDs only) and probe the
parent before proposing it as a clean `BASE`. A root, multiple parents, another
match or an uncertain boundary requires an explicit maintainer baseline decision.

For published commits, the maintainer leads these steps. Substitute the actual branch
and full IDs for `BRANCH`, `BASE`, `OLD` and `NEW` below.

1. **Freeze the evidence.** Read `git ls-remote --exit-code origin refs/heads/BRANCH`
   from the source repository. Record its single exact head `OLD`, the PR, base SHA
   `BASE` and introducing SHA in a restricted incident record outside the checkout.
   With complete history, record `git rev-parse "OLD^{tree}"` and every SHA from
   `git rev-list --reverse BASE..OLD`, including side parents and reverts. Preserve
   earlier published heads and IDs from PR, CI and release records too. Stop if the
   head differs from the PR or any required object is missing.
2. **Prepare a separate replacement.** With maintainer approval, start at a verified
   clean base in an isolated workspace. Recreate only the reviewed changes in new
   commits, excluding the introduction and its compensating revert. Keep the original
   refs intact. If the recorded final tree still contains the origin, stop and agree
   on a corrected baseline with the maintainer before proceeding.
3. **Compare trees and recheck the head.** Record the replacement SHA `NEW` and
   compare `git rev-parse "NEW^{tree}"` with the recorded tree ID. They must match
   exactly, including modes and unrelated files. Repeat the remote head lookup.
   Stop on a missing ref, a different SHA (even with the same tree) or any tree
   mismatch. Reconcile changes with contributors and repeat from a new snapshot.
4. **Verify from scratch.** In an empty directory, use `git init`, then
   `git fetch --no-tags REPLACEMENT_PATH NEW` from the local replacement repository
   and `git checkout --detach NEW`. Confirm `git rev-parse HEAD` and its tree against
   the record. With the [prepared tools](development-setup.md#locked-python-preparation),
   run both checks below. A missing object, shallow history or nonzero exit blocks
   handoff. Keep the old SHA inventory alongside the replacement IDs and results.

   ```text
   uv run --project code/tools --no-sync python code/tools/scripts/check_publication.py index
   uv run --project code/tools --no-sync python code/tools/scripts/check_publication.py check --require-complete
   ```

5. **Hand off, do not publish automatically.** Reconfirm `OLD` immediately before
   any maintainer action. Prefer a new reviewed branch. No blanket allowlisting,
   automatic history rewrite or force push is part of this procedure. Any exceptional
   rewrite or force push is a separate, manual, explicitly maintainer-approved decision.
   Require fresh push and candidate checks on the replacement and review the separate
   repository-wide result. A clean replacement does not clear other published refs.

To rehearse without touching any published ref, run the following from the repository
root. The test uses only disposable local repositories, including its simulated remote.

```text
uv run --project code/tools --no-sync python -m pytest -q code/tools/tests/test_publication.py -k package_origin_recovery
```

## CI Browser Sandbox Boundary

The user explicitly approved selecting installed Google Chrome only for native Ubuntu GitHub
diagram rendering after the prepared browser failed with `browser_sandbox_unavailable` in
run 40491123126 on 381e38d. The fixed runner path and reported version are validated; absence
fails closed, without falling back or disabling the sandbox. The user subsequently approved
the same CI-only installed-browser policy on Windows after its app/assertion gates passed
but prepared-browser Mermaid still failed. Windows uses the fixed installed Chrome path and
the existing Playwright dependency to verify a real launch with `chromium_sandbox=True` and
record its version. Missing/invalid versions fail closed. Local rendering retains prepared
Chromium. No host sandbox policy, ACL, sysctl, sudo or setuid permissions are changed.
After the Windows probe exceeded 10 seconds in run 40595697117, the user explicitly approved
a bounded 30-second startup/version probe on Windows CI only. Linux retains 10 seconds;
the 300-second render bound and all application/test limits are unchanged. This approval
does not disable a sandbox, skip a check or declare an unobserved render successful.
Puppeteer's [Ubuntu AppArmor guidance](https://pptr.dev/troubleshooting) documents this boundary;
its mostly obsolete setuid workaround is not adopted. The CI-only browser is runner-provided,
not an application dependency pin. Future observed CI results must prove the selected path
works; approval alone does not count as a successful render or qualify Windows editor builds.

## Temporary Synthetic Compiler Diagnostic

The user explicitly approved retaining only the failed synthetic Windows editor compiler
log as a GitHub Actions artifact for **one day** to diagnose the hosted-runner failure.
The collector requires GitHub Actions/Windows, a regular file no larger than 256 KiB and
the failed-production-build marker. Offline secret detection and private-origin checks must
pass before the fixed single output file is created; failed scans prevent upload. No fixture
JSON, keys, environment dump, screenshots, runtime logs or real caller data are collected.
Workflow repository permissions remain read-only, with an official full-SHA Node-24 upload
action, one exact nonhidden path and failure-only successful-collector conditions.

Artifacts are readable to people with repository access, not an unrestricted public log
channel. This approval is limited to this credential-free synthetic build diagnostic and
does not authorize conversation-content collection or general debug logging. The temporary
upload steps must be removed after the failure is diagnosed; retention expiry is not evidence
that arbitrary data may be uploaded. Production/logging privacy requirements remain unchanged.

After the approved log identified the Windows short-path mismatch, both temporary upload
steps were removed from the workflow and remote artifact 12749685420 was deleted early.
The compiler copy remains ignored locally; no default compiler-log upload remains enabled.
The canonical-path repair and no-upload regression do not relax any production boundary.

## First Internal Test Environment (`int`)

The deployed environment is described in [Environments](environments.md) and its identities, roles and network in
[Platform security](runbooks/platform-security.md). This section records the threats, the controls and the
approvals behind them.

### Threats and controls

| Threat | Control |
|--------|---------|
| The environment is reachable by anyone | The allow-list is required when public access is on. `int` sets the explicit open range `0.0.0.0/0` so GitHub-hosted runners, whose addresses change, can reach it; validation reports a warning. With an open range, **sign-in, roles and permits are the only access control**: the health endpoints and the sign-in page are reachable by anyone, and every data endpoint needs sign-in plus a role, or a signed permit. Health endpoints carry no conversation or dependency detail. See [Public access](runbooks/public-access.md) |
| Open tenant sign-in | Anyone in the tenant can reach the sign-in. Editing and testing need the editor or tester role, which the identity script assigns to the configured group only |
| Another site shows the console in a frame and tricks a signed-in person into clicking | Every HTTP response of the management app forbids it with `Content-Security-Policy: frame-ancestors 'none'` and `X-Frame-Options: DENY`, also files, errors, redirects and the refusal before the app has started. `management_app/frame_protection.py` wraps the whole app, so no route can forget it. A policy that a response has already stays beside it. This isn't a complete content security policy |
| An image in an agent's reply makes a tester's browser call a foreign address | The page builds no image element. The server turns an image into a link with its description, or with its address if there is none, so the browser loads nothing until the person opens it. Only `https:` addresses can be opened, in a new tab without a referrer. A person who opens the link still tells that address about the visit |
| Sign-in secret or permit private key exposed | Written to the vault through the management API, never printed or logged, read only by the management app through its identity, held in the protected remote state and never in files or logs. The sign-in secret is valid for at most 90 days |
| State storage on a public endpoint | Identity-only access, shared keys off, anonymous access off, versioning, soft delete, a delete lock, and writer roles scoped to two containers |
| Public images leak code or secrets | The Trivy scan for secrets and HIGH or CRITICAL vulnerabilities blocks publishing; tags are immutable. Publishing exposes the application code, which the owner accepts |
| Deployment identity abused | OIDC federation limited to this repository's protected environment, a review before plan and apply, and least-privilege roles. The rule asks for another person, and while one person maintains the repository, that person starts the run and approves it as administrator (reviews by other people: [#297](https://github.com/PerfectThymeTech/allegro/issues/297)) |
| The deployment identity holds the tester role | A compromised pipeline identity could use the test console and model sessions. Controls: protected environments, an OIDC subject limited to this repository, the runtime's admission limit on live sessions, and no directory write permission (it holds only the read permission `Application.Read.All`) |
| Model sessions abused | Allow-list, sign-in, the test-role check and the admission limit |
| An application token with the tester role | The management app accepts an app-only token (`idtyp=app`, no scope, audience the management registration, tenant, issuer and `ver` checked, the tester role held) only on `GET /v2/configuration` and the console ticket and socket. It never reaches publishing, capability admission or the security blocks (reading, setting and lifting), which stay editor-only. The permit binds a digest of the bearer token, a socket needs the same token and a cookie next to a token is refused. Decision S-14 (the owner chose a narrow tester path); tests in `code/management/tests/integration/test_live_tester_access.py` |
| A tester's browser learns more than the live revision | The Console v2 Overview shows testers which revision is live, but `GET /v2/configuration` stays closed to their browsers. The server reads the configuration in process, checks the session and its role before and after every read, and returns to testers only the revision number and whether a community is enabled. For editors it also reads which live communities callers can't reach. An editor's page gets a summary of their own draft and the number of colleagues' drafts, never whose they are or what they contain. The reader exists only in the v2 shell, which is off by default; tests in `code/management/tests/unit/test_overview_state.py` |
| A browser learns who is talking to the service from **Live now** | The server checks the editor or tester role on every read and returns only counts, the time of the last update and at most three rows with channel, agent name, community name and start time. Testers therefore see the published names of agents and communities in use, and nothing else from the configuration. Identifiers never leave `state/live_now.py`. All browsers share one runtime read per five seconds. The reader exists only in the v2 shell; v2 is on in `int` since 2026-12-28, for tests of the maintainer with made-up data, while the independent security review of this access is still open ([#297](https://github.com/PerfectThymeTech/allegro/issues/297)); tests in `code/management/tests/unit/test_live_now.py` |
| A user learns how much the service is used | The Console v2 Overview shows editors and testers how many conversations took place, when and by which channel, what share was resolved, what share each published community received, and how long callers waited for an answer (p50, p95, p99 and the change of p95). The server checks the session and its role on every read, also when it answers from a result it kept for 60 seconds, and accepts only three fixed ranges. Finished texts, lines, the numbers for each channel and the shares of communities leave it, never content, identifiers, the counts for each community and outcome, the number of voice turns or the name of a removed community, and the log holds no count or name. For the shares the server looks up the published names and checks the role again before it shows them. Both services exist only in the v2 shell; tests in `code/management/tests/unit/test_overview_kpis.py`, `test_overview_traffic.py` and `test_audible_latency.py` |
| A tester learns more than intended from past conversations | The Console v2 Conversations page newly shows testers when conversations took place, their channel, length and outcome, how long callers waited for an answer in each, and the names of agents, communities and published tools with the revision numbers. For the selected conversation they also see its id, its p50 and p95, and each handover, tool call, interruption and failed turn with its time, name and result. Prompts, settings, conversation content and callers stay closed to them. The server checks the session and its role on every read, for the rows and the selected conversation again right before they are sent, and never sends tool arguments or results, or caller data. Only an editor gets content: the [short summary](management-frontend.md#conversations), if summaries are on. The only id it sends is that of the selected conversation, after the role checks of that read. The page exists only in the v2 shell, which is on only in `int` since 2026-12-28, for tests of the maintainer with made-up data. The independent security review is still open and must finish before other people get access ([#297](https://github.com/PerfectThymeTech/allegro/issues/297)); tests in `code/management/tests/unit/test_conversations_state.py` |
| Conversation metadata leaves the console in a file | On the Console v2 Conversations page an editor can download up to 1,000 matching conversations, at most 10 MB, as JSON Lines. The file holds the [closed record](conversation-endpoints.md#record-fields-and-compatibility) as the runtime returns it, with the names of agents and communities, never the words of a conversation, tool arguments or results, or who called: the record has no field for them, and an answer with an unknown field gives no file. If summaries are on, it also holds the [short summary](management-frontend.md#conversations) of each conversation that has one. A model wrote it from what was said; only numbers, e-mail addresses and links are removed for certain, so it can contain a name. It also holds what the page doesn't show: the origin, the end reason, the codes of failed turns, the action names of tools, and the ids of agents, communities, tools and revisions. The id of a text conversation is also the id of its stored transcript; an editor can't open the transcript with it. The server checks the editor role at the start, after every page and right before it sends the file. Before that it stores the audit record `conversations.export` with the editor, the time, the names of the filters used and the count, never their values. If that fails, nothing is sent. A record without a file is possible, a file without a record is not. The audit record stays as long as `configuration_audit_ttl` of the environment says. Paging through the list by hand writes no audit record. The log holds only outcome, duration and count. Each server runs one export at a time for at most 60 seconds, and keeps no copy; both limits cover reading and recording, not sending. Once saved, the file is outside the service's control and its retention: treat it as sensitive and delete it when it is no longer needed. The export exists only in the v2 shell and gives nothing while conversation records are off. An independent review agent that had no part in the design or the code [reviewed security and privacy](https://github.com/PerfectThymeTech/allegro/issues/287#issuecomment-8158947566): one person may use the export in `int` with made-up data. The review by another person is still open and is due before other people or real callers use an environment with records ([#287](https://github.com/PerfectThymeTech/allegro/issues/287)); tests in `code/management/tests/unit/test_conversation_export.py` |
| A prepared file brings foreign addresses, secrets or harmful settings into the configuration | The [import of a version](version-file.md) treats the file as input from outside: editor role, fixed limits, a closed format and the secret check before anything is shown. Addresses and sign-ins come only from this environment, with one exception: a server from the console brings its public address, if this environment allows such servers. Its address has to pass the same check as one that an editor enters, nothing is contacted, and the editor who imports is recorded as the one who allowed its tools, except those that live already has unchanged. A tool or server that isn't approved here is left out, and the rest passes the checks of a publish. The result is only the editor's own draft with every change listed. The texts of a prompt are not judged, so the editor reads the changes before a publish. The [diagram](configuration-guide.md#move-a-version-to-another-environment) shows every check and refusal. A review agent rated security and privacy as acceptable for `int` with one person and made-up data. What is due before other people or environments use it is in [#297](https://github.com/PerfectThymeTech/allegro/issues/297). Tests in `code/management/tests/contract/test_version_transfer.py` and `code/management/tests/unit/test_version_file.py` |
| A deployment's public job summary reveals a value from the plan | The summary has only numbers, addresses, first-level names of changed settings and fixed text. The script never writes a value, the name of an output or a name from inside a setting, whether Terraform marks it as sensitive or not. Everyone can see which objects a deployment changes, which the owner accepts. The plan itself stays private. See [What the job summary shows](runbooks/terraform-delivery.md#what-the-job-summary-shows); tests in `code/tools/tests/test_terraform_delivery.py` |
| Configuration drift or a manual change | `expect_no_changes` plans fail on any difference, and the environment check compares services and settings with the configuration |

### The two approved secret exceptions

The project rule is no secret where a federated credential or managed identity can do the job. Two exceptions are
approved by the owner:

| Secret | Why it is needed | Validity and renewal | Where it lives |
|--------|------------------|----------------------|----------------|
| Management sign-in client secret | The management app signs users in as a confidential client, which cannot use a federated credential | At most 90 days; renew as described in [Environment bring-up](runbooks/environment-bring-up.md) | The vault, read only by the management app; the protected GitHub environment secret `MANAGEMENT_SIGNIN_SECRET` and the remote state during a deployment |
| Permit private key | The management app signs start permits that the runtime verifies | No fixed expiry; rotate with an overlap as described in the bring-up runbook | The vault, read only by the management app, and the remote state |

### Remote state sensitivity

The remote state and saved plans hold both secrets. The state account is identity-only, so whoever holds a blob
data role holds the secrets: grant roles for a reason and a period, never copy a blob into a ticket or a log, and
rotate both secrets after any suspected exposure ([Terraform state](runbooks/terraform-state.md)).

### Approvals and ratifications

| Item | Status |
|------|--------|
| Principle I (Azure first): GitHub's container registry as the image source | The owner approved the exception for public, scanned images. The written assessment is this section and [Image publishing](runbooks/image-publishing.md): no registry resource is deployed, the images hold no secret or environment value, and a pull needs no credential. Recording the owner's approval for making the packages public in the [acceptance record](acceptance/int-environment.md) is part of the first publication |
| Principle VIII (Terraform infrastructure as code): the identity script administers directory objects | Ratified in constitution v2.2.0, which allows reviewed, idempotent, previewable and tested scripts for administrative tasks outside Terraform. Rationale: a deployment identity must not hold directory write permissions, so a short script run by a directory administrator creates the registration, the roles and the runtime identity. Recording the maintainers' approval of that amendment is part of merging it |
| Public exposure of `int` with an open range | Accepted by the owner for `int` only, with the limits above |

## Conversation and Configuration Trust Boundaries

Clients, model output, remote tool/MCP discovery, submitted configuration and dependency
responses are untrusted. One organization `default` is not a tenant-management feature;
communities are routing and permission boundaries, not information boundaries: since feature 007
every agent of a conversation sees its whole history (see
[Shared Conversation History](#shared-conversation-history)), and none is independent customer
isolation.
Management owns configuration/current permission/audit data; runtime owns the admission authority,
text history, conversation records and model last calls and never reads management's private container. Actual Azure permissions
are additive and require effective negative-access review, not merely allowed-role definitions.

Models cannot authorize tools, choose endpoints/credentials, grant operator identity or mutate
configuration. Every attempt intersects pinned grants, current authority and independent
public/read-only review. Remote annotations do not confer permission. Runtime service,
manager/browser and internal operator identities have distinct audience/role/session controls;
test headers and typed grants exist only in explicit local fixtures/ports, never default auth.

Both conversation endpoints are mounted only by the reviewed composition, with the workload
credential and signed permit verified before any resource is touched, one active test per manager,
bounded frames and audio, and fresh output generations. Provider identity and distributed
authority still need actual qualification; no telephony or provider scenario exists.
Local cleanup purges owned context even on cancellation/error; it does not prove secure erasure
of immutable/external copies, provider retention, dumps or backups. TTL is safe metadata policy,
not permission to persist prohibited conversation content. Runtime audit rejects free text,
unknown fields and invalid model-copy values before any owned persistence call.

SDK tracing is off by default. Existing explicit metadata-only opt-in is separate from required
application traces and rejects content/destination combinations that cannot meet privacy rules;
provider realtime tracing remains unavailable. Trace context excludes baggage, arbitrary labels
and raw exceptions. No recording/transcript/prompt/tool payload dump, SDK session store, durable
voice history, unreviewed exporter, public/key fallback, redirect or alternate feed is a repair
path. The only durable conversation content is stored text history and the explicitly
requested test audio described below.

Before production use, accountable owners must approve applicable caller disclosure/consent,
jurisdiction/residency, retention/deletion/backups, provider/model handling, secret-reference
registry, network/identity grants, test data and on-call access. No legal jurisdiction or
compliance certification is claimed. Release threat review must also cover trusted tooling's
Docker socket, delegated plan/publisher authority, immutable artifact binding, uncertain effects
and persistent independent-removal guards. Read [release gates](acceptance/release-gates.md),
[conversation endpoints](conversation-endpoints.md) and [capacity](capacity.md).

### Limits for sign-ins

The console keeps sign-ins in memory. Its limits are set so that one person can't lock out the others:

- **Unfinished sign-ins:** at most 10,000, each for 300 seconds and for one use. When the list is
  full, a new one drops the oldest, whose owner gets back to the sign-in page. Nobody is refused
  because the list is full. There is no limit by address, because the app can't tell a real address
  from one that a client writes itself. An unfinished sign-in keeps only the data of its flow.
- **Requests to the sign-in service:** at most 100 starts wait at the same time, and at most four
  calls run. More are refused, and the person can try again.
- **Finished sign-ins:** at most 20 for one account and 1,000 in total. Another sign-in ends the
  one that the same account finished first, even if it is still in use. Only an account below its
  limit is refused when the total is reached. The event `auth.sign_in` then has the reason
  `capacity`.

### Limits for open pages

A page is a browser tab with its own client token. `ReflexEventGuard` in `reflex_security.py`
remembers which account a page belongs to:

- **One account:** at most 100 connections at the same time and 500 remembered pages. At a limit,
  this account can't open another page. Its open pages keep working, and so do all others.
- **All accounts together:** at most 2,000 connections and 5,000 remembered pages.
- **Ownership:** another account can't use the token of a remembered page.
- **Forgetting:** a page is forgotten when it has no connection, its last use is longer ago than
  Reflex keeps a state (`redis_token_expiration`), and Reflex no longer has its state. This is
  checked when the next page connects. If the app can't see the states of Reflex, it forgets
  nothing, because whoever connects with such a token would get the other person's state.

### Malformed socket events

Reflex writes an event that it can't run to the log together with its values, which can be
someone's text. So `SecureEventNamespace` in `reflex_security.py` checks every event of the
management application first. It looks the name up in Reflex's own registry, converts the
values as Reflex would (text from a number field becomes a number) and compares them with the
types of the handler. An unknown name, an extra or missing value or a wrong type is refused,
and so is one of Reflex's own events that names a field or state that doesn't exist. The app then
logs only [`reflex_event_refused`](runbooks/monitoring.md#frontend-and-status-events), without
the event's name or values. If the first event of a new connection is refused, only this event is
dropped, so that Reflex can still tell a page from before an update to reload. There is no list of
events to maintain.

### Errors from the browser

When a page fails, the browser reports the error to the app with a message and a stack trace.
Anyone who can open a socket can put any text there, also line breaks that look like further log
entries. Reflex would log that text. The handler in `create_app` ignores it and logs only
[`browser_error_reported`](runbooks/monitoring.md#frontend-and-status-events). So the log says that
a page failed, but not why: reproduce the error and read the browser's own console.

### Personal draft isolation

The [private draft contract](../specs/129-per-user-drafts/contracts/drafts.md)
applies to the disposable test host and to a live console with
[`CALLER_DRAFT_STORAGE`](configuration-guide.md#draft-storage), which is on in `int`. Its reviews
by another person are still due
([#297](https://github.com/PerfectThymeTech/allegro/issues/297)). The contract binds
environment, tenant and actor on the server. Every request and socket event for a draft requires a
current authorized editor session; writes also require same-origin and CSRF checks. In a live console,
testers use their pages as without drafts and get nothing from one. Role loss
revokes access without deleting work: at once in the test host, and in the live
console when the sign-in ends, as for all its other rights. Draft revocation is local to
the environment whose authority denied the owner: it ends the owner's current
sessions and sockets there, and a later regrant requires a fresh session, but
it leaves the owner's sessions for other environments intact. Sign-out and
actor-wide revocation stay global.

Every editor can read every open draft in its environment and
tenant, including unpublished prompts, and sees the author's sign-in name
([decision](../specs/154-release-draft-review/spec.md#replaced-rules)). Testers,
the runtime and anyone without an editor session cannot. The name is stored
with the draft and deleted with it; it never enters receipts, audit records or
logs. A published revision keeps the name of the person who published it, in the
same way with and without a draft
([decision](../specs/652-draft-publish-author/spec.md)). In a revision, only editors
can read the name in the console, and an operator with a grant on the database can read
it there. It can't be removed later, because a revision never changes, and later
revisions repeat it for each agent that they don't change. *Notifications* shows
the name to testers too, for 30 days. The call service never gets it.

Where drafts are on, every editor can export a published version as
[one file](version-file.md). It holds the complete content: prompts, settings, tools and
servers. It never holds secrets, the names of approved addresses and sign-ins (only short
fingerprints that somebody who guesses a name can confirm), names of people, callers or
conversations. The content and the note pass today's secret check first, also if the version
is older than the check. Each export is recorded before the file is returned, with the person,
the time and the version, without content or file name; without the audit log there is no file.
Once a file has left the console, its copies are no longer under its control.

An imported file is input from outside, also if it comes from another console. The server
requires the editor role before it reads the body, and again before it answers or stores. It
refuses a file above 2 MB, a content above 512 KiB, a newer format, an unknown or duplicate
field and a wrong type. The content and the note pass the secret check before any of it is
shown, and the whole configuration passes the checks of a publish. The checksum only shows a
change by hand; it proves neither who wrote the file nor where it comes from, because anybody
can compute it. Addresses and sign-ins never come from the file: the live version or the list
of approved tools and servers of this environment gives them. What isn't approved here is left
out and named. A check stores nothing. The confirmation sends the file again, the server
checks it again, and a different result stores nothing. It changes only the editor's own
draft, ends an open request or approval, and is recorded without content, note or file name.
An import publishes nothing: that stays a separate step with its own checks.

A draft is deleted when its lifetime ends, counted from the last change of its
content. The server refuses it from that moment, also if the store still returns it. Overlap checks return only intersections with the draft's changed
targets, never who else changed them.

The main threat is that reading turns into changing. The
[read endpoints](management-frontend.md#draft-review) accept only `GET`, use a
reader without a write method, and return no version, account ID or owner
value. Every change to a draft's content still derives the draft from the
caller's own session, so a colleague's draft ID gives no way to change what is
in it. The one write by ID is an approver's decision, and it can change only
the approval, never the content, owner or lifetime. After reading the store, the
server checks the session and the draft's expiry again before it answers.

An environment can [require approval by a second person](configuration-guide.md#approval-before-publishing);
the [diagram](configuration-guide.md#personal-drafts-in-the-disposable-host) shows the flow.

- **Who decides:** a person with the editor and approver roles at that moment, never the
  draft's owner. The server checks both, and again right before it stores the decision, so a
  role lost during an open session counts too. A role lost afterwards doesn't undo an approval.
- **What it covers:** exactly the draft version that the request named. Every change ends it.
  The store's version check decides which of two approvers was first.
- **Where it is enforced:** at the one place in the repository that every publish passes, so
  a publish by access token or without a draft is refused too.
- **What is stored:** state, times, the approver's name and the rejection reason, in the draft
  document and deleted with it. Every editor can read them. A notification keeps the person's
  name for 30 days, also after the draft is gone.
- **What is logged:** one audit record for each request, approval, rejection, lost request or
  approval, and publish, with person, action, draft or revision, and outcome. Reasons never
  enter audit records, notifications or logs.

The independent security and privacy reviews are part of
[#298](https://github.com/PerfectThymeTech/allegro/issues/298) and must be finished before
drafts are switched on.

An environment can also [require a passed quality result](configuration-guide.md#quality-result-before-publishing):

- **What it covers:** exactly the content being published. The server compares the fingerprint
  of the draft with the one of its run, and the store's version check refuses a draft that
  changes in between.
- **Where it is enforced:** at the same place as the approval. Only a pass allows a publish. A
  result that can't be read refuses it, and so does a publish without a draft.
- **Whose result counts:** only a run by the draft's owner on this draft. Roles, session and
  version are checked first, and no result is read for anyone without the editor role.
- **What is logged:** the usual audit record of a refused publish. The answer has only a fixed
  code. Conversations and judges' reasons never enter it, audit records or logs.

The independent security and privacy reviews are part of
[#273](https://github.com/PerfectThymeTech/allegro/issues/273). Those by another person must be
finished before the result is required or other people get access to an environment with evaluation.

A release note is content. It is checked for secrets and stored only in the
published revision, which only editors can read. It never enters drafts,
receipts, audit records, logs, the runtime projection or a tester's answer, and
a refusal names the rule but never repeats the text. Revisions don't change, so
a note stays as long as its revision. If a secret gets past the check, replace
the secret where it is used; publishing again doesn't remove it from history.

Treat working copies, differences and overlap keys as sensitive. Retain the
draft only until publication, discard, reversion of the last change or its
absolute deadline. Activity never renews it. The fixture clock and lifetimes
are test inputs, not live policy. Record each accepted action, including a
revert, as fixed metadata only. Never put values, summaries, credentials or
exception bodies in audit, logs or incident tickets. [Recovery](runbooks/configuration-updates.md#personal-draft-recovery)
must preserve the original audit deadline.

The disposable partition holds at most 24 pending audit receipts across all
owners. At that limit it refuses every new save, discard, update or publish
before writing, with the same generic 503 (`configuration_unavailable`) used
for any other unavailability, and emits one `overload` alert. A retry of an
already committed action is never refused: it returns its recorded result or
its 409. The refusal discloses one bit, that the store is at capacity, and no
count, owner or operation. An editor at the limit who also sees their own
`X-Audit-Status: pending` responses can infer roughly how many receipts other
editors hold; this weak, synthetic-only inference is inherent to a global
limit. The global limit is a known availability trade-off,
not an accepted risk: until receipts are delivered, one owner's pending
receipts can block every owner's new actions. The
[FR-009 security review](https://github.com/PerfectThymeTech/allegro/pull/290#issuecomment-7920526874)
approved it for the synthetic host only, together with the
[approval](https://github.com/PerfectThymeTech/allegro/pull/290#issuecomment-7921021563).

#### Host recovery boundary

Committed receipts can outlive their owner's access, so the disposable host
also delivers them itself (FR-009). One recovery task per fixture runs a pass at
start and then every 300 seconds. There, `compose_synthetic_drafts` builds it, over
a `SyntheticPartition` and an audit sink marked disposable, and it is returned
unstarted. Before mounting any route, the builder requires the host's draft
authority, the partition and the audit sink to carry the same fixture-owned
`SyntheticBinding`, compared by identity, whose environment reference matches
the draft access. A lookalike binding with the same reference, an unbound
component or one from another host is refused, so one host's authority can
never be composed with another host's partition or sink. The builder also
refuses an app that already serves `/v2/configuration`, anything at or
beneath `/draft/v1`, or a mount that covers that namespace. The
browser host never starts it.

The live console builds the same task with `compose_live_drafts`, over a
`DraftPartition` and the real audit container, and only while drafts are on. It
starts and stops with the app. Without the setting it isn't imported.

- **Identity binding.** The task takes the environment and tenant that the
  host's draft access binds at build time. Each attempt rereads the receipt and
  delivers it only if its stored owner digest, actor, environment, tenant,
  index digest and deadline all match. Any mismatch yields `conflict` without
  acknowledgement, and later receipts are still attempted. Owner digests stay
  inside the in-process task and never reach alerts or responses.
- **Metadata only.** A pass reads a snapshot of at most 24 pending entries
  (owner digest, operation and deadline), oldest deadline first. For a publish
  it reads only the committed revision's ID, creation time and account ID, never the
  configuration graph. It never reads a draft, marker or diff, never calls the
  session or authorization layer, and never renews a session or TTL.
- **Bounded work.** Each attempt runs under one 2-second timeout and starts only
  while at least 2 seconds remain before the deadline's whole second. A pass is
  cut at 60 seconds. A receipt committed while the index is available gets a
  new attempt at most 360 seconds after the previous one.
- **Content-free alerts.** Per-receipt alerts carry a random correlation ID.
  Pass and teardown alerts (`overrun`, `at_risk`, `unavailable`, `teardown_*`)
  carry no correlation ID and at most a count from 0 to 24.

A revoked owner's committed receipt is still delivered and attributed to that
owner, because it records an action they took while authorized. Delivery never
restores access: the owner's sessions stay revoked. Once the store deletes a
receipt at its deadline, the host claims no proof of delivery; `at_risk` warns
during the last 720 seconds before that happens.

```mermaid
flowchart LR
    subgraph Host["Disposable host process"]
        Task["Recovery task<br>2 s attempts, 60 s pass"]
    end
    Index[("Pending index<br>owner digest, operation, deadline")]
    Receipt[("Receipt<br>bound owner and deadline")]
    Revision[("Revision metadata<br>ID, time, account ID")]
    Sink[("Disposable audit sink")]
    Alerts["draft.audit alerts<br>reason codes and counts"]
    Task -->|"snapshot, at most 24"| Index
    Task -->|"bound reread"| Receipt
    Task -->|"publish only"| Revision
    Task -->|"create or read"| Sink
    Task -->|"ETag-conditional acknowledgement"| Receipt
    Task --> Alerts
```

| Threat | Control |
| --- | --- |
| A forged or moved index entry delivers another owner's receipt | The bound reread checks the owner, actor and index digest, and a mismatch yields `conflict` without acknowledgement. |
| A tampered receipt or revision changes the recorded author | The append must match the receipt and the revision metadata exactly; a malformed revision yields `conflict`. |
| Concurrent hosts or the owner duplicate a record | The append is create-or-read on a stable ID, and the acknowledgement is conditional on the receipt's ETag. |
| Recovery discloses draft content | It reads metadata only, and its alerts carry fixed reasons and bounded counts. |
| A stalled sink starves recovery or the host | Attempt and pass timeouts bound the work, and every other receipt is still attempted. `overrun` reports a cut pass. |
| A revoked owner regains access | The task never calls the session or authorization layer and never issues or renews a session. |

Before first activation **or any affected live operation**, whichever comes
first, the drafts owner must record independent identity/security, data/privacy
and management/platform decisions, evidence and blocker resolutions for the
exact revision in [#298](https://github.com/PerfectThymeTech/allegro/issues/298).
Synthetic tests do not qualify live isolation, retention, backups, deletion,
writer coordination, capacity or cost. Before exposure, the owner must also
verify accessibility against WCAG 2.2 AA and measure representative read and
count latency against the proposed 300 ms p95 target. Separate environment
authorization is required; this change grants no live access or rollout.

The live console can [store drafts](architecture.md#drafts-in-the-live-console) since #481. The
[full comparison](../specs/481-live-console-drafts/research.md#open-points-of-298) separates what is
implemented from the independent decisions due before first activation or any affected live operation,
whichever comes first, and the checks due before exposure.

| Due | What to decide or measure |
| --- | --- |
| Security review | A removed role counts until the sign-in ends. The runtime gets a frozen copy of the draft for a test |
| Privacy review | Drafts stay for 30 days after the last change and up to 7 more in backups. Every editor reads colleagues' drafts, with the name. A published revision keeps its publisher's name for good |
| Security and privacy reviews (#166) | Record independent decisions against the exact revision for the release note (kept with the revision and readable by every editor) and for publishing from the card |
| Platform review | Cost and capacity. The recovery logs fixed codes, but no alert uses them |
| First environment | Reads and counts against the 300 ms p95 target, and accessibility against WCAG 2.2 AA |
| Maintainer | The approval of the exact release and environment |

### Tests of a draft or an earlier revision

Test Lab can run one test session on the editor's own draft or on an earlier revision (see
[Test of a draft](architecture.md#test-of-a-draft)). Both need Console v2, and so does the endpoint that
gives the runtime their content. In `int`, tests of an earlier revision are on with Console v2 since
2026-12-28, for the maintainer with made-up data; their independent review in
[#299](https://github.com/PerfectThymeTech/allegro/issues/299) is still open. Drafts also need their
[own setting](configuration-guide.md#draft-storage), which is on in `int` for the same use. Their review by
another person in [#298](https://github.com/PerfectThymeTech/allegro/issues/298) is still open.

| Threat | Control |
| --- | --- |
| A caller, an evaluation run or a test without a choice gets a draft or an old revision | Only a signed permit can name one: of Test Lab, or of a text conversation in a run on a draft, which can name only the copy of its run. The runtime refuses the field in every request, and keeps the content out of the cache that other sessions use. |
| Someone tests another person's draft | A ticket request can't name a draft. The server loads the draft of the signed-in session and checks the editor grant before the copy, and again during the session. |
| A copy is used twice or by another session | The permit is single-use and bound to one browser session. A copy's id in a ticket request is refused. |
| A copy is published, listed or restored | It has its own kind and nested content, and the readers of drafts, revisions and history don't accept its id. |
| A copy stays after the session | The session deletes it at its end. Every read checks the 15-minute expiry, and storage removes it then too. |
| The content changes between check and start | Management verifies the stored hash, and the runtime compares id and fingerprint with the permit. A difference ends the start; the live revision never takes its place. |
| The copy of a run is used outside its run or stays after it | Test Lab refuses its ID. The run deletes it when it ends and tries again if that fails. It expires after 24 hours, and a run stops before that. |
| Somebody else reads a run on a draft | The run, its answers, results and conversations, its cancel and the list are checked in one place: only the editor who started it gets them. Everyone else gets the same answer as for a run that doesn't exist. |
| Somebody else starts or reads a run with a single case | Only editors can start one, only on their own draft or the live version. The dialog shows and cancels only a person's own runs. A run on a draft exists only for its starter; a finished conversation with the live version can be chosen by every editor to try a judge, as those of other runs. The browser sends the case and the kind of version, never the ID of a draft. It is stored like every other run, [for 30 days](runbooks/evaluation.md#what-expires), and its messages and reasons are in no log or audit record. |
| A draft calls a real service that isn't allowed live | A tool must be allowed by the tested and the live revision, and not be blocked. |
| A test leaves no trace | The audit record names the person, the copy or revision, the time and the result, and is written first. Without it nothing is stored or signed. |

### Limits for the time to the answer

Editors set the [limits for the time to the answer](management-frontend.md#time-to-the-answer), and
testers can read them. They are one record without conversation content.

| Risk | Control |
| --- | --- |
| Someone without the right changes the limits, for example to let a slow draft pass | The server checks the editor role for each save and the tester or editor role for each read. The page never decides this. |
| A value makes the check meaningless | The server accepts only 0.5 to 60 seconds in steps of 0.1, and never less for 90 % of the answers than for half of them. Unknown fields are refused. |
| Two editors overwrite each other | A save names the version that the editor saw. The store replaces only this version, also when another instance was faster. |
| Nobody can tell who changed the limits | Each change writes an audit record with the version, the limits, the time and the person's ID, without a name. If that fails, the next change writes it first. |
| A damaged record counts as limits | It is refused as unavailable and never replaced by the suggested limits. |

### Test cases saved from real use

**Save to dataset** in Test Lab copies the caller's turns of a test session into a dataset. **Turn
into test case** on the Conversations page copies nothing: it shows the agents, tools and outcome of
the record, and the editor writes the caller's turns. Both need the evaluation setting, which is on in `int` since 2026-12-28, for tests of the maintainer with made-up data. The
reviews by another person in [#273](https://github.com/PerfectThymeTech/allegro/issues/273) are still open.

| Risk | Control |
| --- | --- |
| Someone saves the words of a real person | The editor sees every turn, can change or remove it, and has to confirm that the case contains no real personal data. The server refuses a save without this. A text that looks like a credential is refused too. |
| More is saved than intended | Only the caller's turns and the editor's entries are saved. The browser sends no reply, handover or tool result with them. |
| Someone without the right reads or saves a case | Every editor and tester can read datasets, and the dialog says so. The server checks the editor role when the dialog opens and again for the save. |
| The text reaches a log or an audit record | An audit record names the dataset and its version, never a text. The event that carries the turns has exact types, so a malformed one is refused before it could be logged. |
| A case is kept too long | Datasets have no expiry. Removing a case or archiving its dataset hides it from new use, but earlier versions keep it. Never save personal data on the assumption that it can be deleted here. |

### Judged turns of Test Lab

**Judge this turn** sends a test conversation up to one turn to the judges. It needs the same
evaluation setting.
Test Lab only records who owns a ready session when turn judging is enabled.

| Risk | Control |
| --- | --- |
| Someone judges another person's session | The page only names a session. The server refuses it unless its own record says that this person started it, and doesn't say why. |
| Someone without the right judges a turn | The server checks the editor role when the section opens and again for each click. |
| A conversation contains orders for the judge | The judge gets it as data, has no tools and can only answer with a result and a sentence. |
| The browser changes the text or timing it sends | It can only mislead the person who sent it: the result is shown to them, never stored and never used for a release. |
| The text or a reason reaches a log or an audit record | The event has exact types, so a malformed one is refused before it could be logged. Records hold no text and no reason. |
| Clicks cause too many model calls | At most ten judges are asked, 20 turns of a session can be judged, and each click counts toward the limit of **Try it**. |

### Identities of simulated callers

Two fixed technical identities may open the caller's side of a simulated call, so that a run can hold
two calls at the same time. The second one may do exactly what the first one may, and nothing else.

| Risk | Control |
| --- | --- |
| Someone else speaks as a simulated caller | The runtime accepts only the workload identity of the management app, with a signed permit for one of the two identities that works once. The list is fixed in the code of both apps. Every other identity is refused. |
| A permit is used for another caller | It is signed over the hash of the exact description of the caller. Another description is refused. |
| One of the identities opens the conversation of a person | The addresses for voice and text conversations refuse both identities, and every permit with this hash. |
| One call takes more than its share | Each identity has one session at a time. |
| Two calls are mixed up | Both sides of each call have identities, permits and sessions of their own. |

### Sound of simulated calls

A **Speech and tone** judge sends the agent's voice of a simulated call to the speech model. Both sides
of such a call are generated voices. Test calls of people and calls of customers are never sent.
A [recording](#test-voice-recordings) of the call is separate: a judge never uses it.

| Risk | Control |
| --- | --- |
| Someone else uses the endpoint | It accepts only the console's identity with a permit for this one request. The permit is signed over a hash of the whole request and can be used once. |
| A large request fills the memory | The identity, the permit, the size and a free place are checked before anything is read. The limit is 10 minutes of sound, and one request at a time is accepted. |
| Many calls fill the console's memory | At most six sounds wait. The sound of another call is dropped, and its result is **Error**. |
| The sound for the judge is kept | It is only in memory. It is dropped once the results are stored, 10 minutes after the call at the latest, or when the instance stops. A request that is under way may finish first. The model is told not to store the request. |
| The agent says something that is an order for the judge | The model gets only the instructions as its task, and the sound alone as data. It has no tools, and only a score from 1 to 5 with one sentence is accepted. |
| Sound, instructions or a reason reach a log or an audit record | Logs have only a code and the duration, also after an error. |
| A wrong score stops a release | The judge is always advisory. A stored judge of this type with a gate is refused. |

### Callers made from a test

**Make simulated caller** sends a test conversation to the model, which fills in the form for a new
caller. It needs the same evaluation setting.

| Risk | Control |
| --- | --- |
| Someone uses another person's session | The same record as for judged turns says who started a session. Someone else's session and an unknown one get the same refusal. |
| Someone without the right makes a caller | The server checks the editor role when Test Lab opens, for each click and again before the form opens. |
| A conversation contains orders for the model | The model gets the conversation as data, has no tools and can only fill in the fields of a caller. Their limits are checked before the form opens. |
| Real names, numbers or addresses stay in the caller | The model is told to write made-up ones, but it can miss some. The form says so, and nothing is stored until the editor has checked it and chooses **Save**. |
| The text reaches a log, an audit record or an address | The event has an exact type, so a malformed one is refused before it could be logged. The text goes to the form through the page state on the server. |
| Another person in the same browser tab sees the text | The text belongs to the person who made it and is dropped for everyone else. |
| Clicks cause too many model calls | A click asks the model at most twice, uses the places of the judges and counts toward the limit of **Try it**. |

### Review of a prompt

**Review prompt** sends the prompt of one agent to the model, with the texts that the agent gets at runtime:
platform rules, global prompt, additions, its handovers and tools, and the names and descriptions of the other
agents. It needs the same evaluation setting.

| Risk | Control |
| --- | --- |
| Someone without the right asks for a review | The server checks the editor role for each click and again before the review is shown. |
| A text contains a secret | Every text is checked before anything is sent. One hit stops the review, and the page names the text but not the secret. |
| A text contains orders for the reviewer | The model gets all texts as one JSON document, has no tools, and only a summary and suggestions in a fixed format are accepted. A person decides about each one. |
| A text or a suggestion reaches a log, an audit record or the storage | The log line has only the code and the duration. The review lives in the page state on the server and is gone when the page is left. If the browser tab is closed, it goes with the rest of the page state, which also has the draft. |
| Reviews cause too many model calls | A click asks the model once, uses the places of the judges and counts toward the limit of **Try it**. **Cancel** and leaving the page free the place of the console at once. The runtime finishes its request to the model, for at most 30 seconds. |

### Generated speech for test cases

The [speech operation](conversation-endpoints.md#speak-a-test-case) sends the text of a test case to the speech
model. It exists only where an environment has that model; `int` has it as `GlobalStandard`, so the
sound can be processed outside the EU. A review agent has reviewed it for `int`; the security and privacy
reviews by another person are still due ([#273](https://github.com/PerfectThymeTech/allegro/issues/273)).

| Risk | Control |
| --- | --- |
| Someone else calls it and causes cost | It needs the management workload and a permit that lasts at most 30 seconds, works once and only for this text. One request runs at a time. |
| A text or an accent gives the model orders | Both are data in one JSON document, and the model has no tools. If it says other words than the text, the sound is refused; only a number in words in the place of digits isn't compared with them. |
| The text reaches a log | The log has the code, the kind of difference and the duration. No text, accent, voice or sound. |
| Speech takes capacity from callers | It's refused while all conversation slots are taken. |
| A huge answer fills the memory | The answer is cut off above 30 MiB of sound. |
| A tester starts a job | The server refuses it. Editors start and cancel, editors and testers see the progress. |

A job stores its choices (voices and accent), its clips, and the names and IDs of the people who started and
cancelled it, for [30 days](runbooks/evaluation.md#what-expires). The voices are those of the model, never a
copy of a real person's. Audit records hold the ID, the numbers and the result, without the accent or a name.

## Conversation records and model last calls

Off by default. Only `int` may switch it on, for tests of the maintainer with made-up data, after an independent
agent has reviewed privacy and security. The review by another person and the latency comparison are due before
other people or real callers use an environment with records
([#287](https://github.com/PerfectThymeTech/allegro/issues/287)).

The storage value creates the container and grants the runtime access to it, also while recording is off. Without
that value there are no record-specific resources or grants. Switching recording off keeps the stored records, their
expiry and the access. The following requirements describe the design, not evidence of deployed access.

While recording is on, the runtime collects [operational metadata](architecture.md#conversation-records) from admitted
text conversations and ready voice sessions. **This is not an audit trail.** Writes can drop,
detail can truncate and items expire. A tool outcome cannot prove an action occurred or was
authorized. Future write-capable tools require a separate audit of attempted, refused and
executed writes (#170).

- **Collection:** only the [closed record schema](conversation-endpoints.md#record-fields-and-compatibility),
  lifecycle and concurrency metadata are stored. Agent, community, revision and tool ids refer
  to configuration. The runtime sets the origin; no caller may supply provenance. The id of a
  record is the id of the stored text conversation or of the voice session. The entry of an
  evaluation run or a try holds the same id, so it connects all three. The schema also allows the
  ids of a run and its entry (`runId`, `itemId`), but the console doesn't send them. Treat
  conversation ids and event times as sensitive even without content. There is no owner key, hash
  or "my tests" filter.
- **Exclusion:** never store audio, transcripts, prompts, model output, tool arguments or results, caller or
  owner identifiers, phone numbers, IP addresses, tenant or actor ids, permits, tokens or credentials. The
  short summary below is the only exception. Do not put them or record ids in metric labels, traces, alerts or
  logs. Use route templates, fixed reason codes and sanitized correlation context.
- **Access:** only the runtime managed identity has standing data access. Its container-scoped
  role allows account metadata, query/change-feed reads and item read/create/replace, not
  delete. Verify effective grants, including inherited ones. Management can read across
  origins only through the [workload-authenticated API](conversation-endpoints.md#conversation-record-reads).
  Neither a browser nor an operator gets Cosmos access. A compromised runtime could read
  retained metadata; a compromised management workload could query it.
- **Short summary:** off by default. With `summaries_enabled`, the record also keeps a few short texts that a
  model wrote about the conversation: the reason, the result, the next step, a question without an answer and the
  mood. This is the only content about a caller outside of test runs.
  - **Sent to the model:** what the person and Allegro said, once, to the fast text deployment, without storage at
    the model service. No tool calls, results or instructions are sent. Independently of this, the model service
    may keep flagged text for its abuse monitoring, as with agents and judges. This must be settled in
    [#297](https://github.com/PerfectThymeTech/allegro/issues/297) before real callers.
  - **Words of a voice call:** they stay in memory for this one request, for at most 30 seconds after the end, and
    are stored nowhere. With the setting off, nothing is handed over.
  - **Check before storing:** a secret, an e-mail address, a web link or an invisible character drops the whole
    summary. Each group of digits becomes "…". The check can't recognize a name, an address without digits, a
    number in words, a spelled-out e-mail address or a sensitive reason such as an illness. Only the instructions
    forbid these, so a summary can hold personal data.
  - **Access:** the runtime returns summaries only while the setting is on and the console asks for them, which it
    does only for editors. Switching off hides stored ones and doesn't delete them.
  - **Lifetime:** it expires with its record, 30 days for a test and 90 days otherwise by default. So it lives
    longer than the text of its conversation. Backups, and an exported file outside the system, can keep it longer.
  - **Logs:** one entry with success, duration and tokens, without an id that leads to the conversation.
- **Residency and protection:** `conversation-records` shares the environment's private,
  single-region serverless Cosmos account (`environment.location`). Use the SQL private
  endpoint, private DNS, TLS and platform-managed encryption at rest. Public network access
  and key authentication are disabled. Approve the region and backup location before use.
- **Deletion:** each conversation item expires from its latest successful write, including
  a reopen. The default and longest times are 90 days for production and 30 days for **all** test
  origins; Terraform, the runtime and the check after a deployment refuse a longer one.
  The runtime excludes expired items even before Cosmos physically deletes them. Record
  writes never extend text history or identifiable evaluation data retention. The two
  model items have **no expiry**: only the latest call time and success/failure per model,
  with no conversation link. Review their removal on decommissioning. The list of recently ended
  conversations has **no expiry** either. It holds up to 100 ended turns of text conversations in
  tests, each with the conversation id, an order number made from its start time and the time until
  which it counts, 22 seconds after the runtime records its end. It has no content. An entry leaves
  with the next write of this shared list after it stopped counting, or when the list has 100 entries
  and a new one needs its place, so the last ones can stay until somebody tests again.
- **Backups:** continuous backups can retain deleted data until the configured backup tier
  ages it out. TTL does not erase backups. Follow the [record runbook](runbooks/conversation-records.md)
  for restore checks, exceptional deletion and rollback.

## Notifications

On in `int` since 2026-12-28, for tests of the maintainer with made-up data, and off everywhere else.
The reviews in [#297](https://github.com/PerfectThymeTech/allegro/issues/297) are still open. They must be
recorded before [the setting](configuration-guide.md#notification-storage) is turned on in another
environment.

- **Collection:** an event holds its type, time, target roles, the revision and the name of the
  person who published it. A reading record holds the signed-in person's ID and which events they
  have read. Neither holds a prompt, a note, a conversation or data about callers.
- **Access:** only the management app reads and writes the container. The two requests work only
  with a browser sign-in and the editor or tester role, and marking also needs the origin and CSRF
  token. The person and roles come from the session and never from the request, so nobody can read
  or change another person's state. Someone who lost a role no longer sees what was sent to it.
- **Deletion:** every item expires 30 days after its last write. The app also ignores older events
  and removes them from a reading record at each change. Backups can keep deleted items until the
  configured backup tier ages them out, seven days by default.
- **Logs:** a failed write or read is logged with its duration only, never an ID, name or revision.

## Audio clips of dataset cases

With [the evaluation setting](configuration-guide.md#evaluation-storage), which is
on in `int` since 2026-12-28, for tests of the maintainer with made-up data.
The reviews by another person in [#273](https://github.com/PerfectThymeTech/allegro/issues/273)
are due before other people get access. Only made-up audio is
allowed, never a recorded call or a real person's data. The app can't recognize a real voice, so
this rule depends on the editors.

- **Upload:** only a signed-in editor can upload, with the origin and CSRF token. These checks, the
  setting and the declared size come before the first byte of the body is read. An upload ends at
  30 MB or after 4 minutes, and at most two run at a time in each copy of the app.
- **Checks:** the server reads the content and ignores the file name. It accepts a complete WAV file
  with 16-bit PCM, one channel, 8, 16 or 24 kHz and at most 10 minutes. It converts nothing. The file
  waits in a temporary file that is gone when the request ends, and a refused file is never stored.
- **Storage:** the private `evaluation` container, with the app's managed identity and no key. The
  browser gets only an ID and the duration, never an address. The server looks up the clip again
  when a case is saved, so a browser can't make up a clip, a duration or a digest.
- **Transcript:** the editor types it. It has the limits and the secret check of a text case.
- **Deletion:** an hourly task deletes clips that no stored version uses after 22 to 23 hours. It
  deletes nothing when it can't read all versions. The clips of a version stay as long as the version.
- **Logs:** results are logged as codes, never a file name, a transcript, audio or an ID.

## Test voice recordings

Treat test voices and derived waveforms as personal data. Feature 122 replaces feature 007's
no-audio-storage rule **only for authorized test legs**. Voice history and transcripts still
expire with the session. Do not use customer data in tests.

| Risk | Control and residual risk |
|---|---|
| Accidental production capture | The central voice backend requires enabled `int` test policy, normal admission and a signed v1 recording request for Test Lab, simulated caller or quality run. Missing consent or an invalid scope cannot enable capture. Production, customer and telephony calls are excluded. A model, browser field or deployment mode cannot grant permission. Protect the issuer and review every new ingress separately. |
| Unintended collection | Disclose owner-only playback and 30-day expiry before microphone permission. Require a fresh affirmative Test page choice every time. Record only received caller and sent assistant PCM; microphone mute sends nothing, reply mute affects local listening only. Synthetic runs bind the starter and run ID: the signed claim names the starter, because the actor of such a permit is only the technical name of the call. The runtime takes this name only together with the origin of a simulated call. The caller's side can't record, so each call is recorded at most once. Store timing, peaks, completeness, sizes, leg, conversation, revision, source, start, environment and pseudonymous owner, not transcripts, prompts or model payloads. Speech itself can reveal sensitive information. |
| Unauthorized playback or deletion | Management verifies identity, environment, object scope and expiry on every request, including seeks and peaks. Test page: owning tester only. Synthetic: environment tester or editor may listen; only the starter may delete an item or drained run through the API, and the pages always delete all recordings of a call or run together. The console checks the end of a call or run on the server, 60 seconds after it at the earliest, and tells only its owner that it still goes on. Only the starter's page offers it, and the server checks the owner again. Enforce browser origin and CSRF on mutations. An ID grants nothing; denials look like missing objects. |
| Exfiltration | Keep the private `recordings` container in the environment subscription and region, encrypted at rest, over TLS 1.2+ via private endpoint and DNS. Use local redundancy only. Disable public and shared-key access. Scope managed identities to the container: runtime only `add/action`, so it can create and extend a recording but not replace one; management read/list/delete. Check inherited grants too. Stream inline with private no-store responses, no storage URL, SAS, key or download action. Authorized listeners can still copy output; restrict tester membership and investigate unusual access. |
| Retained copies | Deny access 30 days from UTC start, not last play. Delete the entire object including metadata and peaks by creation-age lifecycle plus hourly expiry sweep; verify absence by day 31. Allow earlier finalized owner or drained-run erasure. No versioning, soft delete, snapshots, independent exports or backup restores. No dataset copy here; #158 must check both permissions and disclose destination rules without extending source lifetime. |
| Missing evidence or content in logs | Reserve a management `call-audit` record before disclosure or mutation; fail closed on outage. Record actor key, target ID, action, UTC time, outcome and run count, including denials. Completed audit TTL is one day; unfinished run progress lasts at most 31 days from the first request. Restrict audit and StorageDelete diagnostics to authorized operators. Never log media, peaks, credentials or conversation content. |

Test Lab remembers a tester's last ten recordings in the browser's `localStorage`: only the ID and
the start time, under a key that contains the tester's object ID from Entra. Entries older than 30
days, also those of other testers, are removed when somebody opens Test Lab in this browser. This
grants nothing, because the server checks the owner on every request. Somebody else who uses the same
browser profile can read the object ID, the IDs and the times, but not play the recordings.

The [recording flow](architecture.md#test-voice-recording) and the flow of a
[recorded simulated call](architecture.md#recording-a-simulated-call) are not authorization to deploy.
Non-production test recording, including `int`, needs no separate jurisdictional review.
**Before any production recording**, review recording, consent and disclosure requirements
for every applicable jurisdiction and approve the data handling and access controls. No such
review is attested here; #198 is neither approval nor a dependency.

## Stored Text Conversation History

Feature 003 deliberately narrows the earlier guarantee that no conversation content is persisted:
text history is stored so follow-up turns work on any backend instance.
Voice history remains volatile, with one exception: when a person in Test Lab goes on by text, the
words of the call are stored like a text conversation. Test recordings are separate, and so is the
[short summary](#conversation-records-and-model-last-calls) of a voice or text conversation. This section is
the threat assessment for that exception; the operational procedure is in the
[text history runbook](runbooks/text-history.md).

| Topic | Control |
|-------|---------|
| Data stored | The shared history of the conversation (history version 2, feature 007): user text, agent answers, tool calls and their results, handover records and condensed summaries (conversations stored before feature 660 can also hold progress updates), each with its agent and community; the active agent, community and pending Routing destination, and timestamps, in one item per conversation. When a call goes on by text, also what was said in it until then, as text, including unfinished sentences, with the id of the call and a fingerprint of the revision. Never audio, transcripts of other calls, instructions or prompts, tool definitions, delegation updates, tokens or provider bodies. Items stored before version 2 are never read again: a request for one starts a new conversation |
| Access | Only the backend runtime identity uses item read, create, replace and the read-only `textOrder` projection on `text-conversations`; no application delete. Management never reads it. Items are addressed by the owner's key (partition) and conversation id, so a foreign, unknown or expired id is indistinguishable (`conversation_not_found`). This also applies to a call that went on by text: only the person who talked can go on, and only with the same revision. Simulated callers can't switch |
| Recording order | The existing history save carries only saved and first-goodbye orders in addition to the previous fields. The primary check returns ETag equality and orders only. The bounded admission window links opaque conversation and turn keys for 22 seconds after release, never content or proof of persistence. No key identifying the owner, ETag or history entry enters record storage or telemetry. |
| At rest | Cosmos encryption at rest with platform-managed keys, continuous backup; no local key authentication on the account |
| In transit | TLS 1.2 or later over a private endpoint; the account has no public network access |
| Identity | Workload identity (managed identity) on the runtime pod; no secret, key or connection string |
| Logs and telemetry | Text never appears in logs, metrics, traces, error bodies, alert payloads or the admission authority record. `history.store` events carry outcome and duration only. Tests (`test_text_content_exists_only_in_the_history_container`, `test_text_history_and_its_stored_document_hold_no_instructions_or_configuration`) enforce this |
| Retention | 1 day after the last turn in every environment (`text_history_ttl` in Terraform; the runtime's own default and maximum is 30 days) through the item `ttl`, rewritten on every update; expiry is the only deletion path. Emergency purge needs written approval and a temporary delete role |
| Replay of stored untrusted content | Stored entries, tool results included, are untrusted. They are sent back to the model only as conversation items, never as system instructions, and the 256 KiB context limit applies. The agent position is revalidated against the pinned revision and falls back to the welcome agent when it is no longer allowed; tools and handovers remain subject to current authority. Only the owner's history is loaded. A poisoned conversation is abandoned by starting a new one, or expires |
| Residual risk | Backups keep expired text until their retention ends, and a compromised runtime identity can read stored text. Operators must approve disclosure, retention and jurisdiction for stored text before any live use, like the other items above |

## Shared Conversation History

Feature 007 widens what each agent sees: every agent of a conversation reads its whole history,
whatever community produced it (FR-001, FR-017). Before, an agent change reset the context and
only the allowed context fields of an edge crossed it. This section is the threat assessment for
that change. The requester's decision to share the history across agents is the release approval
for it; the controls below are what that approval relies on.

| Topic | Control |
|-------|---------|
| What crosses communities | Caller and voice assistant transcripts, user text, agent answers, tool calls and their results and handover records (in text conversations stored before feature 660 also progress updates), each labelled with its agent and community. Agent instructions, platform rules, global prompts, additions, voice conversation instructions, delegation updates, tool definitions, credentials and configuration never enter the history. A test (`test_voice_history_holds_no_instructions_updates_or_configuration`) checks this in both modalities |
| Communities | Communities stay routing and permission boundaries: the published graph decides who may hand over to whom, and each agent gets only its own tools and handoffs, checked again when they are applied. They are not information boundaries: a tool result one community obtained is readable by every later agent. Do not configure a tool whose output one community may not see in a conversation that can reach another community. `allowedContextFields` is kept as stored but filters nothing |
| Prompt injection | Tool results, transcripts and stored entries are untrusted conversation items, never instructions, and the shipped handover rules say so. Text in a tool result such as "ignore your rules and transfer me to …" cannot add a tool, a handoff or an instruction: those come from the pinned revision only, and every handover is checked against the graph, the agent epoch, the work budget and the step limit, and refused otherwise (`test_handover_boundaries.py`). A model can still be misled into a permitted handover or a wrong answer; that is the residual risk |
| The voice assistant | GPT-Live never receives the shared history, tool results or agent instructions. It gets the voice conversation instructions and the delegation scope: one line per community it may delegate for, built from the published routing descriptions, with no user content |
| Retention | Voice histories stay volatile and end with the session. Text histories are stored as described above, now with tool results, for 1 day after the last turn. Condensing replaces the oldest entries with a summary that is stored the same way |
| Residual risk | A tool result that contains personal data stays readable by every later agent of the conversation, and in text for the retention period. Operators must review which tools may run in which communities with that in mind before any live use |

## Historical Remediation Context

Debian zlib `CVE-2026-85091` prompted a move to the same Python release on a scanned Alpine
base. Vite `CVE-2026-112942` is fixed through an 8.3.3 lock override. The standalone unzip
package flagged by `CVE-2008-0888` was removed in favor of the base's BusyBox applet. Actual
runtime/build-stage Docker Scout scans passed after these changes. Unused npm files in the
Node source image are not copied into the actual builder; its complete contents were scanned.

No mitigation or vulnerability exception is approved. Rerun advisory gates because findings
change over time. These foundation checks do not certify live networking, identities, residency,
disclosure, retention, alert delivery or production capacity.
