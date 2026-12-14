# Vision: agent-driven engineering projects

This guide describes the way of working that this repository supports. A
technical user works with a customer or partner, and agents turn what was
agreed into tracked, reviewed, working systems. The work runs as two
connected loops that never stop: the **customer lifecycle** and the
**development cycle**. Each loop feeds the other. Over time, the loops carry
a project through four stages: **Explore**, **Design**, **Prove**, and
**Scale**. The
[development cycle](process.md) describes the technical process in detail.

## The vision

The customer lifecycle:

- **The engineer owns the conversation.** The technical user talks to the
  customer or partner (internal or external) and asks questions about
  requirements, constraints, and feedback.
- **Conversations become records.** Each conversation is documented, for
  example from the Microsoft Teams transcript, so requirements, constraints,
  and decisions can be referenced later.
- **Records become issues.** Microsoft Copilot or Cowork turns the record
  into actionable tasks, a project plan, and documentation. Each actionable
  task becomes a GitHub issue, which gives tracking and accountability.
- **Learnings come back.** Microsoft Copilot or Cowork picks up what the
  development cycle learned and passes feedback and insights to the
  technical user and, through GitHub issue and pull request comments
  (including new or updated issues), to the agents.
- **Gaps start the next conversation.** Gaps and unclear details found with
  the customer are combined with those found during implementation and
  integration. They shape the next conversation with the customer.

The development cycle:

- **Issues are triaged and assigned.** Issues are ordered and assigned to
  agents.
- **Each issue runs through spec-driven development.** Agents go from spec to
  tasks to implementation and integration. People answer clarification
  questions and address analysis findings, approve work before implementation,
  decide escalated review threads, and merge.
- **Progress is monitored all the time.** The technical user follows the work
  from any device, and feedback from the technical user and the customer
  drives adjustments.
- **New gaps go back to the customer.** Gaps and unclear details found during
  implementation and integration are documented and handed to the customer
  lifecycle. They can also lead to new or updated issues.
- **Many issues run at once.** Issues move through this loop in parallel or
  one after another, so the loop never really stops.

## Four project stages

A project moves through four stages, in this order. The stages give the two
loops direction: they say what the conversations with the customer and the
issues in the development cycle should achieve right now. The loops don't
stop between stages. They run in every stage, and they produce the evidence
that a stage is done.

| Stage | Goal | Customer lifecycle focus | Development cycle focus | Main outputs | Moves on when |
| --- | --- | --- | --- | --- | --- |
| **1. Explore**<br>scoping | Agree on the problem, the users, and what success means | Discovery conversations: goals, constraints, priorities | First issues: research spikes and questions, no product code | Scope statement, success criteria, prioritized backlog | Scope and success criteria are agreed and written down |
| **2. Design**<br>architecture | Choose a solution shape that meets the constraints | Validate options and trade-offs with the customer | Architecture and proof-of-concept issues; decisions recorded | Architecture and decision records, proofs of concept | The architecture is accepted and the MVP scope is set |
| **3. Prove**<br>MVP | Prove value with real users, end to end | Demos and feedback on working software | Feature issues through the full SDD cycle; many in parallel | A working MVP and validated learnings | The MVP meets its success criteria, and the production requirements are known |
| **4. Scale**<br>production-grade system | Run reliably at scale | Operations feedback, new needs, and the roadmap | Hardening, security, operations, and new features | A production system and operational runbooks | Continuous: new needs start new issues, or a return to an earlier stage |

How a project moves between stages:

- **People decide, together.** The technical user and the customer decide,
  in the customer lifecycle, when a project moves to the next stage. They
  check the stage's "moves on when" criteria against evidence from the
  development cycle: merged work and the gaps that are still open. Agents
  never advance a stage.
- **No stage is skipped.** Every project passes through the stages in order.
- **Going back is allowed.** When gaps show that an earlier stage's criteria
  no longer hold, for example production feedback that needs a redesign, the
  technical user and the customer can decide together to return to any
  earlier stage. The loops keep running, now pointed at that stage's goal.
- **One GitHub milestone per stage.** Create a milestone for each stage
  (Explore, Design, Prove, Scale), and file
  issues into the current stage's milestone. The milestone shows which stage
  a project is in and how far along it is, on GitHub web and GitHub Mobile.
  This is a recommended practice; the repository doesn't automate it.

