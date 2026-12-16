# Publish Images contract

## Dispatch and isolation (FR-004, FR-005, FR-007, FR-010)

Keep `push` to `main`, `v*` tag pushes and `workflow_dispatch`. Ignore
deletion events. Require repository ID `1430241032`. The workflow and
`classify` job each have exactly `contents: read`. `publish` and `release`
each have exactly `contents: read` and `packages: write`. Guard both on
repository ID, classifier success and matching mode. Permit only the two
[organization image paths](../data-model.md). Never delete or prune.

Read `GITHUB_REF` as data. Emit `mode=release` and `version` only for the
anchored `refs/tags/(v[0-9]+\.[0-9]+\.[0-9]+)` match with at most 128
characters in the version (including `v`). On a longer match, fail before
emitting either output; do not fall back to commit publication. The
coordinator independently enforces the same limit. For nonmatches emit
`mode=commit` and no version, including for `v1.2`, prereleases and a branch
named like a version. An absent or invalid classifier output must not select
either publisher. Never interpolate untrusted refs into a shell program.

- Workflow group `images-commit-${{ github.sha }}` covers all jobs.
- Release job group `images-version-${{ needs.classify.outputs.version }}`
  covers both images from first lookup through reporting. Neither group
  cancels running work. No registry checks in the classifier.
- Commit mode retains both matrix contexts and `fail-fast: false`. For each
  image: `tag-free` on `sha-<commit>`, build, verify provenance, pinned local scan, sign in,
  push only that tag, then `anonymous-pull`. Write the digest returned by
  that complete pull to the summary with `verified=yes`. Do not resolve
  the tag a second time for reporting.

**Commit export and proof.** Export `linux/amd64` with the Docker exporter
and push only that platform. Keep Buildx minimal provenance separate from
the image rather than adding an inline attestation index. Before login
require provenance and a local configuration bound to the image, commit,
run and attempt. Match the verified configuration and manifest digest to
the build before uploading a separate, filtered Actions artifact per image.
Use the repository retention default and fail on missing or mismatched
evidence. Do not upload raw metadata or widen permissions.

## Shared publication checks

Decode registry evidence and scanner reports with one strict JSON decoder.
Duplicate keys or nonstandard numbers (`NaN`, `Infinity`, `-Infinity`) at
any depth invalidate the entire document, even in unused metadata.

**Absence (FR-002, FR-005, FR-012).** Use the same verifier rule for both
images and tag forms. Require a successful read of the exact package:
on `main`, a valid `tags/list` response naming the repository; on release,
the readable public commit manifest with a valid digest. Use the same
access context for package evidence and destination lookup. A listing
containing the target blocks publication; omission alone never proves absence.
For `tag-free`, use one 30-second deadline for authorization, listing and
manifest lookup. Stream the token response (64 KiB maximum) and each
registry document (4 MiB maximum). An exceeded limit is inconclusive.
Only a destination manifest 404 with one `application/json` content type,
no digest header and just an `errors` array containing one `MANIFEST_UNKNOWN`
error (optional string message and detail) means free. Manifest fields or
conflicting types make the response inconclusive, including on readback.
A 200 means taken, even if equal.
Reject 401/403, bare or ambiguous 404s, unknown repositories, malformed
responses, redirects, timeouts and other inconclusive results.
Never interpret an ambiguous 404 as a missing source or a free destination.

Stop the affected commit job before building or the whole release before
writing. For a new unreadable package, the runbook must direct a maintainer
to arrange separate package setup and restore read access, verify the exact
package and permissions, then rerun the normal checks. No automatic initial
push, broader workflow permissions or missing-package override.

**Scan (FR-005, FR-011).** `scan_publication.py` runs the same digest-pinned
Trivy `image` scan (`vuln,secret`, JSON, ten-minute timeout) against the
local Docker build on `main` or the public remote digest on release.
One scan covers only a single image manifest. Require a Docker schema 2
or OCI image manifest with matching HTTP and document media types, an
image config and layers, and a SHA-256 matching the returned bytes. Reject
indexes and manifest lists even with one platform: Buildx could copy more
than Trivy scanned. Reject unknown, contradictory or malformed responses.
Apply this check to both commit sources before either write and to the
original digest before a missing-tag repair.

Do not apply a global severity cutoff or fail solely on the presence of any
vulnerability. Require scanner success and a valid, complete report; reject
malformed results, missing scan coverage or execution errors. Request
`--list-all-pkgs` and require an
Alpine OS result with a nonempty inventory of named, versioned packages.
Evaluate every result in memory: any secret blocks regardless of severity; only
HIGH or CRITICAL vulnerabilities block. Return nonzero on a blocked or
incomplete scan. Use `--cache-backend memory` so Trivy does not write
findings to its filesystem scan cache. Disable Docker logging and keep
stdout and stderr private, including on timeout.
Emit only validated image identifiers and fixed result categories to logs
and summaries. Never persist raw reports or expose matches or credentials.

