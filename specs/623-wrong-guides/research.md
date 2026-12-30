# Research: Correct the guides that are wrong today

The proof for each place is in the [spec](spec.md#what-was-checked).

- **Decision**: Name `int` in the texts about drafts and the speech model.
  **Rationale**: A new environment starts with both off.
  **Alternative**: Delete the sentences. Rejected, because reviewers need to know what is on.
- **Decision**: State the rule for approvals and the practice in one sentence (answer Q2).
  **Rationale**: GitHub has the rule, and the runs show the practice.
  **Alternative**: Only one of the two. Rejected, because each alone misleads.
- **Decision**: One commit for all guides, without a separate failing test (Q4).
  **Rationale**: No program changes, and the maintainer asked for one task.
  **Alternative**: A permanent test for the old phrases. Rejected, because it would only guard
  sentences that are gone.
