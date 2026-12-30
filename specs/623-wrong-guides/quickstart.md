# How to verify: Correct the guides that are wrong today

Run everything from the repository root.

1. Search for the old statements. Before the change this finds 11 lines, after it none:

   ```bash
   grep -nE "environment sets before the reviews|none has it yet|required reviewers before plan|requires reviewers who are not|so a reviewer approves both|One moment, I'm checking|Review triage handles the review|check that the request is clear|live startup is unavailable|reject live startup|console is not yet implemented" \
     README.md docs/security.md docs/runbooks/terraform-delivery.md docs/runbooks/scaling.md \
     docs/conversation-endpoints.md docs/development-setup.md docs/configuration-guide.md
   ```

2. Compare each new text with *What was checked* in the [spec](spec.md#what-was-checked), and the
   rights on `docs/runbooks/platform-security.md` with the [data model](data-model.md).
3. Check that only documentation changed and that no heading was added. Both print nothing:

   ```bash
   git diff --name-only origin/main...HEAD -- . ':!docs' ':!README.md' ':!specs/623-wrong-guides'
   git diff origin/main...HEAD -- docs README.md | grep -E '^[+]#+ '
   ```

4. `uv run --project code/tools --locked python code/tools/scripts/ci.py check` passes. In a new
   environment, run it once with `prepare` first.
5. The diagram in *Roles* of `docs/runbooks/platform-security.md` shows on GitHub without an error.
