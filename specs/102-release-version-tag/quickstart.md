# How to verify

Run the commands from the repository root, after
`uv run --project code/tools --locked python code/tools/scripts/ci.py prepare`.

1. Every state of a release, the steps of each kind of run and the grouping of runs:
   `uv run --directory code/tools --no-sync python -m pytest -q tests/test_verify_published_images.py`
2. Linters and repository checks:
   `uv run --project code/tools --locked python code/tools/scripts/ci.py check`
3. The workflow, with the actionlint revision `ACTIONLINT_REF` from `.github/workflows/ci.yml`:
   `go run github.com/rhysd/actionlint/cmd/actionlint@<revision> .github/workflows/images.yml`

Expected: all pass.

## With a local registry

Start `registry:2` on `localhost`, push a small image as `sha-<commit>`, and run the commands of the
steps "get the published image" and "add the version" with `IMAGE` set to its address. Expected: both
tags have the same digest. Stop the registry afterwards.

## After the merge, with the first release

`main` publishes the merge commit first. Then a maintainer pushes the first release tag on it.
Expected: both jobs pass without a build, and the digest report shows the same digest for
`sha-<commit>` and the version, for both images (SC-003). Running the release again passes and
writes nothing.
