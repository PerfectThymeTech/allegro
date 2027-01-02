# Decisions — #720

Read in the code at `8a511aa`. Nothing here needs an outside source.

## D1 — Values of an environment stand apart from the content

**Decision**: `configuration` holds only what should be the same everywhere. Addresses
and sign-ins are in `environmentValues`, by tool and server.
**Rationale**: `.configuration` of two files compares directly, also between
environments, and nobody can take a foreign address for content. The stored values are
names of approved entries and secrets, never the address or secret itself.
**Alternatives**: Leave them out of the file: then the import can't say which ones
differ (FR-008). Keep them inside each tool: then every comparison between environments
shows them as changes.

## D2 — Long texts are lists of lines

**Decision**: A fixed set of texts is written as a list of lines (see the
[format](contracts/version-file.md#texts)). Everything else keeps its stored form.
**Rationale**: JSON has no line breaks in a text. As one text, a prompt is one line in
Git and a changed word marks all of it (FR-005, SC-003).
**Alternatives**: YAML or Markdown files in an archive: a new dependency or several files,
while the issue asks for one JSON file.

## D3 — The checksum covers the meaning, not the bytes

**Decision**: SHA-256 over the file's content in a fixed form without `checksum`.
**Rationale**: Git may change line ends and a formatter the indentation. Neither changes
the content, so neither may raise the warning. The form is the one of Python's `json`
module that the console uses for its own hashes, so a workflow needs a few lines.
**Alternatives**: A hash over the bytes: false warnings. A signature: answer Q3 is no.

## D4 — The server reads the file twice

**Decision**: Check and confirm both send the file, and the server does everything again.
Until then, the file stays in the page's server state, as for dataset cases.
**Rationale**: No new store, and no trust in an earlier result. At most 2 MB for each open
page; choosing another file, **Cancel** and leaving the page drop it.
**Alternatives**: Store the upload or sign the result: a second lifetime and more code.

## D5 — One rule for what isn't available here

**Decision**: The tool, server or action is compared with the approved list as a publish
does, after the values of this environment are in. What doesn't match is left out. Voices
and languages keep the value of live. Then the full publish check runs on the result.
**Rationale**: Nothing that a publish refuses can get into the draft, and the list of
approved tools stays the only source.
**Alternatives**: A draft with invalid content: the console refuses such drafts today.

## D6 — "changed" comes from a digest

**Decision**: The draft keeps the digest of the file's content. The publish compares it
with the digest of what is published. A file changed by hand has none and always counts as
changed.
**Rationale**: It covers edits, parts left out and hand changes with one comparison, and
an edit that is undone doesn't count. Keeping the file itself would double the draft.
**Alternatives**: Mark the draft as changed on each save: undoing wouldn't clear it.

## D7 — The format has its own version

**Decision**: `formatVersion` is 1. It rises when a field is added, removed or changes its
meaning. A test compares the fields of the configuration with a recorded list, so that a
new field can't be added without this decision. An older console refuses a newer format
with its own sentence.
**Rationale**: The stored schema version follows from the content and would differ
between environments without a reason, so it isn't in the file.
**Alternatives**: Use the stored schema version: it says nothing about the file's form.

## D8 — Size

**Decision**: 2 MB for the file. The request may be 6 MB, because the text of the file is
escaped in it. The role is checked before the body is read.
**Rationale**: A version is at most 512 KiB in the store. Only a text of very many empty
lines could grow above the limit, and then it isn't exported (Q6).
**Alternatives**: The 512 KiB of the store: indentation alone could pass it.
