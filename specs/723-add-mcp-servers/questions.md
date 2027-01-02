---
feature: 723-add-mcp-servers
gate: implement
round: 1
status: answered
---

# Question during implementation: size

You asked me to stop if the product code grows clearly beyond the plan, for example to more than 1,050
new lines. With 6 of 11 tasks done there are 1,010, and the next task would pass the limit. Nothing is
live: the setting is off everywhere, and an editor can't save a server yet.

## Q11: Size of the product code

**Question:** The feature will need about 1,480 new lines instead of 930. May it, or should a part be left out?

**Recommended:** Option A: no single part brings it below 1,050, and the issue asks for each of them.

| Option | What happens | New lines at the end |
| --- | --- | ---: |
| A | Build everything as approved. I stop and ask again above 1,600 | about 1,480 |
| B | Leave out **Not reachable** in the list of servers and **Try it** for saved tools | about 1,430 |
| C | Move **Try it** to an issue of its own. Editors then allow tools without having seen a result | about 1,330 |

B and C change the approved design, so I would ask you to approve it again.

### Where the lines are

| Part | Plan | Now | At the end, estimated |
| --- | ---: | ---: | ---: |
| Console: rules and calls | 362 | 480 | 645 |
| Console: pages | 504 | 441 | 746 |
| Setting and network | 29 | 30 | 30 |
| Runtime | 35 | 59 | 59 |
| **Together** | **930** | **1,010** | **1,480** |

Still to come are **Try it** (T006, about 150 lines), **Save** (T007, about 130), the call of an allowed
tool with its comparison (T008, about 55), the states and **Allow again** (T010, about 115), and fixes
from the independent review (T011, about 20).

147 lines were removed so far, so the difference is 863 now and would be about 1,320 at the end. The limit
is passed in both ways of counting. My forecast of about 1,170 after T004 was too low, and the numbers
above are estimates too.

Why it is more than planned:

- **The page.** The steps *Address* and *Tools* alone took about as many lines as the plan had for the
  whole page: 349 of 335. They handle a slow or late answer, a changed address, the keyboard and a
  narrow screen.
- **The rules in the console** (480 instead of 362 so far). Part of it is existing code that moved, so
  that listing and calling share one way to a server.
- **The runtime.** The model takes at most 1,024 characters as the description of a tool, and
  `microsoft_docs_fetch` has 1,065. The rest now goes into the description of the inputs, so nothing is cut.

**Answer:** A, but at most 1,550 new lines ([comment](https://github.com/PerfectThymeTech/allegro/pull/725#issuecomment-8304555795) by @marvinbuss).
**Try it** stays. Where T006 to T010 allow two ways, take the one with fewer states on the page; one sentence
is enough for everything that can go wrong during a try. Ask again only above 1,550.

## How to answer

Comment on the pull request, for example `@copilot Q11: A`, or name another limit:
`@copilot Q11: A, but at most 1,500`.
