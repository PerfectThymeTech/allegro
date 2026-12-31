# Research: An agent can return to its own team

## R1: Where the way back is added

- **Decision**: In `destinations` in `handover_rules.py`, as a `peer`.
- **Rationale**: The offer to the model and the check when a handover is applied both use this list. Text and
  voice share it. The kind `peer` already means a handover within a community, so events, records and the
  console need no new value.
- **Alternatives considered**: Adding arrows when a configuration is published would not reach R16 and would
  show arrows that nobody drew. Offering the own community through Routing costs one more handover, and
  Routing could send the caller back to the same agent.

## R2: What the agent knows about the entry agent

- **Decision**: One sentence at the end of the entry agent's description says that it also takes requests
  that the agent can't handle and that fit no other handover.
- **Rationale**: An editor describes only the entry agent's own topic. A request for a third agent of the
  community would then seem to fit nobody. Routing's list already ends the text of an entry agent this way.
- **Alternatives considered**: Listing all agents behind the entry agent makes the text long and names agents
  that can't be chosen. Leaving the description alone keeps part of the fault.

## R3: How agents are told not to pass a request back

- **Decision**: The runtime adds a short text in each step once another ordinary agent had the request.
- **Rationale**: A published revision stores its platform rules. Changing the shipped rules would need a new
  publish and would not reach editors' own rules (FR-005). The runtime already adds a text this way for the
  first answer of a conversation.
- **Alternatives considered**: Not offering the agents that already had the request was option B of Q1 and
  was not chosen, because a request with two parts could get stuck.

## R4: How the caller gets an answer at the limit

Each model step, tool call and handover counts as one step, up to 8. In a loop the model steps are 1, 3, 5
and 7, and the handover at step 8 leaves no step for the answer.

- **Decision**: At step 7 or 8 the model can only answer.
- **Rationale**: A handover at step 7 would use step 8, and the next agent could not answer. So nothing that
  works today is lost. The limits keep their values (FR-010).
- **Alternatives considered**: One more step for the answer raises the limit. A fixed sentence instead of the
  model can't say what the agent can do (Q1).

## R5: How much time is kept in a loop

`docs/capacity.md` records for a handover a median of about 1.7 to 2.9 s, up to 4.1 s for 90 % and 6.89 s at most.

- **Decision**: 40 % of the time of the request: 8 s in text and 12 s in voice. It applies only once a request
  has come back to an agent that already had it.
- **Rationale**: A step that starts just before this point and takes 6.89 s still leaves about 1 s, and one
  of 4.1 s about 4 s. At the usual speed a loop reaches the step limit first, so this only matters when
  answers are slow.
- **Alternatives considered**: 30 % would leave no time after the slowest handover. Applying it to all requests
  would take tools away from slow requests without a loop. Cancelling a running model step at a fixed time
  is more complex and could cut off an answer that has begun.

## R6: The Handovers tab

- **Decision**: A row without an item to remove, with the wording of the other rows of colleagues.
- **Rationale**: The tab already shows such rows as locked, and the number of removable handovers in the
  header stays right. The shared examples keep both sides equal.
- **Alternatives considered**: A sentence above the list, as for Routing, can't say why the entry agent isn't offered.
