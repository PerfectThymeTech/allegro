# Validation guide: int copy runbook

These are future checks, not results. Run from repository root after implementation.

## Offline regression and documentation checks

Use the repository's [development prerequisites](../../docs/development-setup.md) and prepared tools.
For a mirror, configure the ignored [feed file](../../docs/development-setup.md#public-and-local-feeds)
outside CI. Follow [Locked Python Preparation](../../docs/development-setup.md#locked-python-preparation):

```text
uv run --no-project --python 3.14.10 python code/tools/scripts/ci.py prepare
```

Stop on failure. This is the existing bootstrap for supported development hosts, not an image operation.
After preparation run:

```text
uv run --project code/tools --no-sync pytest code/tools/tests/test_copy_int_images.py -q
uv run --project code/tools --no-sync pytest code/tools/tests/test_static_checks.py -k int_copy -q
uv run --project code/tools --no-sync python code/tools/scripts/copy_int_images.py --help
git diff --exit-code -- code/tools/uv.lock code/backend/uv.lock code/management/uv.lock
```

Use `--locked` instead of `--no-sync` for public-index CI. Expect the new tests to fail before the fix
and pass afterwards. Check both modes against the [probe contract](contracts/copy-cli.md) using only
stubs. Existing copy, skip, conflict, partial failure and retry tests must still exercise their original
paths. Verify that help and both runbooks agree on the two command paths with no package pins.
Use the existing `verify_docs.py` check with the prepared browser for links and diagrams.

## SC-001: maintainer only, required before merge

On a mirror workstation with read access to the original and destination packages, follow the updated
[copy steps](../../docs/runbooks/image-publishing.md#one-time-copy-of-the-int-tags) once, as written:

1. Prepare as above. Start the temporary sign-in, confirm the same Docker context and a successful
   `docker buildx version`, then run the mirror preview **without `--apply`**. Both migrated references
   should match and show `skip`. Stop and investigate any discrepancy. Never rerun the copy for this check.
2. Sign out and remove the temporary configuration even on failure. Verify restoration and helper cleanup.
3. With the runbook's fresh anonymous session and no cached layers, pull both complete int references from
   [the environment file](../../code/infra/environments/int/int.tfvars.json). Compare with the preview
   digests. Clean up again. Check that [rollback](../../docs/runbooks/image-publishing.md#roll-back)
   uses the same anonymous procedure with its own selected references; do not roll back or deploy.
4. Confirm the outcome in a PR comment without credentials, settings or raw diagnostics. Record SC-001
   as met only after the maintainer reports all steps succeeded. A failed or absent result blocks completion.