## Two connected loops across four stages
```mermaid
flowchart LR
    accTitle: Four project stages and two connected loops
    accDescr: Projects move through Explore, Design, Prove, and Scale in order, one GitHub milestone per stage. The technical user and the customer can jointly decide to return to an earlier stage. The customer lifecycle and development cycle run in every stage and exchange work and feedback.
    subgraph CL["Customer lifecycle (continuous)"]
        TU["Technical user<br/>talks to the customer,<br/>asks questions"]
        CU["Customer or partner<br/>answers, gives feedback"]
        DOC["Document the conversation<br/>Microsoft Teams transcript"]
        MC["Microsoft Copilot or Cowork<br/>tasks, plans, docs;<br/>picks up learnings"]
        GAP["Gaps and unclear details<br/>combined from both loops"]
        TU ~~~ GAP ~~~ DOC
        TU --> CU --> DOC --> MC
        MC -->|"shares learnings"| GAP
        GAP -->|"insights for the engineer;<br/>questions for next time"| TU
    end
    subgraph DC["Development cycle (continuous): many issues, in parallel or in sequence"]
        IS["GitHub issues<br/>one per actionable task"]
        TG["Triage and assign<br/>to agents"]
        SP["Spec to tasks<br/>GitHub Copilot agents"]
        IM["Implement and integrate<br/>checks, review, merge"]
        MO["Monitor progress from any device<br/>engineer and customer<br/>feedback drives adjustments"]
        NG["New gaps and<br/>unclear details"]
        IS ~~~ NG ~~~ MO ~~~ SP
        IS --> TG --> SP --> IM --> MO --> NG
        NG -->|"new or updated issues"| IS
    end
    subgraph ST["Project stages (one GitHub milestone each). Both loops run in every stage.<br/>Dashed arrow: back to an earlier stage (joint decision)"]
        direction LR
        S1["1. Explore<br/>scoping"] --> S2["2. Design<br/>architecture"] --> S3["3. Prove<br/>MVP"] --> S4["4. Scale<br/>production-grade system"]
        S4 -.-> S1
    end
    MC ==>|"tasks, plus feedback as<br/>issue and PR comments"| IS
    NG -.->|"learnings"| MC
    TU <-.->|"progress, questions, feedback"| MO
    classDef stage font-size:64px
    class S1,S2,S3,S4 stage
```

Projects move through Explore (scoping), Design (architecture), Prove (MVP),
and Scale (production-grade system), without skipping a stage. Each stage has
one GitHub milestone and gives direction to both the customer lifecycle and
the development cycle, which run continuously in every stage. The technical
user and the customer can decide together to return to any earlier stage
when gaps show that its exit criteria no longer hold. The loops exchange
work and feedback in two directions:

- **Customer lifecycle to development cycle: GitHub issues.** Microsoft
  Copilot or Cowork creates one issue per actionable task, and adds feedback
  as issue and pull request comments.
- **Development cycle to customer lifecycle: Microsoft Copilot or Cowork and
  the technical user.** New gaps and learnings return to Microsoft Copilot or
  Cowork, which relays feedback and insights to the technical user alongside
  questions for the next customer conversation. The technical user exchanges
  progress, questions, and feedback with the running work. Feedback from
  the technical user and customer drives adjustments.

## Detailed view

![Four project stages across the top, left to right: Explore (scoping), Design (architecture), Prove (MVP), and Scale (production-grade system), with a dashed arrow back to an earlier stage. Below them, two connected loops with product icons that run in every stage. Left, the customer lifecycle: technical user, customer or partner, document it (Microsoft Teams), Microsoft Copilot or Cowork, and gaps and unclear details. Right, the development cycle: GitHub issues, triage and assign, spec to tasks (GitHub Copilot agents), implement and integrate (GitHub Actions), monitor and feedback (GitHub Mobile, VS Code, Copilot CLI), and new gaps and unclear details. Green arrows connect the loops.](diagrams/assets/lifecycle-detailed.svg)

The band across the top shows the four stages, one GitHub milestone each.
The dashed arrow under it leads back to an earlier stage, which the technical
user and the customer decide on together; no stage is skipped. Both rings
below run clockwise in every stage. Green arrows connect the loops: the solid arrow
hands off work to GitHub issues, and the dashed arrows carry feedback. In
the development cycle, new gaps can lead to new or updated issues. Gaps and
learnings also flow back to Microsoft Copilot or Cowork, which shares feedback
and insights with the technical user alongside questions for the next customer
conversation. The bottom arrow shows the monitoring exchange: feedback from
the technical user and customer drives adjustments. The cards in the middle
of the development cycle stand for many issues at different steps.

