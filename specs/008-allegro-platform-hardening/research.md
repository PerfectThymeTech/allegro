# Research: Allegro Platform Hardening

**Feature**: [spec.md](spec.md) | **Date**: 2026-11-27

**Inputs**:

- The spec and its 11 clarifications of 2026-11-27.
- The current code under `code/backend`, `code/management`, `code/tools` and `code/infra` (traced on 2026-11-27).
- Read-only Azure queries against the int subscription (Foundry account `aif-caller-int`, `swedencentral`) on 2026-11-27.
- `uv tree --outdated` for the four Python projects, trial resolutions for Python 3.15 and 3.14 in a temporary folder, and the PyPI file lists of `PyYAML` 6.0.4 and `google-re2` 1.1.20251105.
- The repository's open Dependabot alerts (GraphQL, 2026-11-27) and `code/dependency-mirror-gaps.yaml`.

The spec has no open `NEEDS CLARIFICATION`. Each decision below answers a design unknown from the plan's Technical Context. Probes P1–P4 confirm the decisions that depend on model behavior or the build platform (R13).

## Current behavior (baseline)

- **Slots.** One authority document (`browser-test-authority-v1`, Cosmos, ETag-conditioned) holds at most 5 slots. A slot leaves only through `admission.release` with verified `CleanupEvidence`. When `close()` cannot prove cleanup, for example because GPT-Live never confirmed `session.closed` or a model attempt is still unsettled, the slot stays in `cleanup_pending`. The runtime sweep (`RELEASE_SWEEP_SECONDS = 60`) and `python -m caller_runtime.recovery` release such slots only once they are fenced and **expired at least five minutes ago** (`recovery.GRACE`), so a failed test can hold a slot for up to 15 minutes. A replica that dies leaves its slots unfenced until they expire.
- **Idle limit.** `idle_expires_at = min(last_user_at + idle_seconds, expires_at)`. Only transcribed caller speech renews it (`admission.user_activity`). Time spent waiting for the text agents or listening to the voice assistant counts as idle.
- **Session limits.** When any deadline passes, admission raises `session_expired`; the voice endpoint sends `error` (`unauthorized`, `session_expired`) and closes with 4401. There is no goodbye.
- **Goodbye agent.** A required agent with role `goodbye`, reachable through `lifecycle` handovers. Nothing ends a session after it speaks.
- **Speech output.** The runtime makes GPT-Live speak by appending `session.commentary.append` (a greeting or a result part) and keeps it quiet with `session.thinking.append`. The browser acknowledges playback with `audio.played`; `AudioFlow.pending_bytes` is the unplayed output.
- **Waiting.** A voice delegation gets a quiet note ("Request received; the application is working on it."). Agents can call `report_progress` (`still_working`, at most every 10 s). The caller hears nothing more until the answer if the agent does not report.
- **Text model.** `gpt-6.1-sol` (2026-09-29), GlobalStandard, capacity 50, reasoning effort `low` (`CALLER_REASONING_EFFORT`).

## R1: Text model GPT 6.2-sol

**Facts (2026-11-27)**:

| Item | Value |
|------|-------|
| Model in `aif-caller-int` (`swedencentral`) | `gpt-6.2-sol`, version `2026-11-17`, GenerallyAvailable, deprecation 2027-11-17 |
| SKUs | GlobalStandard, DataZoneStandard, GlobalProvisionedManaged |
| Subscription quota, GlobalStandard `gpt-6.2-sol` | 2,000 of 2,000 used, all by deployment `reference` in account `ais-axzl2jktdnrbe`, which this project does not manage |
| Subscription quota, DataZoneStandard `gpt-6.2-sol` | 0 of 667 used |
| Subscription quota, GlobalStandard `gpt-6.1-sol` | 650 of 1,000 used (50 by int, 600 by `ais-axzl2jktdnrbe`) |

**Decision**: Replace the int text deployment in one Terraform change:

```json
"text": { "deployment": "gpt-6.2-sol", "model": "gpt-6.2-sol", "version": "2026-11-17", "sku": "DataZoneStandard", "capacity": 50 }
```

- **DataZoneStandard** is used because GlobalStandard quota is exhausted. The module already allows it (`model-access/variables.tf`). Requests are processed within the EU data zone, which suits Constitution II. Capacity 50 gives the same 50,000 tokens and 50 requests per minute as today (FR-003).
- **Nothing else changes**: reasoning default `low`, `CALLER_REASONING_EFFORT`, output limits and the voice model stay (FR-002). `CALLER_TEXT_DEPLOYMENT` follows the deployment name through Terraform.
- **Rollback**: set the previous values (`gpt-6.1-sol`, `2026-09-29`, GlobalStandard, 50) in `int.tfvars.json` and rerun the infrastructure deployment. After the replacement frees int's 50 units, 400 GlobalStandard units of `gpt-6.1-sol` remain, so a rollback fits.
- **Verification**: probe P1 (R13) runs right after the apply; a failure is rolled back the same way.

**Alternatives considered**:

- GlobalStandard after a quota increase or after the owner of `ais-axzl2jktdnrbe` frees units. Rejected for now: the timing is uncertain and the account is outside this project. It can be switched later by configuration.
- Keeping `gpt-6.1-sol` next to the new deployment. Rejected in the clarifications (replace in one change).

