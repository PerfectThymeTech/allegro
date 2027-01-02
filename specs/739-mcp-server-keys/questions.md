---
feature: 739-mcp-server-keys
gate: implement
round: 1
status: open
---

# Open questions: implement round 1

T002 to T006 are built. The next task, T001, waits until #750 is in `main`. One decision is needed before the
work goes on. Answer it in one comment on the pull request, together with the news about #750, for example:

`@copilot #750 is in main. Q22: A`

The earlier questions Q9 and Q10 and their answers are in the
[version before this one](https://github.com/PerfectThymeTech/allegro/blob/1be6140b/specs/739-mcp-server-keys/questions.md)
and in the [clarifications](spec.md#clarifications).

## Q22: Limit of lines

**Question:** 691 of 850 new lines of product code are used, and the rest will probably need 200 to 390 more. What should happen?

Why it matters: The plan had 350 lines for the finished part, which needed almost twice as many. It has about 200 for the rest: the sign-in in a version, the page, the calls of agents and the check before publishing. That gives 890 to 1,080 lines in total.

**Recommended:** Option A: The open tasks are what makes the finished part usable, and nothing in them is extra.

| Option | Description |
| --- | --- |
| A | The limit becomes 1,100, and all open tasks stay in this pull request |
| B | The limit stays 850. "Keys without a server" and missing keys before publishing (T011) become an own issue. This saves 50 to 100 lines and may still not be enough. The changed tasks need your approval again |
| Short | Your own resolution |
