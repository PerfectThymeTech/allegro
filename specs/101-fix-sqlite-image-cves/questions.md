---
feature: 101-fix-sqlite-image-cves
gate: analyze
round: 4
status: answered
---

# Open questions: analyze round 4

## Q1: CI smoke image scanning (C1, CRITICAL)

**Question:** How should the CI smoke images be brought into compliance with
Constitution XV's requirement to scan the built image for every CI image build?

Why it matters: `test_images.py` builds and deletes the backend and management
smoke images before `audit_dependencies.py --images` builds and scans separate
images. The management smoke build also uses a different `PUBLIC_API_URL`.
Scanning those separate builds does not establish that the smoke images were
scanned, so the floor's Constitution XV allowance is not yet demonstrated.

**Recommended:** Option A: revise the plan and tasks to scan the actual smoke
images as well, or reuse the same built images for smoke and audit, and verify
each scan fails on HIGH or CRITICAL findings. This needs a reviewed change to
the CI image tooling and a new analyze pass.

| Option | Description |
| --- | --- |
| A | Revise the plan and tasks to scan the actual smoke images or reuse the same images for smoke and audit |
| B | Provide another constitution-compliant design and revise the plan and tasks |
| Short | Provide another constitution-compliant resolution |

Reply on the pull request with `@copilot Q1: A` or your chosen resolution. A
CRITICAL constitution conflict cannot be accepted as a risk; renewed approval
must wait for a clean analyze pass.

**Answer:** @marvinbuss chose A on 2026-12-09: scan each actual smoke-built
image using a shared helper with the existing audit settings, fail closed, and
retain cleanup. The revised artifacts record this decision.
