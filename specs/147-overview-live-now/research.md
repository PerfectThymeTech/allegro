# Decisions

- **One shared result in the management app.** The app runs as one replica
  (`outputs.tf`), so one result in memory serves every browser. An attempt that
  started less than 5 seconds ago is reused, also when it failed, so **Retry**
  can't add load. A closed tab doesn't cancel a read that others wait for.
  Rejected: a server loop, which reads even when nobody looks; and a shared store,
  which the size doesn't justify.
- **The browser asks, the server decides.** A timer in the frame triggers a normal
  Reflex event, like the other Overview reads. Rejected: a new HTTP endpoint, which
  the issue rules out; and a page-load handler, which can't pause for a hidden tab.
- **The badge follows the draft revision, not `Registry.badges()`.** `badges()` runs
  for every page and must not use the network, and its values change only with the
  session. The Overview link takes the live count as a property instead, like Agents
  takes the draft revision.
- **Age comes from the server, waiting time from the browser.** Each request carries
  the browser's own time, which the answer returns beside the age of the values.
  Age now = age in the answer + browser time since the request. This stays right
  when the browser's clock is wrong, after a reload and after sleep, and lets
  elapsed times count without a read. Rejected: comparing the browser's clock with
  the server's, which a wrong clock breaks.
- **Failed names fail the refresh.** Otherwise every row would say "Unknown agent".
  Names are read only when something is running.
- **No alert on failure.** `error_state` is an alert and would announce a failure
  nobody caused. The card uses `empty_state` with **Retry**.
- **`legend` stays as it is.** Its keys are a solid and a dashed line, so the split
  bar uses the same two styles and doesn't rely on colour.
- **Log only a changed outcome.** One entry per read would be up to 17,280 a day.
