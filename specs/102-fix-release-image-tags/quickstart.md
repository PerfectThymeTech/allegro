# Validate release publication without publishing

After implementation, use the [prepared development environment](../../docs/development-setup.md)
with Python 3.14, uv, Bash and the locked tools project. Run from the repository
root. No Git tag, credentials, Docker daemon or live GHCR writes are needed
for the focused tests. Use fake manifests with distinct digests for the two
images, recorded subprocess calls and a temporary summary.

```bash
uv run --project code/tools --locked pytest -q \
  code/tools/tests/test_verify_published_images.py \
  code/tools/tests/test_publish_release.py
```

| Scenario | Expected evidence |
| --- | --- |
| US1 / SC-001: release a published commit, then a second version | Each time both digest scans precede the first write. Only the two new version destinations are written. Public checks and both digest comparisons pass. |
| US1 / SC-002: duplicate, finding or scan error on either side | Failure names the blocker; neither image is written. Repeat with a malformed digest, denied access and an ambiguous 404. |
| US1: fail second copy, lose a reply or fail verification on either side | Failed summary distinguishes written, unknown and verified states for both images. Replaying a partial release writes nothing. Walk the [repair procedure](contracts/publication.md#partial-publication) against these recorded states. |
| US2 / SC-002: one or both commit tags missing | No build or write. Summary names each missing image and gives the `main` recovery. Populate the fake sources and rerun successfully. |
| US3 / SC-003: push and manual dispatch, same commit or moved version | Inspect the actual workflow keys and non-cancellation flags. Model simultaneous admissions: shared commit or version excludes overlap through verification, disjoint pairs share no group. A second admitted release reads the first write and fails. |
| SC-004: commit, non-release tag, deletion and permission checks | Only commit mode builds. Keep independent matrix checks, immutable paths, pinned scan, anonymous access, digest reporting and no delete. Deletion publishes nothing. |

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