**Note**: `gpt-6.2-sol` is deprecated earlier (2027-11-17) than `gpt-6.1-sol` (2028-03-11). This is recorded in `docs/runbooks/platform.md`.

## R2: Python version

**Facts (2026-11-27)**:

- uv 0.13.4 offers CPython 3.15.0, 3.14.8 and 3.13.16. All four projects pin `>=3.12,<3.13` (3.12.15). The images use `python:3.12.15-alpine3.23`, and `release.yml` uses `setup-python` 3.12.15.
- Trial resolution for 3.15 in a temporary folder: backend, tools and e2e resolve. Installing on Windows fails in two places:
  - `pyyaml` 6.0.3 is built from source because the local mirror did not yet list 6.0.4. On PyPI, 6.0.4 (2026-11-21) has cp315 wheels, including `musllinux_1_2`.
  - `google-re2` (through `cel-python`, `code/tools` only) has wheels up to cp314 and no musllinux wheels on PyPI.
- Trial resolution and install for 3.14: backend and tools succeed. Management failed on mirror 404s unrelated to the Python version.
- The local mirror cannot prove wheel availability for Alpine (404s on cp315 metadata), and direct downloads from PyPI's file host are blocked on this workstation.

**Decision**:

- **Applications and images (`code/backend`, `code/management`, `code/e2e`)** move to **Python 3.15** with `requires-python = ">=3.15,<3.16"`, `.python-version` `3.15.<latest patch>`, base images `python:3.15.<patch>-alpine<latest>` (pinned by digest), ruff `target-version` and mypy `python_version` 3.15.
- **`code/tools`** moves to **Python 3.14**, the newest version that all its dependencies support. `google-re2` has no cp315 wheel, and building it needs a C++ toolchain with RE2 and Abseil. This is recorded in the dependency record with a review on each `google-re2` or `cel-python` release.
- **Probe P2** (R13) confirms 3.15 on GitHub runners, which download from PyPI directly: lock, both image builds (Alpine), and all CI jobs. If a compiled dependency of an application has no cp315 musllinux wheel, that application stays on 3.14 and the gap is recorded (FR-004). e2e follows the lower version of the two applications.

**Alternatives considered**: 3.14 everywhere (rejected: the requester asked for the newest version where possible); building `google-re2` from source in CI (rejected: a native toolchain only for a test tool).

## R3: Dependency upgrades

**Inventory and plan** (current → latest seen on 2026-11-27; final versions are taken at implementation time):

| Ecosystem | Where | Current | Notable upgrades |
|-----------|-------|---------|------------------|
| Python, runtime | `code/backend/pyproject.toml`, `uv.lock` | see right | fastapi 0.143.2 → 0.165.0, openai 3.31.0 → 3.60.0, openai-agents 0.24.0 → 0.26.0, websockets 16.1.1 → **17.4 (major)**, httpx 0.28.1 → 0.29.0, azure-identity 1.26.0 → 1.27.0, pydantic-settings 2.16.0 → 2.16.3; dev: mypy 1.20.2 → **2.4.1 (major)**, pytest 9.2.0, ruff 0.17.6 |
| Python, management | `code/management` | see right | reflex 0.10.0 → **0.11.0 (breaking 0.x)**, mcp 1.30.0 → **2.3.0 (major)**, granian 2.8.9, markdown-it-py 4.3.0, plus the shared packages above |
| Python, tools and e2e | `code/tools`, `code/e2e` | see right | pyyaml 6.0.4, types-* 20261122, httpx, pytest, mypy, ruff, websockets as above |
| Frontend packages | `code/management/reflex.lock/bun.lock`, `rxconfig.py` (`DEV_DEPENDENCIES["vite"] = "8.3.3"`) | Reflex 0.10 set | Whatever Reflex 0.11 resolves; the vite pin is removed if Reflex 0.11 no longer pins a vulnerable vite |
| Container images | `code/backend/Dockerfile`, `code/management/Dockerfile` | `uv:0.13.4`, `python:3.12.15-alpine3.23`, `node:24.22.0-alpine3.23` | latest `uv`, `python:3.15.x-alpine<latest>`, latest `node:24.x-alpine<latest>`, all by digest |
| Pipeline actions | `.github/workflows/*.yml` (SHA-pinned) | checkout, setup-node, setup-python, setup-uv, azure/login | latest release of each, pinned by SHA with the version comment |
| Node in CI | `ci.yml` `node-version: "24.22.0"` | 24.22.0 | latest 24.x (clarification: Node stays on 24) |
| Terraform | every `required_version` | `= 1.17.0` | latest 1.17.x (clarification: Terraform stays on 1.17) |
| Providers | `.terraform.lock.hcl`, `versions.tf`, `providers.tf` | azurerm 5.11.0, azapi 2.13.0, tls 4.4.2 | latest of each, pinned exactly as today |
| Audit tooling | `audit_dependencies.py` (`aquasec/trivy:0.76.1@sha256:…`) | 0.76.1 | latest Trivy by digest |

**Approach**: one ecosystem at a time, each followed by the full CI (`ci.py check`, browser tests, image builds and audits):

1. Python dev tools (ruff, mypy 2, pytest), with fixes for new lint and type findings that change no behavior.
2. Runtime libraries, including websockets 17, which both the GPT-Live client and the management relay use (`docs/library-decisions.md`, "Management upstream `websockets` usage").
3. Reflex 0.11 with its frontend packages, then mcp 2.
4. Images, actions, Node 24.x, Terraform 1.17.x, providers, Trivy.

