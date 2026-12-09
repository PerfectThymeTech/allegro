# Quickstart: verify the image path fix

## Offline (before merge)

1. `uv run --project code/tools --locked python code/tools/scripts/ci.py check` and `... ci.py test`: all pass.
2. `uv run --project code/tools --locked pytest code/tools/tests/test_verify_published_images.py -q`: the new path is
   accepted, the old path is rejected, and the workflow publishes to `ghcr.io/perfectthymetech/allegro/${{ matrix.image }}`.
3. Search for the old path in the files listed in plan.md: `git grep -n "ghcr.io/marvinbuss/caller-ai" -- .github code docs/containers.md docs/runbooks`
   only matches the old-path source in the one-time copy instructions of `docs/runbooks/image-publishing.md` and the verifier test that rejects the old path (SC-003).

## After merge

1. **Publish Images** on `main` succeeds for both images (SC-001); the job summary lists digests under
   `ghcr.io/perfectthymetech/allegro/*`.
2. First publication only: set both packages to public in the organization's package settings and rerun the workflow.
3. Do the one-time copy in [Image publishing](../../docs/runbooks/image-publishing.md) for the int-pinned tag; both
   digests match and anonymous pulls succeed (SC-002).
4. Deploy int with `terraform-app-environment` and
   [verify both active revisions and their full image references](../../docs/runbooks/image-publishing.md#verify-the-deployment).