**Anonymous pull (FR-006, FR-013).** On both paths, fetch the public
manifest, configuration and all layers using anonymous registry access.
Verify digests and sizes while streaming, without caching content. Allow
one HTTPS blob redirect to `pkg-containers.githubusercontent.com` without
registry authorization. Start one five-minute deadline before anonymous
authorization. It covers token reads, manifests, redirects, every blob and
both release digest rechecks. Never reset it between requests. Bound the
authorization response to 64 KiB, each manifest to 4 MiB and each image to
256 blobs and 4 GiB of blob data. Only historical int-copy verification
may read an index with up to 16 single manifests; new commit publication,
release and repair reject indexes.
If a blob fails after manifest validation, report the observed tag digest
with `verified=no` in the job summary on either path. Never substitute the
expected digest or infer successful verification from a manifest alone.
On failure after a release write, report partial publication and stop.

## Release coordinator (FR-001–003, FR-006, FR-011–012)

Run `code/tools/scripts/publish_release.py` under the locked tools project.
Inputs: `GITHUB_SHA`, `GITHUB_REF`, `RELEASE_STARTED`, validated classifier version, shared
workflow `TRIVY` pin and `GITHUB_STEP_SUMMARY`. Enforce exact ref/version
agreement and the [state invariants](../data-model.md) before any operation.
Use the job's GHCR Docker login (password via stdin) for writes. Do not
accept image paths, source digests or shell commands from dispatch inputs.

The first release step records whole monotonic seconds on the same runner,
before checkout, tool setup and login. Reject missing, malformed or future
start values. Within the 45-minute job, stop publication at minute 43 to
reserve two minutes for reporting and runner overhead. Each lookup, scan,
copy, verification and readback uses the lesser of its own limit and the
remaining work budget. Do not start a copy with less than one second left.
On expiry, stop without retries and report any confirmed, uncertain and
unattempted writes for both images. Do not use the reserve for readback.

1. Check each source and destination independently within the same release
   deadline. Report an existing version even if the source is missing,
   unreadable or invalid. Without a verified public source manifest and
   digest, a destination 404 is inconclusive, never permission to write.
   Collect both images' blockers. On confirmed missing source name the
   commit image and explain that a rerun after `main` publishes it still
   requires both versions to be free.
2. If lookups pass, apply the shared scan to both public `IMAGE@DIGEST`
   references, never a mutable tag or cached build. Collect redacted results.
3. Only after both pass, record commit, version and both expected digests.
   For runtime then management, copy the single preflight digest to its
   version tag using [Buildx](../research.md), then call the verifier's
   anonymous pull on the version and revalidate **both** tag manifests
   under the same deadline. Require the same single-manifest checks as
   preflight, including hashing the actual bytes. A matching header alone
   cannot establish three-way equality. Keep the last validated observation
   if a recheck fails. Never build, write a commit tag or delete a tag.
4. Exit 0 only on two verified images. Otherwise exit nonzero and append a
   summary with phase, each affected image and reason. Distinguish preflight
   failure (no writes), write failure before any confirmed write, uncertain
   write and partial publication. Never log raw registry, scanner or Docker
   errors, secret matches or authorization data.

## Partial publication

FR-013 requires a failed result after a write even if only verification
failed. Stop at the first publication error. Report both images' write and
verification states, expected and available observed digests; read back a
possibly committed write before drawing conclusions. Reserve time for
reporting by limiting this readback to at most 30 seconds, including anonymous
authorization (64 KiB) and the manifest or error response (4 MiB). Only a
validated matching manifest confirms the write. Only explicit absence
confirms a missing tag. On timeout, oversize, malformed or conflicting
evidence keep the write `unknown`. Reserve part of the copy timeout to
stop and wait for the entire Docker/Buildx process group before readback.
Skip readback if termination cannot be confirmed. After a timeout, even
a conclusive 404 cannot exclude a pending remote write. Only a validated
matching manifest can settle that timeout as written. Do not retry a write.

The runbook must give the release maintainer these recovery steps:

1. Withhold deployment. Retrieve the original SHA, version and **both**
   preflight digests from the failed run. Inspect both tags for both images;
   use `release-digest` to reconfirm single manifests for both sources.
   Stop on unknown state, conflicting digest or a changed source. If neither
   version exists, use an ordinary rerun after resolving the failure.
2. If both versions match, repeat public verification only. If exactly one
   matches, verify it first. It blocks ordinary release attempts under FR-002.
   Assign one repair owner; never run competing repairs. Recheck the missing
   image by digest under the same scan policy and reconfirm manifest absence
   immediately before the single same-repository Buildx copy. Use short-lived
   package access in an ephemeral Docker configuration, not a workflow bypass.
3. Verify anonymous pull and both tag digests against the original evidence
   for each image. Record the results, discard the temporary sign-in and
   release only after both agree. On any uncertainty return to read-only
   inspection, never overwrite, delete or blindly retry.
