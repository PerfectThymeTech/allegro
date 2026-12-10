# Quickstart: verify the image path fix

## Offline (before merge)

1. `uv run --project code/tools --locked python code/tools/scripts/ci.py check` and `... ci.py test`: all pass.
2. `uv run --project code/tools --locked pytest code/tools/tests/test_verify_published_images.py -q`: the new path is
   accepted, the old path is rejected, and the workflow publishes to `ghcr.io/perfectthymetech/allegro/${{ matrix.image }}`.
3. Search for the old path in the files listed in plan.md: `git grep -n "ghcr.io/marvinbuss/caller-ai" -- .github code docs/containers.md docs/runbooks`
   only matches the old-path source in the copy script, its tests and the one-time copy instructions of
   `docs/runbooks/image-publishing.md`, and the verifier test that rejects the old path (SC-003).

## After merge

1. The first **Publish Images** run creates private packages and pushes bootstrap SHA tags; its anonymous checks fail as expected.
2. Make both packages public. Publish a **new** `main` commit, not a rerun of the bootstrap SHA (which fails
   with `published_image_tag_exists`); never overwrite bootstrap tags. Both jobs and anonymous checks must pass,
   and both digests must appear in the summary (SC-001).
3. Do the one-time copy in [Image publishing](../../docs/runbooks/image-publishing.md) for the int-pinned tag; both
   digests match and anonymous pulls succeed (SC-002).
4. Deploy int with `terraform-app-environment` and
   [verify both active revisions and their full image references](../../docs/runbooks/image-publishing.md#verify-the-deployment).
