# Research: Console v2 · Judges score test conversations

Checked in the code on 2026-12-27.

| Decision | Reason | Not chosen |
| --- | --- | --- |
| One endpoint for rules and models | Only the runtime has handovers and tool calls (Q1) | Returning the trace to the management app: a second place would hold what the tools returned |
| The management app sends the transcript | It has it as long as the run exists, so judges without trace still work after the runtime has deleted the conversation | The runtime reads it too: every judge would then fail |
| One model call per request | The caller counts the two attempts, and a wait after a busy answer can't add a third | Both attempts in one request: a 429 on the second would start both again |
| Own audience and own claims for the permit | `TestPermitVerifier` accepts one audience and `StartPermit` allows no extra field, so the two permits exclude each other twice | An optional field in the start permit: one missed check would let it start a session |
| Permit bound to the body's SHA-256 | A stolen permit can't be used for another text or judge | Permit with only an expiry |
| Only the callers `evaluation-1` to `evaluation-3` | The key of a conversation is `sha256(tenant, caller)`, and user IDs from Entra are GUIDs | Reading the origin from the conversation record: a second store and one more read |
| Own small model adapter | `FoundryTextAdapter` needs a conversation slot and a work budget for each attempt, which would take capacity from people | Reserving a slot for judging |
| Look at the slots, take none | Judging waits when people need everything, and never blocks one of them | A slot of its own: people would have one less |
| Text as JSON in a user message, strict answer schema, checked again | Each text stays inside its field, and only a valid answer counts | Text between markers: a text can contain the marker |
| Score each conversation as soon as it has finished | The trace is kept for 1 day only, and results are separate documents, so there is no second writer on a running run | After the run has ended: the first conversations would lose the time of the whole run |
| Write `failedCallsFail` only when it is off | A stored summary must equal its own parsed form, so a written default would make every older judge unreadable. `exclude_if` does the same for optional fields already | A migration, or a special case when reading |
| Missing results are the queue | Recovery needs no extra state | A document per open job |
| Fixed result ID, create only | A second instance or a restart can't store a result twice | Search before write |
| `judgedAt` on the run | A restart looks only at runs that aren't done | Comparing 10,000 results of every old run |
| Judges remembered at the start | Results of a run stay comparable (Q2) | Reading the current version for each item |
| Assigned tools sent as the hashed names that the model sees | The stored call has only this name: `public_` and 32 characters of `sha256(toolId:action)` | A second list of names in the runtime |
| Limit for tries in memory | One instance, and a restart that forgets a minute does no harm | A stored counter |

**Findings**

- A failed tool call is stored as `failed: <code>`, a good one always as JSON. So the two can't be confused.
- A long history is shortened: a `condensed` entry replaces older ones. Handovers stay, but tool calls and
  most messages of the caller go, and turns are counted by these messages.
- `text_history_ttl` in `code/infra/terraform/app_environment/variables.tf` is 86,400 seconds and `int` sets no
  other value. The runtime's default and the documentation say 30 days. Q1 was asked with 30 days.
- `code/tools/scripts/check_modules.py --strict` fails for a module that only tests import, so each task
  that adds one also uses it.
- The tests compare the runtime's paths with `LIVE_ROUTES` and `ROUTE_PATHS`.
- The runtime's errors have the form `{"error": {"code": "…"}}`.
- The runtime already refuses a tool that isn't assigned or not read-only. Such a call is stored as
  `failed: capability_not_allowed`, so Tool use finds the attempt by its name also without the switch.
- `repository.read_revision` returns a revision that is no longer live, with its agents and tools.
- `send_turn` stops after 30 seconds. A judge call can take 30 seconds alone, so the client waits 40.