**Customer lifecycle**

| Step | Who | Tool | Output |
| --- | --- | --- | --- |
| Talk to the customer and ask questions | Technical user | Meetings | Answers, requirements, constraints, feedback |
| Answer and give feedback | Customer or partner | Meetings | Decisions and priorities |
| Document the conversation | Technical user | Microsoft Teams transcript | A record to refer back to |
| Turn the record into tasks, plans, and documentation; relay learnings from the development cycle | Microsoft Copilot or Cowork | Microsoft Copilot or Cowork | GitHub issues; feedback and insights for the technical user; feedback for agents in issue and pull request comments |
| Combine gaps and unclear details from both loops | Technical user, Microsoft Copilot or Cowork | Microsoft Copilot or Cowork | Questions for the next conversation |

**Development cycle**

| Step | Who | Tool | Output |
| --- | --- | --- | --- |
| Track each actionable task | Microsoft Copilot or Cowork, technical user | GitHub Issues | One issue per task |
| Triage, order, and assign to agents | Technical user, agents | GitHub Issues | Assigned issues |
| Go from spec to tasks with the human gates | GitHub Copilot agents, technical user | This repository (Spec Kit) | Spec, plan, and tasks |
| Implement and integrate | GitHub Copilot agents, reviewers | GitHub Actions, pull requests | Checked, reviewed, merged changes |
| Monitor progress and give feedback | Technical user, customer | GitHub Mobile, GitHub web, VS Code, Copilot CLI | Adjustments to the running work |
| Document new gaps and unclear details | Agents, technical user | Issues and pull requests | New or updated issues; learnings for the customer lifecycle |

## The technical process

The development cycle is the one this repository defines in
[the development cycle](process.md): each issue gets one feature directory,
one branch, and one pull request. Agents specify, clarify, plan, implement,
and converge, and people answer questions, approve, and merge. Because the
work runs in GitHub Copilot's cloud environments, it keeps going around the
clock, and you can follow and steer it from any device
([devices](devices.md), [any-device diagram](diagrams/any-device.md)).
Work from the customer lifecycle enters this process as GitHub issues.
Clarify questions and review comments are how agents ask the technical user
about unclear details, and the gaps they find flow back to the customer
lifecycle.

## What this repository provides

- **Structure for the development cycle.** Issue forms, the
  specification-first pipeline, the gate ledger, and the constitution turn
  each issue into a reviewable specification, plan, and implementation.
- **Automation.** GitHub Actions and agentic workflows run the checks, gates,
  reviews, and review triage, so the cycle doesn't depend on someone being
  online.
- **Collaboration and tracking.** Issues, pull requests, and the status block
  on each pull request show who is doing what, what is waiting for a human,
  and how to continue. They are also where feedback from the customer
  lifecycle lands.
- **Integration points.** Microsoft Copilot or Cowork feeds issues and
  comments in and picks learnings up. GitHub Copilot, the web, GitHub Mobile,
  VS Code, and the Copilot CLI work on the issues.
- **A path to production.** The same two loops carry a project through the
  [four stages](#four-project-stages): Explore, Design, Prove, and Scale,
  from scoping and architecture to an MVP and on to a production-grade
  system.

See [the overview diagram](diagrams/overview.md) for the issue-to-merge flow
and [setup](setup.md) for what is configured.

## Icon credits

Icons live in `docs/diagrams/assets/icons/`.

| Icon | Source | License |
| --- | --- | --- |
| GitHub, GitHub Copilot, GitHub Actions | [Simple Icons](https://simpleicons.org) 13.21.0 (unofficial third-party copies of the brand marks) | CC0 for the files; the marks remain trademarks of GitHub, Inc. |
| Person, meeting (for Microsoft Teams), Copilot or Cowork spark, editor (for VS Code or Copilot CLI), phone (for GitHub Mobile), question mark (for gaps and unclear details) | Drawn for this repository as generic stand-ins, because no suitable official or Simple Icons file was available | Same license as this repository |

The diagram labels each product in text, so its meaning doesn't depend on the
icons. Swap in official icons by replacing the files and updating the inline
copies in the SVG, if a product's brand guidelines allow it.
