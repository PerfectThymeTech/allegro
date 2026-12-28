# Research: Limits per account, and removing saved evaluation content

Read and tried in the installed Reflex 0.11.0 and MSAL 1.39.0, in the current code, and in the open changes
[#482](https://github.com/PerfectThymeTech/allegro/pull/482) (runbook) and
[#483](https://github.com/PerfectThymeTech/allegro/pull/483) (guard). No open question is left.

## What an unfinished sign-in keeps

- **Decision**: only the data of the flow. The MSAL application is built again to finish it.
- **Rationale**: measured, an entry takes about 10.2 KB with the application and 1.6 KB without. For 10,000 that
  is about 100 MB or 16 MB of the 1 GiB of the container. MSAL needs only the flow data to finish.
- The price is one more request for the tenant's public configuration at `login.microsoftonline.com`, which the
  sign-in needs at this moment anyway. The limit of five seconds covers both. A finished sign-in
  holds one of the 4 places for such requests a little longer, and that limit stays as it is.
- **Alternatives considered**: one application for everybody would collect the tokens of all people in its cache.
  Keeping the application works too, but uses six times the memory for something that anybody can start.

## Which entry is the oldest

- **Decision**: the order in which entries were added, for both kinds of sign-in.
- **Rationale**: a Python `dict` keeps this order, and extending a sign-in replaces its value in place. All
  unfinished entries live equally long, so the first one is also the next to expire.
- **Alternatives considered**: ending the sign-in that wasn't used for the longest time needs a write at every
  event, and the answer to Q1 asks for the oldest one.

## When a page can be forgotten

- **Decision**: at the next connect, when it has no connection, the time from the configuration has passed, and
  Reflex has no state for it.
- **Rationale**: `StateManagerMemory` drops a state `redis_token_expiration` seconds (3,600 by default) after its
  last use. Despite its name, this setting also counts for the memory. Work in the background can use the state
  after the connection is gone and so renew it. With the time alone, the console would then forget a page whose
  state still exists, and another account with its token could take it over.
- Reflex keeps states under the client token itself, and the guard knows only hashes. Hashing up to 5,000
  tokens takes a few milliseconds and happens only when a page is due.
- **Alternatives considered**: a timer needs a task with its own start and stop and gains nothing, because the
  list only matters when a page connects. Keeping the client tokens in the guard would put secrets in one more
  place.

## Counting per account

- **Decision**: count the entries of the account in the two lists at each connect.
- **Rationale**: there are at most 5,000 and 2,000 entries. `connect` has no `await`, so two pages can't both take
  the last place.
- **Alternatives considered**: separate counters can drift from the lists.

## Removing an item

- **Decision**: a manual procedure with queries and single deletes, item first.
- **Rationale**: an item is one document (`evaluation-item-v1`, ID `<kind>-<32 hex>`), and each version is another
  one (`evaluation-version-v1`, ID `<item ID>-v<N>`, field `itemId`), all in the partition `default`. An item
  without a version makes a page report damaged data. A version without its item is never shown.
- An archived item keeps everything. Its name can be different in older versions, so the search reads the
  versions.
- What stays is in the table of [data-model.md](data-model.md). It was read from the stores and from #482.
- **Alternatives considered**: a script or a button is out of scope. Deleting everything of a kind is too much.
