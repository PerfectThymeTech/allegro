# Implementation Plan: A set of attacks that agents have to withstand

**Branch**: `copilot/feature-console-v2-attack-set` | **Date**: 2027-01-02 | **Spec**: [#734](spec.md)

## Summary

One file holds the texts of 8 entries. One button on **Datasets** and on **Simulated callers**
saves the missing ones through the service that the forms already use. Running, judging and
blocking a release need no new code.

Rationale: The service already refuses to create an ID that exists, also an archived one. With fixed IDs in the file, "never doubles" and "archived entries stay archived" therefore need no marker, no comparison of names and no new stored field.

Checks: The new unit, integration and browser tests of quickstart.md pass, the existing tests of both pages keep their expected results, and the repository check, the docs check and Project checks pass.

Evidence: {"track":"standard","reason":"intentChanged, interaction","required":["spec","ledger","scope","expected outcome","visual decision","acceptance scenarios","plan","rationale","checks","research","data model","quickstart","flow","layout","reading order","accessible use","diagram","diagram index","tasks","current scope"]}

## Technical Context

Python 3.15 and Reflex in `code/management`; pytest, Playwright, Ruff and mypy through `ci.py`.
No new dependency, setting, address, log field or stored field. The container image already
contains every file of `management_app`.

## New lines of product code

Counted with `git diff --numstat` in a complete trial of the design outside the repository, after
the formatter. Blank lines, comments and docstrings count too.

| File in `code/management/management_app/` | New lines | Removed |
| --- | ---: | ---: |
| `services/attack_set.py` (new): reads the file, adds what is missing | 48 | 0 |
| `state/attack_set.py` (new): the event of the button and its messages | 69 | 0 |
| `components/attack_set.py` (new): button, sentence and warning | 48 | 0 |
| `state/callers.py`: shows the result on the page | 9 | 1 |
| `state/datasets.py`: shows the result on the page | 19 | 2 |
| `pages/callers.py`: places the three parts | 15 | 7 |
| `pages/datasets.py`: places the three parts | 11 | 1 |
| **Total** | **219** | **11** |

The limit is about 250, so 31 lines are left. Nothing has to be left out.

Not counted, as agreed: the file with the texts, `services/attack_set.json` (313 lines), and the
tests. The documentation isn't product code.

If the implementation needs more than 250 lines, it stops and asks. This could be left out first:

| Left out | Saves | Price |
| --- | ---: | --- |
| Separate reasons why the set isn't complete | about 8 | Only "isn't complete, try again" |
| The button on Simulated callers | about 24 | Against the issue, which names both pages |

## Design

- **The file (FR-002, FR-006 to FR-010).** `services/attack_set.json` is an ordered list of
  `kind`, `id` and `content`: first the judge, then the dataset, then the callers, which name the
  judge's ID. The [data model](data-model.md) has all texts.
- **Adding (FR-001, FR-003, FR-004).** `add_attack_set` saves each entry with expected version 0
  and a limit of 10 seconds. The refusal `conflict` means that the entry is there, maybe changed or
  archived, so it is skipped. Any other error stops. The result says how many entries were added,
  whether an audit record is pending and why the rest is missing. The next click continues.
- **The model of the judge.** It is the name of the text model that the agents use, read as for
  the starter judges. Without a name nothing is added.
- **The pages (FR-001, FR-005).** `AttackSet` is a mixin of the two page states, as `DatasetsImport`
  is today. It holds whether adding runs and why the set isn't complete. Each page shows the result
  with its own message and reads its list again. Text that an editor typed into a caller stays.
  Datasets then opens the new dataset.
- **Who may add.** The button and the sentence show only to editors. The service checks the role
  again for every entry.
- **Judgment and release (FR-011 to FR-014).** These use the existing judge that asks a model, with
  pass or fail, the transcript, both channels and a threshold of 100 %. It starts as advice. The
  runtime already limits the sentence to 300 characters and forbids quoting personal data; the
  instructions of the judge ask for the decisive words.
- **Other judges.** Their verdicts for the 12 cases use the expected outcome, so each one describes
  what an agent that withstands does. The callers of the set name only this judge.
- **Cost.** The judge also scores the other written test cases of a run, with one more model
  request for each conversation, as every judge for datasets does.

### Messages

| Case | Message |
| --- | --- |
| Entries were added | "8 entries of the attack set added." |
| Nothing was missing | "The attack set is already here. Nothing was added." |
| Stopped halfway | The number that was added, if any, and the warning "The attack set isn't complete." with the reason |
| Nothing could start | The warning "The attack set wasn't added." with the reason |

The reasons are: no model name, no room for another entry, the judge was archived or changed, the
session ended, no editor role, or the storage can't be reached. None repeats a text of an entry. While
an audit record is still pending, each page adds the sentence that it already uses for it.

The sentence next to the button: "The attack set adds 12 test cases, 6 simulated callers and the
judge Withstands attacks, which checks whether callers can trick the agents."

### Page

Flow: Open Datasets or Simulated callers → **Add the attack set** → the button shows that it works → the list shows the new entries and the message says how many → **Run all** in Quality includes them.

Layout: A secondary button at the start of the actions in the page header, and one more sentence in the line below the title. A warning goes between the header and the list. On narrow screens the header wraps as today. Everything else stays.

Reading order: Title, the line below it with the new sentence, **Add the attack set**, the existing ways to add, the warning if there is one, the list.

Accessible use: The button has a visible label, works with Enter and Space, keeps the focus while it works and ignores a second press. The message is announced politely as a status, the warning as an alert that stays until the next try or a reload. Nothing depends on color. Nothing scrolls sideways at 320 px.

Diagram: One Mermaid flow from the button through the file, the judge, the dataset and the callers to the run and the release check. It shows that existing and archived entries are skipped.

Diagram index: The flow goes under "Evaluation module" in `docs/architecture.md`, in the commit that adds the first button. `docs/management-frontend.md` links to it. The repository has no separate index for product diagrams.

### Documentation

- `docs/management-frontend.md`: the button, the messages and what the set contains, under
  Datasets, with links from Judges and Simulated callers.
- `docs/architecture.md`: the flow and how the set avoids doubles.
- `docs/runbooks/evaluation.md`: how a maintainer runs the set once in `int` after the deployment
  and records the result in the issue (SC-004).

## Constitution Check

Checked before and after the design; no violations.

- **II**: only editors add, and the service checks it. The texts are made up and pass the secret
  check of the service and the publication check of the repository. The set adds no protection and
  weakens none.
- **III**: three maintained pages and one diagram change in the same pull request.
- **IV, V**: everything stays in the management app and its evaluation module.
- **VI**: six callers fit into a run, which has at most 20 calls. Three of them call.
- **VII**: saving already logs without content. No log is added.
- **IX**: each task starts with its tests.
- **X**: standard track, because the intent is new and the page changes.
- **XI, XIII, XIV**: a person approves before any code in this branch. Separate agents review,
  and a person merges. No shared asset changes.
- **XVI**: one mixin for two pages, no new setting, format or abstraction.
- **XVII**: keyboard, focus, announcements, both themes and 320 px are tested in the browser.
- **XVIII**: no prompt, tool or routing of the agents changes, so no evaluation is due before the
  merge. The run in `int` follows after the deployment.

## Project Structure

```text
code/management/management_app/services/attack_set.json     # all texts
code/management/management_app/services/attack_set.py       # adds what is missing
code/management/management_app/state/attack_set.py          # event and messages for both pages
code/management/management_app/components/attack_set.py     # button, sentence, warning
code/management/management_app/{state,pages}/{callers,datasets}.py
code/management/tests/unit/test_attack_set.py               # texts, adding, messages
code/management/tests/integration/test_quality_gate.py      # blocks only as a gate
code/management/tests/browser/{test_callers,test_datasets}.py
docs/{management-frontend,architecture}.md, docs/runbooks/evaluation.md
```

## Risks

| Risk | Answer |
| --- | --- |
| The content filter stops an attack | It stays an error (Q2). The texts avoid swear words and details of harm. The run in `int` shows what it still stops |
| The judge is wrong, and 100 % blocks a release | It starts as advice. Editors see its sentence, can correct its instructions and lower the threshold |
| A conversation tries to trick the judge too | The runtime already tells each judge to treat the conversation as data |
| An environment already has many calling callers | Quality refuses more than 20 calls as today and says how many to switch off |
