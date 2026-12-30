# How to verify: Remove the dead tools

Run everything from the repository root. In a new environment, first run
`uv run --project code/tools --locked python code/tools/scripts/ci.py prepare` and then the same with
`frontend`, which installs the browser for the docs check.

1. **Names** (SC-001). This prints only files in `docs/acceptance/`:

   ```bash
   git grep -lE "release_checks|verify_release|verify_multimodal|qualify_environment|rollout_report|copy_int_images|test_release\.py|workflows/release\.yml" -- ':!specs'
   ```

2. **Lines** (SC-002). The deleted lines minus the added ones are at least 5,000:

   ```bash
   git diff --shortstat origin/main...HEAD -- . ':!specs/622-remove-dead-tools'
   ```

3. **Files that must not change** (FR-006, FR-008). This prints nothing:

   ```bash
   git diff --name-only origin/main...HEAD -- specs ':!specs/622-remove-dead-tools' \
     code/tools/scripts/ci.py code/tools/scripts/management_profile.py \
     code/tools/scripts/verify_published_images.py .github/workflows/images.yml
   ```

4. **Docs check** (FR-006). It passes and prints six `spec_link_target_gone` notes, five for spec 113
   and one for spec 192:

   ```bash
   uv run --project code/tools --locked --no-sync python code/tools/scripts/verify_docs.py
   ```

5. **Rollback** (FR-003, SC-004). Read *Roll back* in `docs/runbooks/image-publishing.md` from top to
   bottom. Step 2 has the sign-out and two pulls, and no step needs a section about the copy. With
   Docker, run the three commands with the two references that `int.tfvars.json` pins: both pulls work.
6. **Checks** (SC-003). `uv run --project code/tools --locked python code/tools/scripts/ci.py check`
   passes, and `Project checks` is green in CI.
