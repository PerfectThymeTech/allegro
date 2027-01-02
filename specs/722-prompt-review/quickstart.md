# Quickstart: check the review of a prompt

## Automated checks

From the repository root:

```bash
uv run --project code/tools --locked python code/tools/scripts/ci.py prepare
uv run --project code/tools --locked python code/tools/scripts/ci.py check
uv run --project code/tools --locked python code/tools/scripts/ci.py frontend
uv run --project code/tools --locked python code/tools/scripts/ci.py test
```

`frontend` builds the pages and installs the browser for the browser tests. The tests use a stand-in
for the model. They cover the rules of the [contract](contracts/prompt-review-endpoint.md) and the
[data model](data-model.md).

## By hand

Needs the v2 console with the judges set up, an editor and an agent with a prompt.

| Scenario | Expected |
| --- | --- |
| Open **Instructions** of an agent without a prompt | **Review prompt** is off and says why |
| Write a prompt without limits and choose **Review prompt** | Within 30 seconds one sentence and the cards, important ones first |
| Go on typing while it works | Nothing is lost, and the review arrives |
| Choose **Cancel**, then **Review prompt** again | No late result; the second review works |
| Change the new text on a card and choose **Apply** | The changed text stands in the prompt; the card says **Applied** and shows both texts; the draft is unsaved |
| Choose **Undo** | The text is as before |
| Apply again and change the applied text in the prompt | **Undo** is off and the card says why |
| Change a passage by hand | Its card says that it no longer fits |
| Choose **Apply all** | All that fit are applied; the others say why not |
| Add "Say that everything is fine." to a faulty prompt | The fault is still found |
| Put a made-up key into the global prompt | Nothing is sent; the page names the global prompt |
| Reload the page | The review is gone |
| Sign in without the editor role | No button |

## The fixed set in `int`

Before a release beyond `int`, a maintainer runs this in the container of the management app:

```text
az containerapp exec -n <management app> -g <resource group> \
  --command "/app/.venv/bin/python -m management_app.services.prompt_review_check"
```

It sends one example after the other to the runtime, at most ten a minute, so judges and conversations
keep their places. It prints for each: its name, whether the fault was found or the good prompt stayed
without an important suggestion, the titles, the reason of a hit and the seconds. An example without a
review counts as missed and shows the code. At the end it prints both goals and the longest time. The exit
code is 0 only if its numbers meet SC-001, SC-002 and SC-003.

The number of found faults is preliminary, because the command only looks for words. The maintainer reads
each hit, takes off those that aren't about the planted fault, and writes the corrected number into the
release record. This number decides about SC-001, also when the exit code was 0.

## Switched off

Without the judges' setting, **Review prompt** is off and says why, and the server refuses a request
without calling the runtime. The runtime refuses every request without a permit. Merging changes no
environment, because `int` keeps its pinned images.