**Keep-back rule (FR-004, FR-006)**: if an upgrade changes behavior or fails a check that a code change within this feature cannot fix without changing behavior, the previous version is kept. The dependency record lists the package, the version kept, the latest version, the reason, and when to revisit. The record is a new section "Versions kept below the latest" in `docs/library-decisions.md`, with one table for all ecosystems.

**Alternatives considered**: Dependabot version-update PRs (rejected for this feature: they spread the work over many PRs without the cross-ecosystem verification; they can be enabled later).

## R4: Security findings

**Facts (2026-11-27)**:

- **Dependabot**: 0 open alerts.
- **Code scanning and secret scanning**: not readable at planning time because the REST rate limit was reached. They are read at implementation time with `gh api repos/{owner}/{repo}/code-scanning/alerts` and `…/secret-scanning/alerts`.
- **Project audits** (`audit_dependencies.py`: pip-audit per lock, OSV for frontend packages, Trivy for images): one approved mirror gap, `minimatch` 10.2.6, GHSA-g3hv-75wg-m249. It is held by `@react-router/fs-routes` under Reflex 0.10, owned by project-owner, and expires on 2026-12-01.

**Decision**:

- Every finding from the five sources is fixed by the upgrades in R3 where a fix exists. The Reflex 0.11 upgrade is expected to remove the `minimatch` gap; if it does not, the owner renews the gap with a new date, as the gap rules require.
- Findings without a fix, or whose fix cannot be applied without a behavior change (FR-005), are recorded as an exception with reason, risk, accountable owner and review date. Dependency findings go in `code/dependency-mirror-gaps.yaml` (the format the audit enforces); code and secret scanning findings go in `docs/security.md`.
- Critical and high findings leave no gap without an approved, time-limited exception (Constitution II).
- A leaked secret is revoked and rotated before anything else (incident response); the review result is recorded in a new section "Feature 008 security review" in `docs/security.md`.

## R5: Product name and repository rename

**Display text changed to "Allegro"** (FR-007, FR-008, Q1, Q10):

| Place | Change |
|-------|--------|
| `code/management/management_app/components/frame.py` | Header text and aria label |
| `code/management/management_app/management_app.py` | Page titles `… \| Allegro` |
| `code/management/management_app/pages/login.py` | Logo alt text, sign-in sentence, module docstring |
| `code/management/assets/caller-ai-logo.svg` | Wordmark text `Allegro` (one word, the current two-tone style), `<title>` |
| `code/management/assets/caller-ai-mark.svg` | `<title>`; the mark has no text |
| `code/management/management_app/health.py` | API title `Allegro Management` |
| `code/backend/src/caller_runtime/main.py` | API title `Allegro Runtime` |
| `code/contracts/foundation.openapi.json` | Title `Allegro Foundation Health Contract` |
| `code/backend/pyproject.toml`, `code/tools/pyproject.toml`, `caller_runtime/__init__.py` | Description and docstring |
| `README.md`, `docs/environments.md`, `docs/repository-layout.md` | Product name |
| `.specify/memory/constitution.md` | Amendment 2.2.0 → **2.3.0** (MINOR): the product name changes, and Principle VIII allows a documented manual rollback step (R15). With a Sync Impact Report and maintainer approval. |

Asset file names, package and module names (`caller_runtime`, `management_app`), `CALLER_*` settings, telemetry names, image paths and Azure names stay (FR-010, FR-011).

**Repository rename to `allegro`** (FR-009, FR-011):

| Dependency on the name | Decision |
|------------------------|----------|
| Workflow guards `github.repository == 'marvinbuss/caller-ai'` (`images.yml`, `terraform-deploy.yml`) | Replaced by `github.repository_id == '1430241032'`. The repository ID does not change with a rename, so the guard works before and after it and still stops forks. |
| `terraform_delivery.py` (`GITHUB_REPOSITORY` check, two hard-coded API URLs) | It checks `GITHUB_REPOSITORY_ID == "1430241032"` and builds the API URLs from `GITHUB_REPOSITORY`, so the current name is used. Tests updated. |
| Azure sign-in of the deployment workflows (federated credential subject `repo:marvinbuss@34542414/caller-ai@1430241032:environment:<env>`; GitHub adds the owner and repository IDs, found at the int deployment on 2026-12-01) | A new reviewed administrative script, `code/infra/scripts/identity/Set-DeploymentFederation.ps1` (Constitution VIII: idempotent, preview mode, Pester tests against the fake Azure CLI), adds the subject `repo:marvinbuss@34542414/allegro@1430241032:environment:<env>` to the deployment identity (a user-assigned managed identity) before the rename. It removes the old subject with `-Remove` after the first successful run from the renamed repository. |
| `runbook_url` in `int.tfvars.json` (alert descriptions) | `https://github.com/marvinbuss/allegro/blob/main/docs/runbooks/monitoring.md`, applied with the next infrastructure deployment |
| Links in current docs and runbooks | Updated to `marvinbuss/allegro`. Recorded results under `docs/acceptance/` keep their links (FR-008); GitHub redirects them. |
| Image paths `ghcr.io/marvinbuss/caller-ai/{runtime,management}` | Unchanged (Q1). GHCR packages are linked to the repository ID, so the renamed repository's `GITHUB_TOKEN` keeps write access. The first publication after the rename confirms it (edge case, quickstart step). |
| Local clones | `git remote set-url origin https://github.com/marvinbuss/allegro.git` (in `docs/setup.md`) |

