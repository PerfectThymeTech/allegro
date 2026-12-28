# Research: Quality result before publishing

Read on the branch of [#466](https://github.com/PerfectThymeTech/allegro/pull/466) at `b8092bc` and on `main`.

| Decision | Reason | Not chosen |
| --- | --- | --- |
| Move the short answer about a draft or a version out of `services/quality_runs.py` and `state/quality.py` into one reader, `services/quality_result.py` | Today the service chooses the run, and the page's state decides what the banner calls it. The server can't ask a page's state | A second reading for publishing; importing the page's state on the server |
| The gate is a condition of `ConfigurationRepository.publish`, beside the approval of #355 | Every way to publish goes through it: drafts, the older pages, the API and the command for the default prompts. `initialize` doesn't, so the first configuration stays possible | A check in the draft service only, which leaves the other ways open |
| The draft service asks for the result of the view it is about to publish and hands the answer over | It is the content that is stored. The ETag of the draft refuses a change after the check | Trusting the page, or the fingerprint of an earlier request |
| The setting is `CALLER_QUALITY_GATE` with the only value `required` | Same form as `CALLER_DRAFT_APPROVAL` | A number or a list of datasets: the thresholds of the judges decide already |
| The result comes with `/draft/v1/review` | Releases and the Overview read it already, and it only ever answers for the person's own draft | A new endpoint |
| One new type of event with an outcome | The store, the list and the rule for its reader exist | A type for each outcome |

## Findings

**A publish can change the fingerprint of the same content.** Publishing sets the schema version from the
fields in use, and the fingerprint covers it. A draft keeps the version of the content it started from.
Measured with the real functions on a draft of a 2.1.0 configuration:

| Change in the draft | Draft | Published | Fingerprint |
| --- | --- | --- | --- |
| New name of an agent | 2.1.0 | 2.1.0 | same |
| First addition for voice | 2.1.0 | 2.2.0 | different |
| Empty addition for text | 2.1.0 | 2.2.0 | different |

So comparing the fingerprint isn't enough for FR-005, and it is left out. The gate isn't affected: it
compares the draft with the copy that the run made of the draft, both before the publish.

**A run without any judge never reaches the scoring.** The scoring only looks at runs with judges. A
Quality run whose datasets name no judge ends as "No verdict" at once, so a notification that is sent only
after the scoring would never come. The end of a run therefore sends it when there is nothing to score.

**A run that goes on has no verdict.** The counting answers with nothing until a run has ended, which looks
like a damaged result. The Quality page shows the progress instead. The reader needs its own answer for it.

**The Overview shows one line for each rule**, and the card keeps loading until every rule of a page that
the person may open has an answer. So the new rule also answers when evaluation isn't set up.

**An older console skips events of a type it doesn't know.** The list then shows the others.

**No environment and no Terraform variable sets the approval of #355.** A test only asserts that. The new
setting is treated the same.

Nothing is left to clarify.
