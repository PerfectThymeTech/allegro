# Validate release publication without publishing

After implementation, use the [prepared development environment](../../docs/development-setup.md)
with Python 3.14, uv, Bash and the locked tools project. Run from the repository
root. No Git tag, credentials, Docker daemon or live GHCR writes are needed
for the focused tests. Use fake manifests with distinct digests for the two
images, recorded subprocess calls and a temporary summary.

```bash
uv run --project code/tools --locked pytest -q \
  code/tools/tests/test_verify_published_images.py \
  code/tools/tests/test_publish_release.py \
  code/tools/tests/test_copy_process.py \
  code/tools/tests/test_copy_int_images.py
```

| Scenario | Expected evidence |
| --- | --- |
| US1 / SC-001: release a published commit, then a second version | Each time both digest scans precede the first write. Only the two new version destinations are written. Public checks and both digest comparisons pass. |
| US1 / SC-002: duplicate, finding or scan error on either side | Failure names the blocker; neither image is written. Repeat with a malformed digest, denied access and an ambiguous 404. |
| US1 / FR-008: ambiguous commit sources | Run each malformed, media-type and digest/body conflict against runtime and management. Require the affected name, no scan and zero writes. With a failed source, an existing version is still reported and a 404 cannot establish absence. |
| US1: fail second copy, lose a reply or fail verification on either side | Failed summary distinguishes written, unknown and verified states for both images. Replaying a partial release writes nothing. Walk the [repair procedure](contracts/publication.md#partial-publication) against these recorded states. |
| US1: expire the shared clock during setup, lookup, scan, copy, verification or readback | No write after expiry. After the first write, the summary preserves both outcomes, including any unverified or unknown state. No retry uses the reporting reserve. |
| US1: time out a launcher with a late-writing child | The child stops before readback. A timed-out copy plus a 404 is unknown, not absent. Unconfirmed shutdown prevents readback. |
| SC-004: contradictory 404 and single-platform publication | Test both images with conflicting HTTP and JSON manifest evidence. Check the workflow export, both Docker store metadata shapes, redacted per-image proof and rejection of indexes. Historical int-copy verification still accepts valid indexes. |
| US2 / SC-002: one or both commit tags missing | No build or write. Summary names each missing image and gives the `main` recovery. Populate the fake sources and rerun successfully. |
| US3 / SC-003: push and manual dispatch, same commit or moved version | Inspect the actual workflow keys and non-cancellation flags. Model simultaneous admissions: shared commit or version excludes overlap through verification, disjoint pairs share no group. A second admitted release reads the first write and fails. |
| SC-004: each image on both paths | Require package access plus explicit manifest absence. Simulate 401/403, ambiguous 404, unreadable new package, conflicting evidence and timeout. Stop the affected commit job before build or both release writes. Restore access and rerun all checks. |
| SC-004: synthetic local and remote scan reports | Test secrets at every severity, including LOW and UNKNOWN, HIGH/CRITICAL vulnerabilities, a MEDIUM vulnerability alone, mixed results, malformed reports and scanner failures. Only the lower-severity vulnerability alone and clean reports pass. No synthetic match or raw diagnostic reaches logs or summaries. |
| SC-004: routing and permissions | Assert exactly `contents: read` on workflow and classifier; only the two publishers add `packages: write`. Require both repository-ID guards, fixed organization paths, no deletion, independent commit jobs, pinned scan, anonymous pull and digest reporting. Deletion events publish nothing. |

Run the existing checks with the prerequisites from [Testing](../../docs/testing.md):

```bash
python3 tooling/ci/check_action_pins.py
uv run --project code/tools --locked python code/tools/scripts/ci.py check
uv run --project code/tools --locked python code/tools/scripts/verify_docs.py
```

Require green checks and rendered diagrams. Workflow contracts test the
configuration, not the hosted scheduler. At the next authorized publication,
compare run timelines for shared keys and confirm both public digests from
the summaries. Do not move a real tag to induce a collision.
