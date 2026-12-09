# Research: Publish images under the PerfectThymeTech organization

## R1: Image path

- **Decision**: `ghcr.io/perfectthymetech/allegro/runtime` and `ghcr.io/perfectthymetech/allegro/management` (clarify Q1: A).
- **Rationale**: Owned by the organization that owns the repository, so the workflow token can create and write the packages; matches the current repository name and keeps the `<repository>/<image>` layout. GHCR requires lowercase.
- **Alternatives considered**: `ghcr.io/perfectthymetech/caller-ai/<image>` (rejected by the human; keeps a retired name); flat `ghcr.io/perfectthymetech/allegro-<image>` (rejected by the human; changes the layout that the docs and checks use).

## R2: Why the push is denied

- **Decision**: Treat the failure as an ownership problem, not a permission-setting problem.
- **Rationale**: Run 48076934733 fails with `denied: permission_denied: The requested installation does not exist.` on `docker push ghcr.io/marvinbuss/caller-ai/<image>`. The workflow token belongs to a repository of `PerfectThymeTech` and can't write to packages of the `marvinbuss` user account. The job already has `packages: write`.
- **Alternatives considered**: Granting the repository access to the user-owned packages (rejected: keeps publication dependent on a personal account after the move, and contradicts the expected behavior of an organization-owned path); a personal access token secret (rejected: Principles II and XV, long-lived personal credential).

## R3: int pinned tags under the new path

- **Decision**: Keep the pinned tag; a maintainer copies it from the old path to the new path once, digest unchanged, after the first successful publication (clarify Q2: A).
- **Rationale**: int keeps running the same build; every image reference changes in one pull request.
- **Alternatives considered**: Keep int on the old path until a follow-up (rejected by the human); pin the merge-commit build in a follow-up (rejected by the human).

## R4: How to copy a tag without changing its digest

- **Decision**: `docker buildx imagetools create --tag <new>:<tag> <old>:<tag>` with one source, then compare digests with `docker buildx imagetools inspect` and run `verify_published_images.py --operation digest` on the new path.
- **Rationale**: Docker Buildx is already on GitHub runners and maintainer machines; with a single source it pushes the existing manifest by reference without rebuilding, so the digest stays the same. The explicit digest comparison makes any difference visible before int is deployed.
- **Alternatives considered**: `docker pull` / `docker tag` / `docker push` (rejected: the local image store may re-serialize the manifest, so the digest can change); `crane copy` or `skopeo copy` (rejected: an extra tool to install for one step); a new `workflow_dispatch` copy job in `images.yml` (rejected: adds temporary workflow behavior and code for a one-time step, Principle XVI).

## R5: Verifier allow-list

- **Decision**: Allow only the new path.
- **Rationale**: FR-004; the old path can no longer be published to, so accepting it would only hide a misconfiguration.
- **Alternatives considered**: Allow both paths during a transition (rejected: the copy check uses `imagetools inspect` for the old path, so the verifier never needs it).
