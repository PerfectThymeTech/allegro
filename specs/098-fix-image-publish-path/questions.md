---
feature: 098-fix-image-publish-path
gate: clarify
round: 1
status: open
---

# Open questions: clarify round 1

The agent paused because these decisions need a human. Answer them from any
device (GitHub web, GitHub Mobile, VS Code, Copilot CLI, or the Copilot app):

- **On the pull request**, add one comment that starts with `@copilot`, for
  example: `@copilot Q1: A, Q2: yes`.
- **In a live agent session**, answer in chat when the agent asks.

`yes` or `recommended` accepts the recommended option. You can also answer in
your own words in five words or fewer for short-answer questions. Write
`defer Qn: <reason>` to defer a low-impact clarify question.

## Q1: New image path

**Question:** Which container registry path, owned by the PerfectThymeTech organization, should the runtime and management images be published to? (FR-001)

Why it matters: The path is named by the publishing workflow, the published-image checks, the int environment, the Terraform tests and the docs, and once images are published there it should not move again.

**Recommended:** Option A: it matches the repository's current name (`allegro`), keeps the existing `<repository>/<image>` layout, so only the owner and repository segments change, and registry paths must be lowercase.

| Option | Description |
| --- | --- |
| A | `ghcr.io/perfectthymetech/allegro/runtime` and `ghcr.io/perfectthymetech/allegro/management` |
| B | `ghcr.io/perfectthymetech/caller-ai/runtime` and `.../caller-ai/management` (keep the old repository segment, change only the owner) |
| C | `ghcr.io/perfectthymetech/allegro-runtime` and `ghcr.io/perfectthymetech/allegro-management` (flat, one package per image at the organization level) |
| Short | Provide a different short answer (<=5 words) |

## Q2: Image tags pinned by the int environment

**Question:** How should the int environment file point to images under the new path, given that the tag it pins today (`sha-3d585e3ad303d7553d425da22de721312fb3670e`) exists only under the old path? (FR-005)

Why it matters: Deploying int with a tag that doesn't exist under the named path fails the image check, and every published tag is immutable, so the fixed workflow can only publish tags for new commits.

**Recommended:** Option A: int keeps running the exact same build (same digest), this change can update every image reference at once as the issue asks, and int deployments are started by hand, so the short window before the copy can't break a running environment.

| Option | Description |
| --- | --- |
| A | Switch int to the new path and keep the pinned tag. After the first successful publication under the new path (which creates the packages and links them to this repository), a maintainer copies the pinned tag of each image from the old path to the new one, keeping its digest. The runbook documents the one-time copy and its check (anonymous pull of each pinned tag). |
| B | Keep int on the old path and tag in this change (those images stay public and pullable). A follow-up change moves int to the first build published under the new path. |
| C | Switch int to the new path in this change and pin it to the build of this pull request's merge commit, filled in by a follow-up change once that build is published. Until then, int must not be deployed. |
| Short | Provide a different short answer (<=5 words) |
