# Image publishing

Both applications run from public images in GitHub's container registry. This guide covers tags, immutability,
the scans, making the packages public, rolling back and the retention rule.

| Image | Source | Address |
|-------|--------|---------|
| Runtime | `code/backend/Dockerfile` | `ghcr.io/perfectthymetech/allegro/runtime` |
| Management | `code/management/Dockerfile` | `ghcr.io/perfectthymetech/allegro/management` |

The packages belong to the `PerfectThymeTech` organization, which owns the repository. Before the repository
moved there, the images were published under the former owner's `marvinbuss` account (the old path).
The workflow token of a repository can only write packages its own organization owns, so publishing to the old path
failed after the move (feature 098). Tags published under the old path stay there unchanged; the tag that int
pinned until 2026-12-28 was copied once to the new path (see [One-time copy of the int tags](#one-time-copy-of-the-int-tags)). The `images`
workflow sets the package path itself and is guarded by the repository ID (see
[Renaming the repository](terraform-delivery.md#renaming-the-repository)).

Nothing environment-specific is built into an image. Environments differ only in the settings the deployment
gives the containers (see [Application live mode](application-live-mode.md)).

## Tags and immutability

Every published image has the immutable tag `sha-<40 hex>` (the commit) and, for a release tag `v<major>.<minor>.<patch>`,
the tag `v<semver>`. A tag is published once and never overwritten. Before building, the workflow checks that
the tag is free with `verify_published_images.py --operation tag-free`; an existing tag stops the run.
A release adds its version to the image that `main` published, so both tags have the same digest.
Never move a release tag to another commit: publish a new version instead.

Runs for the same commit wait for each other, so two of them never write the same tag. A release that you push
while `main` still publishes the commit waits for it. Only one run can wait: if a third run for the same commit
starts, it replaces the waiting one, which GitHub shows as canceled. Run the canceled one again. A run that has
started is never canceled, and runs for different commits don't affect each other.

## The workflow

The [images workflow](../../.github/workflows/images.yml) runs on a push to `main`, on a `v*` tag and manually.
A tag `v<major>.<minor>.<patch>` is a [release](#release-a-version). In every other run, for each image it:

1. checks that the tags are free;
2. builds the image from the repository's Dockerfile;
3. scans the built image with the digest-pinned Trivy for secrets and HIGH or CRITICAL vulnerabilities; a
   finding stops the run before anything is published;
4. signs in to the registry with the workflow token (`packages: write`, nothing else) and pushes the tags;
5. proves the image can be pulled **without credentials** with `--operation anonymous-pull`;
6. prints the digest of every tag in the job summary (`--operation digest`).

All actions are pinned by commit. The workflow has no delete or prune step.

## Release a version

Push the tag `v<major>.<minor>.<patch>` on a commit of `main` whose images are published. The release builds
nothing. For each image it:

1. looks up both images with `--operation release-check` and stops before writing if one of them can't get the
   version;
2. pulls the published image by its digest and scans it with the same rules as above;
3. adds the version to that digest;
4. repeats the anonymous pull and the digest report for both tags, and fails if their digests differ.

An image that already has the version with the right digest stays as it is, without a new scan. So a release
can be run again at any time.

| A release fails with | What to do |
|----------------------|------------|
| `published_image_commit_missing` | Publish the commit from `main` first, then run the release again |
| `published_image_tag_exists` | The version belongs to another image. Leave it and release a new version |
| `published_image_lookup_failed` | The registry gave no clear answer. Run the release again |
| A finding of the scan | Fix it on `main` and release that commit as a new version |
| Any other error, or only one image has the version | Run the release again: it adds only what is missing |
| `published_image_digest_mismatch` | Don't deploy the version. Find out who changed a tag, then release a new version |

## First publication

The first run creates both packages private and pushes its `sha-<commit>` tags; the anonymous pull checks fail
as expected. Open each package's settings in GitHub and make both public. Publish a **new** `main` commit and
confirm both jobs pass their anonymous checks and report their digests before copying the int tags. Do not rerun
the bootstrap SHA: it fails with `published_image_tag_exists`; never overwrite its tags. Making a package public
exposes the image content, so only the scanned application images belong here and the owner approves the decision
once (see [Security](../security.md)).

## One-time copy of the int tags

Until 2026-12-28 int pinned a tag (`sha-3d585e3ad303d7553d425da22de721312fb3670e`) published before the move.
It stays the way back to the previous version. Both images
have already been copied to the new path with their original digests. For verification, preview only:
expect `skip` for both images. Investigate any other result; **do not rerun `--apply`** for this check.
The tag stays the same, but the repository changes. Do not deploy int until both images can be
pulled from the new path and both digests are verified.

- **Owner and rights**: a maintainer needs read access to the old `ghcr.io/marvinbuss/caller-ai` images and
  both new packages for preview. Only an actual copy requires write access to both new packages.
- **Preconditions**: both new packages are public and a new-main-commit publication has passed both anonymous
  checks and reported both digests (see [First publication](#first-publication)). Ensure exclusive control of
  both pinned destination tags throughout the copy and stop other publishers of these tags. Stop the copy if
  exclusivity cannot be ensured: GHCR does not provide an atomic create-if-absent operation.
- **Inputs**: the script fixes the two image names and the historical int tag above; confirm they match the
  `code/infra/environments/int/int.tfvars.json` of the last version that pinned this tag. Run from the repository root with Docker Buildx.

### Choose one tools environment before signing in

**Package mirror (outside CI):** Configure the Git-ignored `code/.local/feeds.toml` as described in
[Public and Local Feeds](../development-setup.md#public-and-local-feeds). Set `UV_DEFAULT_INDEX` under
`[environment]` to the approved mirror URL. Shell variables take precedence, but setting `UV_DEFAULT_INDEX`
alone does not select mirror preparation. The lock names public PyPI, so a direct `--locked` run with a
mirror can fail with “index … is no longer configured”.

Follow [Locked Python Preparation](../development-setup.md#locked-python-preparation) for this checkout:

```text
uv run --no-project --python 3.14.10 python code/tools/scripts/ci.py prepare
```

This installs hash-checked dependencies from the checked-in locks through the mirror. It also prepares
the applications and Terraform. A fresh Terraform download requires x86-64 Windows or Linux (including
WSL), not native macOS. **Stop if preparation fails.** Fix the setup on a supported host and repeat
preparation after checkout or lock changes. Only then use `--no-sync` to reuse the prepared tools
environment. Never rewrite the locks or install unlocked dependencies to get past an error.

**CI or the public index:** Use `--locked` instead. No mirror preparation is needed.

### Temporary Docker sign-in

Load **one** function below in an interactive terminal. Use the default signed mode for
[preview and copy](#preview-and-copy) and a separate invocation for [anonymous pulls](#anonymous-pulls).
For rollback, load the function and go directly to anonymous mode; do not sign in.
An empty `DOCKER_CONFIG` can hide both Buildx and the selected context. These functions build a new
configuration and expose only trusted plugin directories. The built-in `default` context works without
an existing `.docker` directory. Named contexts require the original `contexts` directory, which the
functions link into the temporary configuration. Never copy the normal configuration, registry entries
or private keys. Keep `DOCKER_CONTEXT`, `DOCKER_HOST` and TLS settings intact. If using client
certificates, set `DOCKER_CERT_PATH` to their original absolute directory first. Use a private local
temp location outside the checkout and disable tracing and recording.

**Signed mode on Windows and macOS:** The shared OS credential helper can replace your usual
`ghcr.io` sign-in at login and remove it at logout. Be prepared to sign in again later.
Stop if the helper isn't working; never fall back to a disk file.

**Signed mode on Linux and WSL:** Use the Linux CLI and verified memory-backed storage only.
The nonempty `credHelpers` map with an empty GHCR suffix prevents Docker from automatically selecting
`pass` or Secret Service. This relies on Docker CLI 28.0.4 behavior; confirm equivalent behavior on
other versions. The unencrypted file warning is expected **only** on the private tmpfs.

In either mode, **stop** on a configuration warning or a context or endpoint mismatch. The functions
stop on any stderr from context or endpoint checks, the signed Buildx check or anonymous pulls, even
on exit zero. This includes benign diagnostics. They keep stderr in the private temporary directory
until cleanup, separate from stdout. Discard any digest from a failed step.

In signed mode, `docker buildx version` must exit zero, write nothing to stderr and display a
nonblank version before the username prompt. Otherwise, stop. Fix the configuration or trusted
plugin paths, install Buildx if needed and
repeat the check by rerunning the session. Never retry the registry operation to diagnose a missing plugin.
Enter your GitHub username, then your own short-lived credential only at Docker's hidden password
prompt, never in a command, file or log. Cancel with Ctrl+C on any unexpected prompt.

**After every sign-in attempt**, including cancellation, check logout output for removal warnings even on exit
zero. Confirm the temporary directory is gone, your original context is active and the GHCR entry is
absent from Windows Credential Manager or macOS Keychain. If cleanup failed or the terminal was killed,
stop, remove any remaining entry through the OS, revoke the temporary credential and finish cleanup
before any anonymous check. Detach only the junction or symlink before deleting the owned directory;
never recurse into the original context store.

#### Windows (PowerShell 7.4 or newer)

Use a local NTFS temp directory under your private profile and a local context store. Signed mode
requires `wincred` on `PATH`. The `finally` blocks restore the environment even if logout fails.

```powershell
function Invoke-IntDocker([scriptblock]$Work, [switch]$Anonymous) {
    $ErrorActionPreference = 'Stop'
    $PSNativeCommandUseErrorActionPreference = $true
    $base = $env:DOCKER_CONFIG ? $env:DOCKER_CONFIG : "$HOME\.docker"
    $original = $ExecutionContext.SessionState.Path.GetUnresolvedProviderPathFromPSPath($base)
    function Invoke-CheckedDocker {
        $diagnostics = Join-Path $tmp 'stderr'
        docker @args 2> $diagnostics
        if ($LASTEXITCODE -or (Get-Item -LiteralPath $diagnostics).Length) {
            throw 'Docker failed or wrote to stderr'
        }
    }
    $dirs = @()
    $source = Join-Path $original 'config.json'
    if (Test-Path -LiteralPath $source) {
        $profileConfig = Get-Content -LiteralPath $source -Raw | ConvertFrom-Json -AsHashtable
        $dirs += @($profileConfig.cliPluginsExtraDirs | Where-Object { $_ })
    }
    $dirs += Join-Path $original 'cli-plugins'
    foreach ($dir in $dirs) {
        if (![IO.Path]::IsPathFullyQualified($dir)) { throw 'Use absolute plugin paths' }
    }
    $config = @{ cliPluginsExtraDirs = $dirs }
    if ($Anonymous) {
        $config.auths = @{}
        $config.credHelpers = @{ 'ghcr.io' = '' }
    } else {
        docker-credential-wincred list | Out-Null
        $config.credsStore = 'wincred'
    }
    $saved = @{}
    foreach ($name in 'DOCKER_CONFIG','DOCKER_AUTH_CONFIG','BUILDX_CONFIG','BUILDX_BUILDER') {
        $saved[$name] = [Environment]::GetEnvironmentVariable($name)
    }
    $attempted = $false
    $tmp = [IO.Directory]::CreateTempSubdirectory('int-docker-').FullName
    try {
        $link = Join-Path $tmp 'contexts'
        $context = Invoke-CheckedDocker context show
        $endpoint = Invoke-CheckedDocker context inspect --format '{{json .Endpoints.docker}}'
        if (!$context -or !$endpoint -or $endpoint -eq 'null') { throw 'Missing Docker context' }
        $config.currentContext = $context
        if ($context -cne 'default') {
            $store = Join-Path $original 'contexts'
            if (!(Test-Path -LiteralPath $store -PathType Container)) {
                throw 'Missing Docker context store'
            }
            New-Item -ItemType Junction -Path $link -Target $store | Out-Null
        }
        $file = Join-Path $tmp 'config.json'
        $config | ConvertTo-Json | Set-Content -LiteralPath $file -Encoding utf8NoBOM
        $savedConfig = Get-Content -LiteralPath $file -Raw | ConvertFrom-Json -AsHashtable
        if ($Anonymous) {
            if ($savedConfig.ContainsKey('credsStore') -or $savedConfig.auths.Count -ne 0 -or
                $savedConfig.credHelpers['ghcr.io'] -cne '') { throw 'Invalid anonymous configuration' }
        } elseif ($savedConfig.credsStore -ne 'wincred') {
            throw 'Invalid temporary Docker configuration'
        }
        $env:DOCKER_AUTH_CONFIG = $env:BUILDX_CONFIG = $env:BUILDX_BUILDER = $null
        $env:DOCKER_CONFIG = $tmp
        if ((Invoke-CheckedDocker context show) -cne $context -or
            (Invoke-CheckedDocker context inspect --format '{{json .Endpoints.docker}}') -cne $endpoint) {
            throw 'Docker context changed'
        }
        if (!$Anonymous) {
            $version = (Invoke-CheckedDocker buildx version) -join "`n"
            if ([string]::IsNullOrWhiteSpace($version)) { throw 'Missing Buildx version' }
            $version
            $user = Read-Host 'GitHub username'
            if (!$user) { throw 'Missing username' }
            $attempted = $true
            docker login ghcr.io --username $user
            if ($LASTEXITCODE) { throw 'Login failed' }
        }
        & $Work
        if ($LASTEXITCODE) { throw 'Command failed' }
    } finally {
        try {
            if ($attempted) { docker logout ghcr.io }
        } finally {
            try {
                if (Test-Path -LiteralPath $link) { [IO.Directory]::Delete($link) }
                Remove-Item -LiteralPath $tmp -Recurse -Force
            } finally {
                foreach ($name in $saved.Keys) {
                    [Environment]::SetEnvironmentVariable($name, ($saved[$name] ?? [NullString]::Value))
                }
            }
        }
    }
}
```

#### Linux, WSL and macOS (Bash)

Use Bash with Python 3. For signed sessions on Linux/WSL, stop if `/dev/shm` isn't tmpfs; don't
substitute `/tmp`. Use a host with swap disabled or encrypted so credentials cannot spill to disk.
On macOS signed mode uses the system Keychain helper. Run the function directly, not in a conditional or `&&`
list (which can disable Bash's error handling). The subshell disables `nocasematch` so `Default`
remains a named context and endpoint comparisons are exact, without changing the caller's settings.

```bash
int_docker() (
    set +x
    set -eu
    shopt -u nocasematch
    umask 077
    mode=signed
    if [[ ${1-} == --anonymous ]]; then mode=anonymous; shift; fi
    original=${DOCKER_CONFIG:-"$HOME/.docker"}
    if [[ $original != /* ]]; then original="$PWD/$original"; fi
    system=$(uname -s)
    case $system in
        Linux)
            if [[ $mode == signed ]]; then
                [[ $(findmnt -n -o FSTYPE -T /dev/shm) == tmpfs ]] || exit 1
                tmp=$(mktemp -d /dev/shm/int-docker.XXXXXXXX)
            else
                tmp=$(mktemp -d "${TMPDIR:-/tmp}/int-docker.XXXXXXXX")
            fi ;;
        Darwin)
            if [[ $mode == signed ]]; then docker-credential-osxkeychain list >/dev/null; fi
            tmp=$(mktemp -d "${TMPDIR:?}/int-docker.XXXXXXXX") ;;
        *) exit 1 ;;
    esac
    attempted=no
    cleanup() {
        status=$?
        trap '' INT TERM HUP
        if [[ $attempted == yes ]]; then docker logout ghcr.io || status=1; fi
        if [[ -L $tmp/contexts ]]; then unlink "$tmp/contexts" || exit 1; fi
        rm -rf -- "${tmp:?}" || exit 1
        exit "$status"
    }
    trap cleanup EXIT
    trap 'exit 1' INT TERM HUP
    checked_docker() {
        if ! docker "$@" 2>"$tmp/stderr" || [[ -s $tmp/stderr ]]; then
            printf '%s\n' 'Docker failed or wrote to stderr' >&2
            return 1
        fi
    }
    context=$(checked_docker context show) || exit 1
    endpoint=$(checked_docker context inspect --format '{{json .Endpoints.docker}}') || exit 1
    [[ -n $context && -n $endpoint && $endpoint != null ]] || exit 1
    if [[ $context != default ]]; then
        [[ -d $original/contexts ]] || exit 1
        ln -s "$original/contexts" "$tmp/contexts"
    fi
    python3 -I - "$original" "$tmp" "$context" "$system" "$mode" <<'PY'
import json, pathlib, sys
original, tmp, context, system, mode = sys.argv[1:]
source = pathlib.Path(original, "config.json")
dirs = json.loads(source.read_text()).get("cliPluginsExtraDirs", []) if source.exists() else []
if not isinstance(dirs, list) or not all(pathlib.Path(d).is_absolute() for d in dirs):
    sys.exit("Use absolute plugin paths")
dirs.append(str(source.parent / "cli-plugins"))
config = {"currentContext": context, "cliPluginsExtraDirs": dirs}
if mode == "signed" and system == "Darwin":
    config.update({"credsStore": "osxkeychain"})
else:
    config.update({"auths": {}, "credHelpers": {"ghcr.io": ""}})
target = pathlib.Path(tmp, "config.json")
target.write_text(json.dumps(config))
if json.loads(target.read_text()) != config:
    sys.exit("Invalid temporary Docker configuration")
PY
    unset DOCKER_AUTH_CONFIG BUILDX_CONFIG BUILDX_BUILDER
    export DOCKER_CONFIG="$tmp"
    actual=$(checked_docker context show) || exit 1
    address=$(checked_docker context inspect --format '{{json .Endpoints.docker}}') || exit 1
    [[ $actual == "$context" && $address == "$endpoint" ]] || exit 1
    if [[ $mode == signed ]]; then
        version=$(checked_docker buildx version) || exit 1
        [[ $version =~ [^[:space:]] ]] || { printf '%s\n' 'Missing Buildx version' >&2; exit 1; }
        printf '%s\n' "$version"
        read -r -p 'GitHub username: ' user
        [[ -n $user ]] || exit 1
        attempted=yes
        docker login ghcr.io --username "$user"
    fi
    "$@"
)
```

### Preview and copy

1. Run the preview **inside** the temporary session. Choose the block for your shell. Both examples
   use the prepared mirror; for CI or the public index replace the `uv` line with the one in step 2.
   Each invocation signs in, runs one command and signs out automatically.

   PowerShell:

   ```powershell
   Invoke-IntDocker {
       uv run --project code/tools --no-sync python code/tools/scripts/copy_int_images.py
   }
   ```

   Bash:

   ```bash
   preview() {
       uv run --project code/tools --no-sync python code/tools/scripts/copy_int_images.py
   }
   int_docker preview
   ```

2. For CI or the public index, use this line **inside** the block above instead of the mirror line:

   ```text
   uv run --project code/tools --locked python code/tools/scripts/copy_int_images.py
   ```

   Preview prints source digests, destination references and planned copy/skip actions without writing
   anything. For each image, record the digest after `@` in `source` and the full `destination`
   reference. Check both results and cleanup before continuing. For read-only verification, require
   two `skip` actions and go straight to step 4.

   - `buildx_unavailable`: the local version check failed or timed out before any lookup. Check Docker
     and plugin discovery in the temporary configuration, then repeat the version check and preview.
   - `inspection_inconclusive: <reference>`: Buildx ran but couldn't confirm the manifest. Check the
     reference, registry availability and read access, then preview again. Never assume the tag is missing.

3. **Authorized future copy only:** Skip this step for read-only verification. Proceed only after a successful
   preview of both images, with write access and exclusive control of both destination tags. Use the same
   environment as the preview. Repeat the block in step 1 with the corresponding line below in place
   of the preview line. Check cleanup again afterwards.

   Prepared mirror:

   ```text
   uv run --project code/tools --no-sync python code/tools/scripts/copy_int_images.py --apply
   ```

   CI or public index:

   ```text
   uv run --project code/tools --locked python code/tools/scripts/copy_int_images.py --apply
   ```

   The script copies missing tags by source digest without wrapping single manifests in a new index. It skips
   matching tags, checks both destination digests and performs anonymous registry checks. Record its verified
   references and digests. A conflict or inconclusive lookup stops preflight without writing either image.
   If a copy or verification fails partway, do not deploy: investigate access, availability or the conflicting
   tag, then preview and rerun. Matching tags are skipped; never overwrite a conflicting tag.
4. After successful sign-out and cleanup, use a clean Docker engine with **no cached image layers**.
   A fresh client configuration does not clear the engine cache. For **both** runtime and management,
   use the exact references from [int.tfvars.json](../../code/infra/environments/int/int.tfvars.json)
   and confirm they match the preview destinations. Follow [Anonymous pulls](#anonymous-pulls) and
   compare the reported digests with the corresponding source digests. Stop on any mismatch.
   Read-only verification ends here; it does not authorize deployment. Only deploy int after both match.
   After deploying, [verify and record every served reference](#verify-the-deployment).

### Anonymous pulls

Load the [temporary Docker function](#temporary-docker-sign-in) for your shell. Use **only** the two
complete references selected by step 4 above or by [rollback](#roll-back), as `repository:tag` or
`repository@sha256:…`. Don't substitute the current int pin for a rollback target.

Run one block below. Anonymous pulls need neither Buildx nor tmpfs. Anonymous mode creates a fresh
private directory, keeps the selected context and plugin paths, clears inherited authentication
and uses empty `auths`, `credHelpers: {"ghcr.io":""}` and
no `credsStore`. An empty directory alone can silently select a shared helper. Never reuse a signed
directory, log in or log out for these pulls. Stop on any configuration warning or credential prompt.

PowerShell:

```powershell
Invoke-IntDocker -Anonymous -Work {
    $runtime = Read-Host 'Complete runtime reference'
    $management = Read-Host 'Complete management reference'
    Invoke-CheckedDocker pull '--' "$runtime"
    Invoke-CheckedDocker pull '--' "$management"
}
```

Bash:

```bash
pull_both() {
    read -r -p 'Complete runtime reference: ' runtime
    read -r -p 'Complete management reference: ' management
    checked_docker pull -- "$runtime" </dev/null || return 1
    checked_docker pull -- "$management" </dev/null || return 1
}
int_docker --anonymous pull_both
```

Record each pull's `Digest:` against its full reference. Stop if either pull fails, a digest is missing
or differs from the expected value, or cleanup fails. Confirm the temporary directory was removed and
the original context restored before returning to the calling step.

## Use a tag in an environment

Copy the `sha-<40 hex>` tag of each image into `app_environment.container_apps` in the environment's
`<env>.tfvars.json`, validate the files, and run `terraform-app-environment`. A digest may be used instead of a
tag. [Verify the deployment](#verify-the-deployment) after the apply.

## Verify the deployment

After the apply, find **Environment check** in the deployment job summary. Require both checks to pass:

- `revisions-healthy` checks the health of each app's latest revision.
- `images-running` compares the full image reference (registry, repository and tag or digest) in the reviewed
  `<env>.tfvars.json` with the app template and every revision receiving traffic. Each app must have at least
  one serving revision, and every serving revision must be active and healthy.

For runtime and management, copy each serving revision's name and full image reference from the passing
`images-running` result's `detail` field into the deployment record. If traffic is split, record each
revision even when the references are identical.

If any check fails, do not declare the deployment complete. Investigate the reported app and reason or
[roll back](#roll-back) if needed.

## One-time follow-up: historical traffic weights

**Pending — owner: deployment maintainer.** Both stable `Single` apps reported integer `100` for the
serving revision. Neither returned historical revisions, so their weights are unverified, not zero.
This is separate from routine image verification. Do not deploy, create a revision or change traffic
for this check.

1. After the next regular authorized deployment stabilizes, identify serving and historical revisions
   from the app's traffic routing and deployment record, independently of revision age and weight.
2. Read every page of the unfiltered `2024-03-01` revision list. Check `properties.trafficWeight`
   for a positive integer on the serving revision and explicit integer `0` on **each** historical
   revision. Record only field presence and values by role, without identifiers, raw responses,
   settings or credentials.
3. If no history is available, leave this pending until a regular deployment provides it. If roles
   or pages are inconclusive, keep it open. For missing or contradictory weights, investigate,
   revise and retest. Never interpret a missing field as zero.

## Roll back

Both apps always go back to the same commit, in one deployment. The console always sends `requestStatus`, and an
older runtime answers it with `settings_not_supported`, so every voice test in Test Lab is refused.

The int deployment maintainer owns the rollback. Use the configuration from the last known-good int deployment
to identify the image for each app; do not assume that a tag exists in both namespaces.

**Limit for the management app:** Once the evaluation setting (`CALLER_EVALUATION_STORAGE`) has been switched on
in an environment ([#273](https://github.com/PerfectThymeTech/allegro/issues/273)), only go back to a management
image that has the [check of socket events](../security.md#malformed-socket-events). An older image can write
pieces of a file that someone is importing to the log, even if the setting is off again. To see whether an image
has the check, search `code/management/management_app/reflex_security.py` for `reflex_event_refused` in the commit
that the image was built from. Until the setting has been switched on once, every earlier image is safe.

While the setting is on, also don't go back to a management image from before
[#480](https://github.com/PerfectThymeTech/allegro/issues/480). It can't read the marked counter of the runs, so it
shows runs but can't start one. If you have to, [switch evaluation off](evaluation.md#switch-it-off) first.

Before you go back to a management image without the
[calls of voice callers in runs](https://github.com/PerfectThymeTech/allegro/issues/513), cancel a run that has
calls on the **Quality** page or let it end. Only its owner can cancel a run on a draft. The old image can't
read a run with calls, so an unfinished one stops every new run. If the newest run of a draft or of the live
version has calls, **Quality** also says there that the storage can't be reached, until the newer image is back
or another version is live. Nothing is lost.

Before you go back to images without the [recorded calls of simulated
callers](https://github.com/PerfectThymeTech/allegro/issues/549), end or cancel recorded calls and runs. The
old console can't read calls and runs that were started
with **Record the calls**, until the newer image is back. Never edit or delete these records. Often it is
enough to switch recording off: the choice disappears, and existing recordings still play and expire.

A management image from before the [Speech and tone
judge](https://github.com/PerfectThymeTech/allegro/issues/373) can't read a stored judge of this type. Once
someone has added one, [switch evaluation off](evaluation.md#switch-it-off) before you go back to such an
image. If the [release gate](platform.md#release-gate-of-the-console) is on, switch it off in the same change,
because the console doesn't start with the gate and without evaluation. Archiving the judge isn't enough,
because its versions stay stored.

1. Select both images of that commit, each with its complete reference (repository and tag or digest):
   - **If the target is available under the new path**, select the app's organization repository from the address
     table above and the target tag or digest. Select that repository even if an earlier rollback left the app
     on the old path. This also works for the migrated int pin after the one-time copy has been verified.
   - **If the target is available only under the old path**, take its repository and tag or digest together
     from the known-good deployment's version of `int.tfvars.json`.
2. Before proposing the rollback, follow [Anonymous pulls](#anonymous-pulls) with both complete references
   selected in step 1. Compare each digest with the deployment record where available.
   Stop if a pull fails or a recorded digest differs. Use those verified references in the reviewed rollback
   change to `code/infra/environments/int/int.tfvars.json`. Keep an app's current repository only if it matches
   the verified reference. Do not revert the publishing workflow, republish old tags, or change either package.
   The published-image verifier intentionally rejects the old path, so use the credential-free pull for those
   references rather than changing the verifier.
3. Run the [protected Terraform app-environment deployment](terraform-delivery.md#what-a-run-does) from `main`.
   Confirm the plan selects the intended image for each app before approving. After the apply,
   [verify the deployment](#verify-the-deployment) against the selected rollback references.

## Retention

Published tags are never deleted or overwritten, and the workflow has no step that deletes or prunes package
versions. A test enforces that no such step exists. If storage or a vulnerable old image becomes a concern,
supersede it with a new tag; removal is a manual maintainer decision outside this workflow.
