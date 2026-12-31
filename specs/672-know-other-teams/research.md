# Research: An agent knows what the other teams do

## R1: Where the text comes from

- **Decision**: `destinations` in `handover_rules.py` builds it from the published configuration in each step.
- **Rationale**: Text and voice share this list, and it already reads the descriptions for Routing. R16 gets the new
  text without a new publish (FR-005).
- **Alternatives considered**: Adding the text to the instructions of each agent would put it far from the choice that
  it explains, and the check of the size couldn't leave it out together with the handover. Adding it when a revision is
  published wouldn't reach R16.

## R2: How the text is shortened

- **Decision**: A fixed list of six pairs of lengths. The first one that keeps the text within 1,000 characters is used.
- **Rationale**: The answer to Q2 asks for little code and allows a fixed length. With 200 and 100 characters, one
  community with two agents needs less than 500 characters. That is R16.
- **Alternatives considered**: Sharing out the room exactly uses more of the 1,000 characters, but needs more code and
  gives texts that are hard to predict. One fixed length alone would drop everything at once with several communities.

## R3: How an agent says that it isn't sure

- **Decision**: One more value, `not sure` with a space, in the closed list of the existing argument `community_id`,
  explained in the description of this argument.
- **Rationale**: This is the answer to Q1. The argument stays required, so an agent always decides, and there is no
  second handover to Routing that could be mixed up with the first. The description of an argument isn't cut and
  doesn't count toward the 1,000 characters of the text. It is still part of the size of the request.
- **Alternatives considered**: With an optional argument, leaving it out by mistake would look like "not sure". A
  second handover to Routing would need its own name and its own check. `not_sure` could be the ID of an imported
  community (Q13).

## R4: How Routing stays limited

- **Decision**: The running transfer stores the own community as the sign for "not sure" (Q13). The allowed
  communities are worked out from the community in which the conversation still is.
- **Rationale**: The conversation keeps its community while Routing is active. So nothing else has to be stored, also
  for a text conversation that goes on later. The same helper gives the choices of the agent, so both can't differ.
- **Alternatives considered**: Storing the word `not_sure` could mean a community in a later revision. A new field would
  break the previous version, which refuses unknown fields. A stored list of communities can also become outdated. No
  limit at all would contradict the answer to Q1, and Routing could send the caller back to the team that couldn't
  help.

## R5: What is left out of a request that is too large

- **Decision**: First the whole new part of all handovers at once, then handovers as today.
- **Rationale**: The rest is exactly today's request, so nothing that fits today can fail (Q5). One step is enough,
  because the new part has at most about 1,000 characters for each handover.
- **Alternatives considered**: Going through the six pairs of lengths again saves little text and adds steps to the
  search. Leaving out only the text but not `not sure` would make the smallest request larger than today.
