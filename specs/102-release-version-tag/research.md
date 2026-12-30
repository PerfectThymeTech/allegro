# Decisions

## How does the version get exactly the same digest?

- **Decision**: `docker buildx imagetools create --prefer-index=false --tag IMAGE:v1.2.3 IMAGE@DIGEST`.
- **Rationale**: It copies the manifest inside the registry. `copy_int_images.py` already does
  it this way. Tried on 2026-12-30 with a local registry, Docker 28.0.4 and Buildx 0.39.1: the
  digest and the format stayed the same for a single manifest and for an index, repeating it
  succeeded, and with an unknown digest it failed without writing a tag.
- **Not tried**: writing to GitHub's registry. The digest report therefore compares both tags in
  every release and fails if they differ.
- **Alternatives considered**: Pull and push again: Docker doesn't promise the same digest.
  Write the manifest with the check script: the script would no longer be read-only.

## How does a release know that `main` published the commit?

- **Decision**: It asks the registry for `sha-<commit>`. Only 404 means "not published".
- **Rationale**: The registry already holds the answer, so no other record is needed. Read on
  2026-12-30: both packages answer 200 with a digest for the tag that `int` uses, and 404 with
  `MANIFEST_UNKNOWN` for unknown tags. An invalid token gives 403, which must not turn into the
  advice to publish from `main`.
- **Alternatives considered**: Ask GitHub for the run of `main`: needs one more permission.

## How do both images get checked first?

- **Decision**: Each of the two jobs looks at both images.
- **Rationale**: It costs two more lookups and no new job. If one job sees that the other has
  just added the version, the digest is the right one, so nothing is wrong.
- **Alternatives considered**: One shared job before the two: closes the last small gap when
  the registry fails for only one job, but adds a stage. Running the release again already
  completes such a release (agent decision Q5).

## How do runs for the same commit wait?

- **Decision**: The concurrency group uses `github.sha`, with GitHub's default queue.
- **Rationale**: For a pushed tag, `github.sha` is the commit that the workflow already uses for
  `sha-<commit>`. With the default queue, one run works and one waits
  ([GitHub's documentation](https://docs.github.com/en/actions/how-tos/write-workflows/choose-when-workflows-run/control-workflow-concurrency)).
  That covers the two runs of the issue.
- **Alternatives considered**: `queue: max` keeps every waiting run. The pinned actionlint
  rejects it without an exception in `.github/actionlint.yaml`, which is outside the limits of
  the issue (agent decision Q6).

## Where does the scan of a release run?

- **Decision**: Pull the published digest, give it the local name that the scan uses, and run the
  same scan command.
- **Rationale**: One scan command for all runs, on exactly the published image.
- **Alternatives considered**: Let the scanner read from the registry: a second command to keep
  equal.