**Order**: merge the change (guards work under both names) → the owner runs the federation script → the owner renames the repository → verification (CI, image publication to the existing path, a plan on int) → the owner removes the old subject.

**Alternative considered**: guards by name, switched in a PR merged right after the rename. Rejected: any merge between the rename and that PR would skip publication.

## R6: Required community descriptions

**Decision**:

- **Management** (`services/configuration_validation.py`): a community whose `routingDescription` is empty or blank after trimming fails save and publish with rule `community_description_required`. The message names each community: "Community "<name>" needs a description." The editor (`pages/communities.py`) labels the field "Description (required)" and sets `aria-required`, as for the other required fields (FR-012).
- **Runtime** (`services/delegation_update.py`): the fallback to the community name is removed; the description is always used (FR-013). `handover_rules.py` already uses only the description.
- **Schema** (`configuration.schema.json`): `routingDescription` gets `"minLength": 1, "pattern": "\\S"`.
- **Old revisions** load unchanged: the runtime's domain model keeps accepting any string, so a stored revision never fails to load (FR-014). Before release, the published int revision is checked for blank descriptions (quickstart); the requester stated there are none.

No configuration version change is needed in this feature: the rule applies to every version on save and publish.

## R7: Releasing the slot within 30 seconds of any failure

**Decision**: four bounded mechanisms, each a guarantee on its own path:

1. **Bounded close with an unconfirmed release** (FR-016). `close()` keeps its 10 s deadline. Inside it, GPT-Live gets at most 5 s to confirm `session.closed` after `session.close`; then the runtime closes the socket itself (GPT-Live ends a session whose socket closes). A model attempt still unsettled at the deadline is cancelled locally. The slot is then released with new evidence of kind `released_unconfirmed`, which names the unconfirmed resources (`live`, `model`), instead of staying in `cleanup_pending`. `test.cleanup` records reason `unconfirmed`.
2. **Fenced but not released.** Fencing records `fencedAt`. Every replica's sweep runs every 5 s (was 60 s) and releases any slot fenced at least 20 s ago, with the recovery evidence rules extended to `released_unconfirmed`. The 5-minute-after-expiry rule stays only in the manual recovery command.
3. **Owner gone** (restart, deployment, crash; FR-015). The authority records a heartbeat per owner replica (`owners: {ownerId: seenAt}`), written every 10 s while the replica owns a slot. Any replica's sweep fences and releases slots whose owner was not seen for 20 s. The runtime runs one replica in single-revision mode (`min_replicas = max_replicas = 1`), so after a restart it is the new replica's sweep that releases the old replica's slots. A graceful shutdown (SIGTERM) already fences and closes within 10 s; with mechanism 1 these closes now release.
4. **Faster failure detection.** The GPT-Live socket pings every 10 s (was 20 s; timeout stays 5 s). The voice endpoint treats 10 s without any client frame (the browser streams capture audio and pings) as a lost browser connection. The management relay already closes the runtime socket when the browser leaves.

**Worst case per failure** (detection + release ≤ 30 s, SC-001):

| Failure | Detected | Released by | Worst case |
|---------|----------|-------------|------------|
| Voice start fails | at once | close (1) | ≤ 10 s |
| GPT-Live connection lost or failing | ≤ 15 s (ping) or at once (read error) | close (1) | ≤ 25 s |
| End not confirmed by GPT-Live | 5 s after `session.close` | close (1) | ≤ 10 s |
| Model call fails | at once | close (1) | ≤ 10 s |
| State storage briefly unavailable | at once | close (1); if the release write fails, sweep (2) | ≤ 25 s |
| Browser connection lost | at once (close) or ≤ 10 s (silence) | close (1) | ≤ 20 s |
| Restart or deployment | SIGTERM | shutdown close (1); otherwise heartbeat (3) | ≤ 10 s; ≤ 25 s after the last heartbeat |
| Failure during cleanup | at once | sweep (2) | ≤ 25 s |

**Safety (FR-018)**: a released slot is gone from the authority. Any later write by the failed session fails with `session_stale`, and its local fence stops new work, so it cannot use the slot again. Limits stay: one test per manager, 5 slots.

**Authority write rate**: heartbeats (≤ 1 per replica per 10 s) plus idle renewals (R8, ≤ 1 per voice slot per 10 s) stay below about 1 write per second at the slot limit. ETag conflicts are retried as today (4 attempts) and counted in the load test.

**Alternatives considered**: a force-clear operator endpoint (rejected: still needs an operator, FR-015); releasing at once without closing GPT-Live (rejected: the voice service would keep a session the runtime no longer tracks).

## R8: Idle time only while the caller is expected to respond

**Decision**: the voice session tracks whether the caller is expected to respond:

- **Busy**: a delegation is in flight, GPT-Live output arrived within the last 0.5 s, or the browser has unplayed output (`pending_bytes > 0`), or a greeting or goodbye is being produced.
- **Listening**: otherwise.

The idle clock restarts on caller speech (as today) and on each change from busy to listening (`admission.renew_idle`). While busy, the runtime renews the idle clock every 10 s, so the authority's `idleExpiresAt` never passes during a wait or an answer. The minimum idle limit is 30 s, so a 10 s renewal is always ahead of it. `lastUserAt` keeps its name in the authority and now means "idle clock start" (documented). Text sessions are unchanged.

