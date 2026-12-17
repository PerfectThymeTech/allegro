# Workstation state and lifetime

No schema, persistent application data or new registry identifiers. The existing two image names,
historical tag, SHA-256 digests and per-image copy/skip decisions are unchanged.

## Tools environment

`Tools.invocation` depends on the checkout's tools lock and feed choice. A successful hash-checked preparation
for that checkout permits `--no-sync`. Missing preparation, a changed lock or a failed bootstrap requires
preparation again, never an unlocked fallback. Public/CI uses `--locked`.

## Temporary Docker session

`Session.context` covers steps 1–2, `Session.mode` selects one row in step 3 and
`Session.cleanup` is mandatory in step 4. These describe operator state, not new persisted fields.

1. **Capture:** In a scoped shell, remember the original environment, resolve the absolute client directory
   (`DOCKER_CONFIG` or the user's `.docker`), effective context (`docker context show`) and endpoint.
   Keep endpoint and TLS settings; isolate inherited `DOCKER_AUTH_CONFIG` and Buildx state overrides.
   Do not print settings, secrets or endpoint details.
2. **Isolate:** Create a private unique directory outside the checkout. Construct a fresh `config.json`
   with `currentContext`, trusted absolute `cliPluginsExtraDirs` (existing extra directories and the original
   `cli-plugins`) and only the mode-specific settings below. Reference an existing `contexts` store via
   a directory symlink on Unix or a local directory junction on Windows, never copy private keys.
   The built-in default needs no stored context. Verify JSON, effective context, endpoint and plugin
   availability under the temporary `DOCKER_CONFIG`. Stop on a missing prerequisite or config warning.
3. **Use one mode only:**

   | Mode | Storage and allowed operations |
   | --- | --- |
   | Signed, Linux/WSL with Linux CLI | Require verified memory-backed storage, e.g. tmpfs `/dev/shm`, private permissions and `credHelpers: {"ghcr.io":""}`. No automatic `pass` or Secret Service. Stop if unavailable. |
   | Signed, Windows/macOS | Explicit `credsStore` with working `wincred`/`osxkeychain` respectively. Stop if missing; never fall back to a plaintext file. Warn before login that the shared entry can replace the usual GHCR login and logout can remove it. |
   | Anonymous, all platforms | Fresh directory with empty `auths`, `credHelpers: {"ghcr.io":""}`, no `credsStore`, no login or inherited auth. Pull only; abort on failure or credential prompt. |

   For signed use, supply a short-lived credential interactively without echo or via protected stdin, never
   via arguments, source or logs. Check Buildx before preview. See [CLI contract](contracts/copy-cli.md).
4. **Dispose on success, error or cancellation:** Use Bash trap/subshell or PowerShell `try`/`finally`
   with explicit native exit checks. After a login attempt, `docker logout ghcr.io` while still isolated.
   Check for removal warnings and confirm shared helper cleanup; on failure remove the entry via the OS
   and revoke the temporary credential. Never log out from anonymous mode. Detach only the context link
   (non-recursive junction removal); never recurse through it. Delete only the owned temporary directory,
   restore prior settings and stop on cleanup failure. Do not start anonymous checks until cleanup succeeds.
