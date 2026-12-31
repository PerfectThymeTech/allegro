# Research: An agent can return to its own team

## R1: Where the way back is added

- **Decision**: In `destinations` in `handover_rules.py`, as a `peer`.
- **Rationale**: The offer to the model and the check when a handover is applied both use this list. Text and
  voice share it. The kind `peer` already means a handover within a community, so events, records and the
  console need no new value. It comes last in the list and is `optional` (Q6), like the further agents of
  Routing. The existing code then leaves it out of a request that would be too large, and today's handovers
  keep their names.
- **Alternatives considered**: Leaving out only the sentence of R2 first needs a second order next to the
  existing one. Adding arrows when a configuration is published would not reach R16 and would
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

- **Decision**: The runtime adds one fixed sentence in each step once an ordinary agent handed the request over.
- **Rationale**: A published revision stores its platform rules. Changing the shipped rules would need a new
  publish and would not reach editors' own rules (FR-005). The runtime already adds a text this way for the
  first answer of a conversation. The history shows only the number of a handover and that it was applied, so
  the sentence must work without knowing who had the request.
- **Alternatives considered**: Naming the agents that had the request makes the text longer without a limit
  that the size check could use (Q6), and the names don't appear in the list of handovers. Not offering the
  agents that already had the request was option B of Q1 and was not chosen, because a request with two parts
  could get stuck.

## R4: How the caller gets an answer at the limit

Each model step, tool call and handover counts as one step, up to 8. In a loop the model steps are 1, 3, 5
and 7, and the handover at step 8 leaves no step for the answer.

- **Decision**: At step 7 or 8 no handover is offered, and no tool either if the request was handed on before.
- **Rationale**: A handover at step 7 would use step 8, and the next agent could not answer. So nothing that
  works today is lost. The limits keep their values (FR-010).
- **Alternatives considered**: One more step for the answer raises the limit. A fixed sentence instead of the
  model can't say what the agent can do (Q1).

## R5: No rule about the time

- **Decision**: Only the steps count (Q5). The limits of 20 s in text and 30 s in voice stay, with today's message.
- **Rationale**: In `int`, a model step took 1.1 to 1.6 s on 31 December, 01:35 to 01:38 UTC, with one of 4.7 s
  (`test.model.request`, measured by the maintainer). Eight steps are over after about 10 to 13 s, so the step
  limit ends a loop before the time does. A very slow model or tool is a different fault.
- **Alternatives considered**: Keeping the last 40 % of the time for the answer was the earlier plan. It adds a
  rule, and a slow step that starts before that point can still use up the time. Stopping a running model step
  closes that gap, but adds more rules and could cut off an answer.

## R6: The Handovers tab

- **Decision**: A row without an item to remove, with the wording of the other rows of colleagues.
- **Rationale**: The tab already shows such rows as locked, and the number of removable handovers in the
  header stays right. The shared examples keep both sides equal.
- **Alternatives considered**: A sentence above the list, as for Routing, can't say why the entry agent isn't offered.
