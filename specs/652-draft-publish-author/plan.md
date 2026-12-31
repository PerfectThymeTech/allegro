# Implementation Plan: A revision published from a draft names its publisher

**Date**: 2026-12-30 | **Spec**: [spec.md](spec.md)

## Change

Code, in `code/management/management_app/adapters/`:

- `configuration_repository.py`: `publish_reviewed` gets `actor_name: str = ""`
  and passes it to `publish`, which already accepts it.
- `draft_repository.py`: `publish` passes `view.scope.author`, the name in the
  publisher's session (FR-001, FR-002).

The rest exists: the name is cut to 256 characters, written to the revision and
the changed agents, and read by all three places (FR-003, FR-004).

Documents (FR-006):

- `docs/security.md`, the paragraph on drafts: the sentence that the name is
  deleted with the draft now adds that the published revision keeps the
  publisher's name, in the same way with and without a draft, that in the
  console only editors can read it there, and that it can't be removed later. It
  adds what makes this exact: an operator with a grant on the database can read
  it too, later revisions repeat it for agents that they don't change, and
  testers see it in *Notifications*. The open privacy review in the same
  document names this too. Where the document says that the recovery reads the
  "author" of a revision, it now says account ID, because that is what it reads.
- `docs/configuration-guide.md` and `docs/runbooks/platform.md`: one sentence
  each, that the published revision keeps the name.
- Two comments in `code/management/management_app/security.py` that say where
  the name is kept also name the published revision.

Tests: see [tasks.md](tasks.md). The existing test that finds the name nowhere
after a publish changes: only the revision has it (FR-005).

Rationale: Two arguments close the gap with the function and the fields that a publish without a draft already uses. [research.md](research.md) has the alternatives, which need a new permission or new storage.
Checks: The reproducer fails before the fix and passes after it. Then `ci.py check`, the test files in [quickstart.md](quickstart.md) and the CI check `Project checks`.
Evidence: {"track": "high-risk", "reason": "intentChanged, data, privacy, irreversible", "required": ["spec", "ledger", "scope", "expected outcome", "requirement link", "acceptance scenarios", "plan", "rationale", "checks", "research", "data model", "quickstart", "integrity", "transition", "impact", "rollout", "success and failure checks", "recovery", "tasks", "reproducer and linked fix", "failed reproduction", "passing regression", "current scope"]}
Impact: New revisions from drafts keep a sign-in name for good. That is personal data of an editor, and in the app only editors can read it from a revision. Callers, the call service, roles, existing revisions and cost don't change.
Rollout: Merging deploys nothing. The change reaches `int` with its next deployment. The privacy review by another person stays due before anybody else gets access.
Success and failure checks: Publish one draft in `int` and follow [quickstart.md](quickstart.md). "Author not recorded" on the new revision, or another person's name, is a failure.
Recovery: Deploy the image from before. It can read the new revisions, and later ones have no name again. Names that were stored stay, because revisions are never changed.

## Constitution Check

Checked before and after the design: no violations.

| Principle | How the design keeps it |
| --- | --- |
| II | The name comes from the session on the server and decides no access. No new reader, permission or secret. |
| III | The documents change with the behavior. |
| VII | Audit records and logs stay without the name, and a test checks it. |
| IX | The failing test comes first. |
| X | High-risk because of the privacy effect. An independent review agent checked the design before the approval; the ledger has the result. |
| XIII | Only this feature's directory, two files of the console, two comments in a third, their tests and three documents. |
| XVI | No new field, setting, endpoint or dependency. |