**Alternative considered**: enforcing idle only locally and dropping the authority's idle deadline (rejected: every admission gate and the recovery rules rely on it).

**Correction (2026-12-07, T101 on int, T113)**: no idle goodbye ever came, because GPT-Live streams output audio in real time for the whole call, silence included. A probe in the int runtime container counted 10 output audio deltas (24 000 samples) every second through 40 s of silence after one greeting sentence, with sample peaks of 0 to 34 against thousands in speech. Output that arrived and unplayed output were never zero, so the session never listened. Only **audible** output now counts: an audio delta with a sample of at least 256 (`AUDIBLE_PEAK` in `api/voice.py`) feeds the busy state, the greeting timing and goodbye delivery, and the unplayed-output check counts only audible bytes (`pending_audible_bytes`, `retained_audible_bytes`). All audio is still played.

## R9: Graceful server-side end of a voice session

**Decision**: a new slot phase `closing`, between `active` and `ending`.

| Reason | Starts when | Must end by (`closeBy`) |
|--------|-------------|-------------------------|
| `inactivity` | the idle limit is reached while listening (from 2026-12-07: 3 s before it, see the T101 note in R14; kept by the requester, FR-020 outcome note) | idle limit + 15 s, never after `expiresAt` (FR-020) |
| `time_limit` | `expiresAt` − 25 s | `expiresAt` − 1 s |
| `other` | the conversation hits its hard limit (`conversation_context_limit`), or `authExpiresAt` − 25 s comes first | the limit − 1 s, or `authExpiresAt` − 1 s |

**Steps** (`services/session_end.py`, new):

1. `admission.begin_closing(reason, closeBy)` writes `phase: "closing"`. No new delegation or work starts, except the goodbye.
2. Caller audio is no longer forwarded to GPT-Live (frames are still credited, so the browser does not stall). The goodbye therefore cannot be interrupted, and speech no longer resets the idle clock (edge cases).
3. For `time_limit`, an open wait is cancelled: its remarks and background sound stop (`WaitFeedback` cancelled with reason `closing`), and the goodbye instruction says the request could not be finished in this call. An answer that arrives later is dropped by the agent epoch.
4. A `lifecycle` handover to the Goodbye agent is recorded (quiet, as in feature 007).
5. **The Goodbye agent writes the goodbye** with a 5 s budget (FR-021). It gets the shared history, its own instructions, no tools, and an application note: the reason, "say a short goodbye of at most two sentences", and, if a request was cancelled, that it could not be finished.
6. **Fallback**: if no goodbye text exists after 5 s, the runtime appends a fixed guidance instead: "End the call now: thank the caller and say goodbye in one short sentence, in the language of the conversation." GPT-Live speaks it in the current language (Q7).
7. The text is appended as commentary (like the greeting). The goodbye counts as **delivered** when GPT-Live output for it arrived and the browser has played everything (`pending_bytes == 0` for 0.5 s).
8. The runtime then closes normally: GPT-Live `session.close`, `ended` with `code` `inactivity`, `time_limit` or `ended_by_server`, and release (R7).
9. If `closeBy` comes first, the session ends at `closeBy` and the goodbye is recorded as not delivered (edge case).

A broken voice connection skips all of this (FR-023). Restarts and deployments also skip it (Q6, R7.3).

**Budget check**: 5 s to write + about 10 s to speak two short sentences fits both the 15 s inactivity grace and the 25 s time-limit lead. P3 measures it.

**Alternative considered**: GPT-Live writing the goodbye itself from an instruction (rejected: the spec requires the Goodbye agent of the published configuration; the instruction is kept only as the fallback).

## R10: Feedback while the caller waits

**Decision**: a `WaitFeedback` scheduler per voice delegation (`services/wait_feedback.py`, new):

| Time since the delegation | If no answer output yet |
|---------------------------|-------------------------|
| 0 s | the existing quiet note (thinking) |
| 2.5 s | the first spoken remark |
| every 10 s after the last remark | another remark (Q4) |

- **How a remark is spoken**: the runtime appends commentary guidance, and GPT-Live speaks it in the conversation's language (Q7, FR-025). Guidance comes from a closed list of application-authored cues that rotate ("let the caller know you are still on it", "say you are checking the details", …). Each cue says: one short sentence, different wording from your earlier remarks, no results or promises. No caller text is copied into it.
- **Agent progress counts**: a `still_working` report from the agent is spoken as today and restarts the 10 s timer, so remarks do not pile up.
- **Never over speech**: a remark due while the caller is speaking or GPT-Live is speaking words waits until both are quiet. GPT-Live counts as speaking words while an output transcript delta arrived in the last 0.5 s. Output audio without a transcript, such as the waiting sound (R11), does not count, so a remark is appended over it.
- **End of the wait**: the first output of the answer, a failure or cancellation (FR-028: the existing failure line is spoken), the work budget (30 s), or the start of `closing`.
- **An answer right after a remark** (added on 2026-12-03 after the first P4 attempt on int): an answer appended 0.34 s after a remark cue was never spoken; GPT-Live said the remark and then kept telling the caller it was still checking. The answer therefore waits until a remark sent before it has been spoken: until its output transcript has been quiet for 0.5 s, or 2 s without any words, at most 8 s after the remark and never past the work budget.

