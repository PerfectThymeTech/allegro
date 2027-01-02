---
feature: 723-add-mcp-servers
gate: implement
round: 2
status: answered
---

# Question during implementation: size

You asked me to ask again only above 1,550 new lines of product code. There are 1,550 now, with T001 to T009
and the corrections of the independent review. T010, the states and **Allow again**, is missing, and with it
there are 1,756. Nothing is live: the setting is off everywhere.

## Q12: Size with the states and Allow again

**Question:** T010 brings the product code to about 1,750 new lines instead of at most 1,550. May it, or should a part be left out?

**Recommended:** Option A: the issue asks for the states and **Allow again**, and no smaller part brings it below 1,550.

| Option | What happens | New lines at the end |
| --- | --- | ---: |
| A | Build T010 as approved. I stop and ask again above 1,850 | about 1,750 |
| B | Leave out the list of servers. The Tools tab still says **Changed**, and to compare a tool an editor enters the address again | about 1,700 |
| C | Move T010 to an issue of its own. A changed tool is still refused, but the console doesn't say why. To allow it again, an editor adds the address again | 1,550 |

B and C change the approved design, so I would ask you to approve it again. The comparison side by side stays
in A and B.

### Where the lines are at the end

| Part | Plan | Now | With T010 |
| --- | ---: | ---: | ---: |
| Console: rules and calls | 362 | 740 | 743 |
| Console: pages | 504 | 714 | 917 |
| Setting and network | 29 | 33 | 33 |
| Runtime | 35 | 63 | 63 |
| **Together** | **930** | **1,550** | **1,756** |

The last column is measured, not estimated: I wrote T010 outside this branch to count it. 252 existing tests
pass with it. Its own tests and the browser tests are still missing, so a few lines can change. 186 lines are
removed, so the difference is about 1,570.

Why it is more than I said for Q11:

- **T010 needs about 205 lines, not 115.** My estimate was wrong. The list of servers, the check in the
  background and the comparison each need a part of the page and of its state.
- **The independent review needed 67 lines, not 20.** Most of them refuse descriptions of inputs that open an
  address or keep the program busy. See *Independent review of the built rule* in [research.md](research.md).

**Answer:** A, at most 1,850 new lines ([comment](https://github.com/PerfectThymeTech/allegro/pull/725#issuecomment-8306307644) by @marvinbuss).
The list of servers, the states and **Allow again** belong to the feature, because an editor has to be able to
manage the servers. The independent review goes into the pull request with its findings and what was done about
each of them.

## How to answer

Comment on the pull request, for example `@copilot Q12: A`, or name another limit:
`@copilot Q12: A, but at most 1,800`.

## Answered before

You asked me to stop if the product code grows clearly beyond the plan, for example to more than 1,050
new lines. With 6 of 11 tasks done there are 1,010, and the next task would pass the limit. Nothing is
live: the setting is off everywhere, and an editor can't save a server yet.

**Q11: Size of the product code**

The question was: the feature will need about 1,480 new lines instead of 930. May it, or should a part be left out?

Recommended was option A: no single part brings it below 1,050, and the issue asks for each of them.

| Option | What happens | New lines at the end |
| --- | --- | ---: |
| A | Build everything as approved. I stop and ask again above 1,600 | about 1,480 |
| B | Leave out **Not reachable** in the list of servers and **Try it** for saved tools | about 1,430 |
| C | Move **Try it** to an issue of its own. Editors then allow tools without having seen a result | about 1,330 |

B and C change the approved design, so I would ask you to approve it again.

**Where the lines were**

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
