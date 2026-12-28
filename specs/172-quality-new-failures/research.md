# Research: what got worse in your draft

Read in `main` at `fb88d14` and in #471 at `0b70d1e`.

| Question | Decision | Why | Not chosen |
| --- | --- | --- | --- |
| Which live run? | The newest finished Quality run of the live version | A run that waits, was cancelled or stopped has no full result | The newest in any state, as `REVISION_RUN` reads it for the release check: a waiting run would hide the comparison |
| Where are the labels worked out? | In one function of its own, at each reading | It can be tested as one table, and nothing is stored | Storing labels: the issue forbids it, and they go stale. Inside `run_summary`: it knows one run only |
| What makes two conversations the same? | The IDs and versions that both runs store | A version never changes, so the place of a case identifies it | Comparing contents: the issue forbids it |
| What did "passed there" mean? | `passes`, for the judge that the row names | One rule for the whole page | A second rule for the comparison |
| How often is the live run read? | Once for each pair of draft run and live version | The page updates every few seconds while something goes on, and a full run has many results | Every update: slow. Only on opening: labels would miss a live run that ends meanwhile |
| What if it can't be read? | It counts as "no run", after at most 5 seconds | The draft's own result matters more. `services/quality_gate.py` has the same limit | Failing the page |
| How does an editor test the live version? | The choice of **Run this case**, shared (Q1) | One control, one meaning | A second control or a button beside the sentence |
| What shows while the other result is read? | The page's busy state, without the old result | A result under the wrong name misleads | Keeping the old result until the new one is there |

## Facts about the existing code

- A run on a draft stores the ID of its frozen copy as its revision, so it never matches the live version.
- Single runs have another `purpose`, so the condition for Quality runs leaves them out.
- `RunItem` has the dataset, its version and the place of the case. `CallerItem` has the caller with its version.
  A stored result has the ID and version of its judge.
- `RunView._visit` already drops answers from before the page was about something else.
- The Datasets and the Simulated callers page read `?dataset=` and `?caller=` from their address.