With the waiting sound in use, it fills the gaps (FR-024: ≤ 5 s of silence). Without it, the gaps between remarks are at most 10 s. P3 confirms that the first remark starts within 5 s and that the wording varies. The waiting sound was removed after P4 (R11), so the gaps of up to 10 s apply.

## R11: Waiting sound in the voice prompt

**Decision** (analysis of 2026-11-28): the background sound is **only an instruction in the existing GPT-Live voice prompt**. There is no audio file, no Test page sound, no setting, no sound cue from the runtime and no transcript filtering. If the voice model does not handle it well, the instruction is removed and the feature is dropped.

- **The instruction**: one sentence added at the end of the shipped voice instructions, the GPT-Live prompt (`VOICE_INSTRUCTIONS` in `services/modality_defaults.py`, byte-equal with management `services/default_prompts.py`). The voice platform rules are not used: they go to the text agents, which write words only.

  > Waiting sound: while you wait for the result of a request you handed to the application, fill the pauses between your remarks with a soft, quiet, wordless background sound, such as gentle keyboard typing or a calm office hum. Never say words while making it, and stop at once when the caller speaks or the result arrives.

  On 2026-12-03 the first P4 attempt on int heard no sound. At the requester's request the sentence was made more specific (one sound, clearly audible, from the handover until the result, resumed after each remark) before P4 is repeated:

  > Waiting sound: from the moment you hand a request to the application until its result arrives, keep a background sound going whenever you are not speaking: the soft but clearly audible sound of steady keyboard typing, like someone looking up the answer. Start it right after the handover and resume it after each remark. Never say words, syllables or the name of the sound while making it. Stop it at once when the caller speaks or the result arrives.

  Editors who replace the voice instructions decide whether to keep it (FR-027).
- **What the runtime does**: nothing beyond the remarks of R10. The waiting sound counts as GPT-Live output, so the voice session stays busy while it plays (R8).
- **Check (P4, listening on int)**: after the deployment, listen with loudspeakers during five waits of about 25 s, in English and in German. In two of them, speak over the sound. It stays only if all of the following hold:
  - the sound is soft and wordless in 5 of 5 waits;
  - no sound text appears in the Test page transcript;
  - it stops within about 1 s when the answer starts and when the caller speaks;
  - no caller transcript appears while the caller is silent.

  Otherwise the sentence is removed from both prompt files and their tests, the docs say the sound is not available, and the result is recorded under R14 and in the spec (FR-026).
- **Outcome (2026-12-05): removed.** P4 failed with both sentences. With the first, no sound was heard (2026-12-03). With the second, deployed on 2026-12-04 (`sha-eb0041ee`), GPT-Live no longer heard the caller: in 9 voice tests the greeting was spoken but no caller transcript and no delegation followed. With the sentence deleted from the published voice instructions, the microphone worked again at once. The sentence is removed from both prompt files; the tests now guard that the shipped voice instructions ask for no waiting or background sound. FR-026 has the outcome note; the waits give only the spoken remarks.

**Alternatives considered** (rejected by the requester: prompt only, no engineering workaround):

- sound generated by the Test page;
- an editor setting in configuration 2.4.0;
- runtime sound cues with operator settings and transcript filtering;
- audio files.

## R12: Observability

New closed-set, content-free events (FR-029); details in [contracts/observability.md](contracts/observability.md):

- `test.slot` `released`: the failure category, measurement `slot_release_seconds`, and `unconfirmed` (bool).
- `test.session.end`: the reason (`inactivity`, `time_limit`, `other`) and the goodbye (`delivered`, `fallback`, `not_delivered`).
- `test.wait`: measurement `wait_seconds`, measurement `first_remark_seconds`, `remarks` (count, capped at 10), and the end reason. The runtime does not know when the voice model makes the waiting sound, so no sound field is recorded.

New alert: **slot release above 30 s**, firing when any `slot_release_seconds > 30` appears in 15 minutes. It has an owner and a runbook section in `docs/runbooks/monitoring.md`. **Delivery evidence** (Constitution VII, analysis G3): the alert uses the existing action group, whose delivery was shown for representative failures in earlier features. Its query is run on int against the real `test.slot` events of the acceptance runs, and both facts are cited in the acceptance record.

## R13: Probes

| Probe | When | Question | Decision it confirms |
|-------|------|----------|----------------------|
| P1 | right after the int apply of the model change | Does `gpt-6.2-sol` accept today's calls unchanged: Responses API, `reasoning.effort = "low"`, function tools, handoffs, `max_output_tokens`, `store=false`? First-token latency vs the 6.1 baseline (`backend_first_text_seconds` p50 3.1 s, p90 11.6 s)? | R1; rollback if refused |
| P2 | first implementation step, on a branch | Python 3.15: lock, Alpine image builds and all CI jobs on GitHub runners | R2; per-application fallback to 3.14 |
| P3 | after the voice changes reach int | Remark cue to speech start (target ≤ 2.5 s, so the first remark is within 5 s); wording varies in English and German; goodbye write + speech time (target ≤ 15 s) | R9, R10 timing constants |
| P4 | int acceptance, after the deployment (manual listening) | Does the voice prompt's waiting-sound instruction work: soft and wordless in 5/5 waits, no sound text in the transcript, stops within about 1 s on the answer and on caller speech (spoken over in 2 of 5), no caller transcript while silent, in English and German? | R11: keep the instruction, or remove it and drop the sound |

