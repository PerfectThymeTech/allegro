# Allegro

Two independently owned Python services: a FastAPI conversation runtime and a Reflex management
application. Default startup is credential-free; configured browser conversations require
explicit reviewed resources. Local synthetic tests are not live-provider or device qualification.

- [Setup and verification](docs/development-setup.md)
- [Architecture](docs/architecture.md)
- [Community, agent and published-test configuration](docs/configuration-guide.md)
- [Management frontend: pages, roles and conventions](docs/management-frontend.md)
- [Repository ownership](docs/repository-layout.md)
- [Operational runbooks](docs/runbooks/README.md)
- [Which data Allegro keeps](docs/stored-data.md)
- [Versioned application contracts](code/contracts/README.md)
- [Current feature implementation and open qualification gates](specs/002-multimodal-agent-management/tasks.md)

Maintained documentation lives only under `docs/`. Feature specifications remain under `specs/`;
historical acceptance records retain their original scope, results and deferred gates.

## How Allegro is built

Allegro uses the [agentic-engineering](https://github.com/PerfectThymeTech/agentic-engineering)
harness: GitHub issues become merged pull requests through Spec-Driven Development. Copilot agents
specify, plan, build and review; people answer the questions, approve the plan and merge.

```text
Issue ─► specify ─► clarify loop 🧑 ─► plan/tasks ─► analyze loop 🧑 + approval
      ─► implement ─► converge loop ─► reviews ─► review triage (🧑 escalations) ─► merge 🧑
```

1. Open an issue with the *Feature request (SDD)* form and add the `sdd:ready` label, or run
   `/speckit-agentic-start <issue>` in VS Code, the Copilot CLI or the Copilot app.
2. Answer questions when the issue or pull request gets `sdd:needs-input`
   (`@copilot Q1: A, Q2: yes`), and approve the plan with `@copilot approve`.
3. Mark the pull request ready. The label `sdd:re-triage` starts review triage, which handles the
   review comments. Answer each escalated thread in the thread with `triage: apply`,
   `triage: reject <reason>`, or `triage: <instructions>`. Then add the label again, so that triage
   carries them out. You can ask `triage: explain <question>` first, but an explanation
   leaves the thread open; reply with a decision afterward. Once the threads are resolved, merge.

New features use the issue number as the feature number (`specs/<NNN>-<slug>/`) and record their
gates in `gates.md`. Features 001–008 predate the harness and keep their numbers. Uncertain ideas
can go through an [idea assessment](docs/assessment.md) first.

| Document | Contents |
| --- | --- |
| [Vision](docs/vision.md) | The harness's vision: the customer lifecycle and the development cycle as two connected loops that carry a project through four stages: Explore, Design, Prove, and Scale |
| [Process](docs/process.md) | One feature from issue to merge, answer formats, labels, the ledger, troubleshooting |
| [Harness setup](docs/setup.md) | Manual steps, secrets, models, notifications, public repositories, upgrading Spec Kit and gh-aw, changing the harness |
| [Versioning](docs/versioning.md) | The adopted harness version and how to upgrade it |
| [Devices](docs/devices.md) | Working from the web, GitHub Mobile, the Copilot app, IDEs and the CLI |
| [Review guidelines](REVIEW.md) | What every reviewer, person or agent, checks |
| [Constitution](.specify/memory/constitution.md) | The principles every plan and review checks |

Outside ideas and questions go to
[Discussions](https://github.com/PerfectThymeTech/allegro/discussions); agents act only on
requests that maintainers write or re-file ([CONTRIBUTING.md](CONTRIBUTING.md)). Report
vulnerabilities privately ([SECURITY.md](SECURITY.md)). Licensed under the
[MIT License](LICENSE).
