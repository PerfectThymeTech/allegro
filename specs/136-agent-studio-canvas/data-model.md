# Derived view data

Nothing here is stored or sent to the runtime. The page derives it from the
loaded configuration on each change. Saved canvas positions keep their existing
browser record.

- **Agent card**: today's fields plus whether it is the entry agent, whether it
  has voice and text additions, and how many tools it can use.
- **Community group**: today's fields plus its states (default, unreachable,
  invalid, disabled). Routing adds the number of communities it can route to.
- **Edge**: source, target and one kind: fixed, routing, connection, handover
  or goodbye. Goodbye paths appear only on the v2 canvas.