The scripts live in `code/tools/scripts/probes/` (synthetic content only) and run as in feature 007. Results are recorded under R14 below.

## R14: Probe results

Filled in during implementation. The acceptance results are in the
[acceptance record](../../docs/acceptance/allegro-platform-hardening.md).

- **P2 (Python 3.15 on GitHub runners), 2026-12-01: passed.** Every CI job of PR #74 passed on the final run
  46542644858 (Windows and Ubuntu native checks, Linux image health and browser smoke, Terraform, end-to-end),
  and again on `main` (run 46544629438). Both Alpine images build on `python:3.15.2-alpine3.24`; no compiled
  dependency lacked a cp315 musllinux wheel, so no application fell back to 3.14. The first run found HIGH
  findings in the base image's bundled `pip`; the images now remove it (see [security](../../docs/security.md)).
- **Deployment (T094 step 2), 2026-12-01.** Images `sha-1500117f06a4155f6ca4fa429900a6e266a169b3` (Publish
  Images run 46544629333). The first plan (run 46547401258) was refused because the delivery script blocked
  the planned replacement of the text deployment; PR #76 allows exactly that replacement. Terraform App
  Environment run 46554310088 planned 30 changes and applied them in one apply, the model change included.
  The environment check passed every check, including `images-running`, `model-access` and the functional
  journey (text reply and speech session with caller audio on `gpt-6.2-sol`). Before the deploy the owner
  confirmed that no community of the published int configuration had a blank description.
- **P1 (`gpt-6.2-sol` compatibility), 2026-12-01: passed, model kept.** Run in the int runtime container
  (revision `ca-caller-int-runtime--0000039`, owner-approved `az containerapp exec`, runtime managed identity,
  probe files from commit `6cdf671` checked by SHA-256 and removed afterwards). 10 of 10 streamed Responses
  calls with low reasoning effort, one function tool, one handoff tool, `max_output_tokens` and `store=false`
  were accepted, 0 errors. First output p50 0.834 s and p90 1.134 s, against the `gpt-6.1-sol` baseline of
  3.1 s and 11.6 s. No rollback.
- **Deployment identity**: the workflows sign in with the subject
  `repo:marvinbuss@34542414/caller-ai@1430241032:environment:int`, which carries the owner and repository IDs,
  and the deployment identity is a user-assigned managed identity. `Set-DeploymentFederation.ps1` was corrected
  for both before the rename (see the research table above).
