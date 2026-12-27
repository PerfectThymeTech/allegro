# Decisions — #166

## Where the note is stored

- **Decision**: One optional field in the publication record, written only when there is a note.
- **Rationale**: The record is already editor-only, outside both hashes and the runtime projection, and written together with the revision.
- **Alternatives considered**: A separate document could get lost or differ from its revision. A field in the configuration itself would reach the runtime and change its hash.

## Schema version

- **Decision**: `schemaVersion` keeps its values. The generated schema gains the optional field and `code/contracts/README.md` describes it.
- **Rationale**: The versions mark fields of the configuration that the runtime reads, and older services accept only the known values. A new value would lock out the runtime for a field it never sees.
- **Alternatives considered**: `2.4.0` whenever a revision has a note. It adds a failure and protects nothing, because an older console refuses the field anyway.

## Sending the note

- **Decision**: One optional `note` in the existing publish action. `PUT /v2/configuration` doesn't take one.
- **Rationale**: The card is the only place that writes a note, and deployed consoles then can't store one before #298.
- **Alternatives considered**: A header (wrong size and character set) or a new endpoint (ruled out by the issue).

## Unknown result

- **Decision**: Read the draft's state and the revision list; never send the publish again.
- **Rationale**: The draft's state already tells published from open, and the write is conditional on the live revision.
- **Alternatives considered**: Sending the same operation again. The conditional write would stop a second publish, but the issue rules out any automatic retry.

## Wording

- **Decision**: A table of sentences by rule, a general sentence for the rest, and names looked up in the checked content.
- **Rationale**: One place serves the card, refused discards and refused loads. A test reads every rule from the validator and the detection policy, so a new rule can't show an internal name.
- **Alternatives considered**: Sentences in the validator. They would change its answers for every caller and today's v1 editor.

## Going back to an older console

- **Decision**: Publish once without a note first, then deploy the older version.
- **Rationale**: Earlier revisions with a note don't break the older page; only a live one does. See [the plan](plan.md#design).
- **Alternatives considered**: Removing notes from stored revisions changes published history. The older version can't be taught to ignore the field after its release.
