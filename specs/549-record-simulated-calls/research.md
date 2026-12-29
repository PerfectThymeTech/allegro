# Research: Console v2 · Record and play the voice calls of simulated callers

Everything here comes from reading the code and documents on this branch. Nothing was tried in Azure.

## Decisions

| Topic | Decision | Why | Rejected |
| --- | --- | --- | --- |
| Owner of a recording | A new field `ownerId` in the signed claim, for the two sources of simulated calls | The runtime makes the owner from `actorId`, which for these calls is a technical name that also limits conversations. Without a change, nobody could delete | The starter as `actorId`: calls would collide with each other and with the starter's Test Lab session. An owner kept only in the console: the rules for deleting read the owner from the recording |
| Version of the claim | Stays `v: 1` | Nothing has issued these two sources so far, so no permit with the old form exists. Test Lab's claim is unchanged | `v: 2`, which would need two forms in the runtime for no user |
| Which refusal goes | Only the one for the answering side. A claim with `callerSha256` is still refused | One recording has both voices. The caller's side would be a second one | Removing the whole refusal |
| Does the runtime support it | One more field in its status, only while it records | An older runtime refuses the whole call. The status is authenticated and already read for Test Lab. The console before this feature is strict, so it has to be updated first, as for `audio` | A response header, which older consoles would ignore: no order needed, but a second way to say the same thing. Trying the call and repeating it without the claim: slower, and a refusal has no clear cause |
| Recording gone during a run | Ask before each recorded call, else call without the claim | A recording must never cost a call | Asking once for the run |
| ID of the recordings | Random and stored with the call or run | The runtime needs 32 hexadecimal digits that are never used again. Run numbers are neither | A hash of the number, which could be guessed |
| State of a recording | Asked when a result is opened | It changes without the console: expiry, deletion | A copied state in the result |
| Calls that no judge failed | A list **Recorded calls** on Quality (Q5) | The page opens only failed conversations today | A list of all conversations, which would be a new view |
| Who deletes | The browser, through the existing route | Session, origin, CSRF, audit and continuing after `202` are there | A second way through the page's events |
| Deleting before the end | The route looks up the run and answers `409` | A finished deletion answers `204` for a day, also if a later call was recorded since | Only hiding the button. Trusting the state of the recordings, which says nothing about later calls |

## Checked facts

- `RecordingPolicy.decide` needs `slot.actor_key == permit.actor_key` and uses that key as owner.
- The recorder allows five recordings at a time. A refused one gives `"recording": {"active": false}`,
  and the call goes on.
- The owner key is the SHA-256 of tenant and actor on both sides. A run's `started_by` is the same actor ID.
- After a finished deletion, the audit record of the run lives for one day, and a repeated request answers
  `204`. Later it answers `404`, because nothing is left.
- `evaluation-records` expire 30 days after their last change, recordings 30 days after their start. So a
  result lasts at least as long as its recording.
- Stored models refuse unknown fields. New values are therefore left out when they are missing, as
  `channel` is.

## Open until `int`

How a real call sounds in the recording, and how long storing takes after its end. Test Lab waits up to 60
seconds, and this feature uses the same limit.