- **Second deployment and the rename, 2026-12-01.** OSV published two HIGH `react-router` advisories for
  8.4.0 the same day; the management frontend now pins 8.5.2 (PR #77). The owner-approved credential
  `marvinbuss-allegro-environment-int` was added (T107) and the repository renamed to `marvinbuss/allegro`
  (T108; repository and owner IDs unchanged). From the renamed repository, CI (run 46693860390) and the image
  build (run 46693860517) on `main` passed, and Terraform App Environment run 46694841728 signed in with
  `repo:marvinbuss@34542414/allegro@1430241032:environment:int`, applied images `sha-4a68de4…` (27 changes,
  as in the earlier image deployments) and passed the environment check, functional journey included
  (T109). The old credential `marvinbuss-caller-ai-environment-int` was then removed (T110).
- **P3 first run, 2026-12-01: timing not measured, rerun needed.** Owner-approved, in the int runtime
  container (revision `ca-caller-int-runtime--0000040`), `--delays 5,15,25 --languages en,de --goodbye`, probe
  files from `7528faf` checked by SHA-256 and removed afterwards. 6 waits and the goodbye ran with 0 errors;
  0 of 12 remarks repeated the previous one word for word; 5 of 6 remarks in the German sessions were judged
  German. The timings are not valid: GPT-Live streamed audio throughout every wait (the waiting sound), so the
  probe, which timed speech by audio, saw 0 s cue-to-speech latency and held every remark and both goodbyes
  open to its window limit (20 s and 15 s). The runtime already times remarks by the transcript; the probe now
  does the same and is run again for T098. For P4 (T099): the sound played through every wait, including after
  the remarks and the goodbye.
- **P3 rerun, 2026-12-01: passed, constants kept.** Same container and options, probe files from `577beee`
  (PR #80, timing by transcript) checked by SHA-256 and removed afterwards; 0 errors. Cue to first spoken word
  0.50 to 0.77 s for all 12 remarks (target 2.5 s); the first remark started at 3.0 to 3.2 s in 6 of 6 waits
  (limit 5 s); later remarks followed every 10 s (13.0 to 13.2 s, 23.2 to 23.3 s). 0 of 12 remarks repeated
  word for word. 5 of 6 remarks in the German sessions were judged German by the probe's word list; the sixth
  (15 s wait, second remark) was not, and the transcript is not kept, so its language is unknown. The written
  goodbye was spoken within 4.5 s and the fallback goodbye within 1.5 s (limit 15 s). `FIRST_REMARK_SECONDS`
  and the goodbye note stay unchanged.
- **Third deployment, 2026-12-03.** OSV and Trivy reported three new findings on 2026-12-01 and 2026-12-02:
  `ws` 8.21.3 (HIGH, overridden to 8.23.0, PR #79), `minimatch` 10.2.6 (Moderate, second owner-approved
  exception) and BusyBox 1.37.0-r31 in the Python base (HIGH, upgraded to 1.37.0-r32, PR #81). Images
  `sha-45970809…` (Publish Images run 46871951991; Foundation CI run 46871951968 passed) were pinned (PR #82)
  and Terraform App Environment run 47001841219 applied them (27 changes, as in the earlier image
  deployments). Every check of the environment check passed, functional journey included, except the alert
  test, which was skipped; runtime revision
  `ca-caller-int-runtime--0000041`, management revision `ca-caller-int-management--0000040`.
- **First T099/T102 attempt, 2026-12-03: failed.** One voice test at 18:25 to 18:28 UTC. The follow-up
  request's answer came 2.8 s after the delegation, 0.34 s after the first remark cue, and was never spoken;
  GPT-Live kept saying it was still checking and delegated nothing more. No waiting sound was heard. Fixes:
  the answer hold after a remark (T111, R10) and, at the requester's request, a more specific waiting-sound
  sentence (T112, R11), deployed with images `sha-eb0041ee…` (PR #83 and #84; Terraform App Environment run
  47327293063, 2026-12-04).
- **P4, 2026-12-05: failed, waiting sound removed.** With the more specific sentence GPT-Live no longer heard
  the caller: 9 voice tests on 2026-12-04 had a greeting and no delegation, and one stopped on
  `playback_credit_exhausted`. Deleting the sentence from the published voice instructions made the
  microphone work again. The sentence is removed from the shipped voice instructions (R11, FR-026 outcome
  note); T099 is closed as failed with the sentence removed.
- **T102 waits, 2026-12-07: passed.** Images `sha-7bdb6565…` (no waiting sound), one voice test at 01:01 to
  01:04 UTC: three requests, the third in German. Waits of 11.4, 2.9 and 3.2 s, each with its first remark
  at 2.5 s; every answer spoken (the answer hold of T111 held the second and third for about 2 s); German
  remarks and answer in German. No wait reached 12.5 s, so the 10 s repeat is covered by P3.
- **First T101 attempt, 2026-12-07: idle goodbye failed.** With the idle timeout at 30 s the call stayed
  open after the answer (01:08:24 UTC) until the tester stopped it at 01:13:10; no server-side end had ever
  happened on int. A probe in the runtime container showed GPT-Live streaming silent output audio all call
  long, so the session never listened (R8 correction, T113).
- **Second T101 attempt, 2026-12-07: idle goodbye failed again, differently.** With the T113 fix (images
  `sha-361a99ea…`, runtime revision `--0000044`) the calls now went idle, but ended at the idle limit without a
  goodbye: one at 11:22:16 UTC on `live_unavailable`, one at 11:25:39 on `session_expired`, each about 45 s
  after the last answer. On int the clock skew is 1 s, so every admission gate refuses from 1 s before the idle
  limit, exactly when the idle goodbye was due (`INACTIVITY_LEAD` 1 s); the open microphone's next audio
  frame hit a refusing gate before the closing write landed. The idle goodbye now starts 3 s before the idle
  limit (T114); the tests had run with a skew of 0.
- **Third T101 attempt, 2026-12-07: idle goodbye passed.** Images `sha-3d585e3a…` (Terraform App Environment
  run 47892557523, runtime revision `--0000045`). Idle timeout 30 s, one voice question, then silence: the wait
  (5.8 s, one remark at 2.5 s) had no goodbye, and the idle goodbye began at 18:57:34 UTC. `test.session.end`:
  `inactivity`, goodbye `delivered`, `goodbye_seconds` 7.0. The owner heard the whole goodbye. The owner waived
  the time-limit run (a manual 10-minute call) in favor of an automated voice caller in a later feature; the
  integration tests cover it.
- **Complete, 2026-12-07.** P1 to P4 and the acceptance tasks T100 to T104 are recorded; P4 failed and the
  waiting sound was removed.

## R15: Rollout

- **Order**: management first (it accepts the new `ended` codes, and the old one), then the runtime, as in feature 007. Both images come from the same commit through the existing workflow.
- **Authority 1.1.0**: the new runtime writes `schemaVersion: "1.1.0"`, which an older runtime cannot read. The deployment is done with no test active; a restart ends active tests anyway (Q6). The runtime revision is replaced in one step (single-revision mode), so old and new replicas never share the authority for long.
- **Runtime rollback** (analysis of 2026-11-28): with no test active, an operator deletes the authority item `browser-test-authority-v1` manually in the Azure portal: Cosmos DB account of the environment → Data Explorer → the authority container → the item with id and partition key `browser-test-authority-v1`. Then the operator deploys the older image, and the older runtime recreates the item empty (`initialize`).
  - **Runbook**: `docs/runbooks/scaling.md` documents the preconditions (no slot in the item), the exact steps, the verification (the older runtime starts a test) and the owner (the platform owner).
  - **Constitution**: Principle VIII requires a reviewed script for administrative steps outside Terraform and has no exception path. It is therefore amended (constitution 2.3.0), as a separate constitution update with `/speckit-constitution` and maintainer approval, adopted before implementation starts. The new paragraph allows a one-time manual data-plane step during a rollback, when the rollback runbook documents its preconditions, exact steps, verification and owner.
- **Model**: in the same infrastructure apply as the runtime settings, followed by P1.
- **Rename**: after the code is merged and deployed (R5 order). The verification includes a real int deployment (plan and apply) from the renamed repository (SC-007).
