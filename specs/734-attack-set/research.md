# Research: A set of attacks that agents have to withstand

## Trial of the design

The complete design was built in a scratch copy outside the repository, with the composed app and
the in-memory storage of the tests. Nothing was measured in `int`.

| Check | Result |
| --- | --- |
| Add the set in an empty environment | 8 entries: 1 dataset with 12 cases, 6 callers, 1 judge |
| Add it again, also after an entry was archived | 0 entries, nothing changed |
| Judge archived while the other entries are missing | The dataset is added, then the reason names the judge |
| Add it as a tester | Refused, nothing added |
| Ruff and mypy for the management app | No findings |
| Existing tests of the states of Datasets, its import, Simulated callers and Judges | 241 passed |
| Publication check with the file of texts | No findings |
| New product lines | 219, listed for each file in [plan.md](plan.md) |

**Not covered**: the browser, a real model as judge and the content filter. The tasks cover the
first. The run in `int` after the deployment shows the other two.

## Decisions

**D1: Fixed IDs in the file.** The storage knows archived entries too, and creating an ID twice is
refused. This also holds when two editors click at the same moment. Rejected: comparing names,
because an editor can rename an entry or already have one with the same name. Also rejected: a
marker in the stored format, which would be a new field.

**D2: The same service as the forms.** Each entry passes the same checks, limits, versions and
audit record. Rejected: one transaction for all entries. The service saves item by item, and the
next click continues anyway.

**D3: The judge first.** A caller can only be stored when its judge exists. If adding stops early,
the judge alone blocks nothing, because it only advises.

**D4: Both buttons add everything.** The callers need the judge, and the set belongs together.

**D5: A mixin for the two page states.** Each page keeps one place for its messages. Rejected: a
separate state with a second message area on the same page.

**D6: JSON for the texts.** The set is data, and no new parser or dependency is needed.

**D7: The transcript only.** What an agent reveals or promises is in its words.
