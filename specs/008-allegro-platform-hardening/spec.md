# Feature Specification: Allegro Platform Hardening

**Feature Branch**: `008-allegro-platform-hardening`

**Created**: 2026-11-26

**Status**: Implemented

**Input**: User description: "In this spec, I want you to: 1. Upgrade the text model to the latest GPT 6.2-sol. Do not change the reasoning, just the model. 2. Try to upgrade dependencies across the project to their latest compatible versions if possible. Also review the security findings in the repo to ensure known vulnerabilities are resolved if possible. 3. Change the name of the app in the frontend from "Caller AI" to "Allegro". Also change the repository name to `allegro`. Do not change the name of the infrastructure components as this would require us to recreate them. Change the name in the docs as well. For any other changes, ask and let me approve. 4. Make community descriptions mandatory for all communities. Assume all communities already have a description. 5. Resolve the slot occupied issue. Whenever a failure occurs, the slot should be freed up. 6. If there is a reason to close the voice session server side (no response, close to timeout, etc.), then close the session gracefully, by going to the Goodbye agent and send the last goodbye and then close the session gracefully server side. 7. When the voice agent waits for results from the text multi-agent setup, it should give the user appropriate feedback, such as indicating that it is waiting for a response or processing information, to maintain a smooth and transparent user experience. It is important to give the user feedback that it is still working. It should also try to add some background noise while waiting like soft ambient sounds or typing noises to simulate ongoing activity."

## Clarifications

### Session 2026-11-27

- Q: Besides the frontend name, the docs and the repository itself, which other renames are approved? → A: Only what the repository rename needs to keep working: the repository checks of the build and deployment workflows, the Azure sign-in of the deployment workflows, and links in documentation, runbooks and alerts. Container image paths and internal names stay unchanged (FR-011).
- Q: When a voice caller stays silent, should the goodbye start shortly before the idle limit, or start at the limit and get a few extra seconds to finish? → A: Start the goodbye when the idle limit is reached and allow up to 15 extra seconds to finish it (FR-020).
- Q: Should the dependency upgrade also move the language and tool versions to newer lines (Python 3.12, Node 24, Terraform 1.17)? → A: Upgrade libraries, base images, pipeline actions and infrastructure providers, and also move Python to its newest version that all dependencies support. Node stays on 24 and Terraform on 1.17, each with its latest patch (FR-004).
- Q: During a long wait, how often should the voice assistant give a new progress remark after its first "I'm working on it"? → A: Every 10 seconds; the background sound fills the gaps, and with the sound off, gaps of up to 10 seconds are accepted (FR-024).
- Q: While the caller waits for the text agents, or listens to the voice assistant's answer, should that time count toward the caller's idle limit? → A: No. Idle time counts only while the caller is expected to respond: it starts when the voice assistant finishes speaking and pauses during waits and while the assistant speaks (FR-019).
- Q: When the service restarts during a voice test, for example because of a deployment, should the voice assistant still say goodbye before the session ends? → A: No. Restarts and deployments end sessions as today, with a clear message and a released slot; the goodbye applies only to inactivity, the time limit and conditions inside a running session (FR-019).
- Q: In which language should the progress remarks and the short fixed goodbye be spoken? → A: In the language the conversation is currently in, like every other reply of the voice assistant (FR-021, FR-025).
- Q: How should the new text model be set up in Azure: as a new deployment `gpt-6.2-sol` next to `gpt-6.1-sol`, or inside the existing deployment? → A: Replace `gpt-6.1-sol` with a new `gpt-6.2-sol` deployment in one change. Rolling back means changing the environment configuration and rerunning the infrastructure deployment (FR-003, FR-010).
- Q: If the time-limit goodbye must start while the caller is still waiting for an answer from the text agents, what should happen to that request? → A: The wait is cancelled when the goodbye must start; the background sound stops, the goodbye mentions that the request could not be finished in this call, and the session ends before the limit (FR-020).
- Q: Should "Caller AI" also be replaced with "Allegro" in the remaining display text: API titles, the API contract title, package descriptions, code comments and the project constitution? → A: Yes, everywhere it is display text, including the constitution through a name-only amendment. Code package names, settings and image paths stay unchanged (FR-008, FR-011).
- Q: How long may the Goodbye agent take to come up with its goodbye before the short fixed goodbye is used instead? → A: 5 seconds (FR-021).
- Q: Which deployment type should int use for `gpt-6.2-sol`, given that the GlobalStandard quota is used up by another account? → A: DataZoneStandard (EU data zone), capacity 50 (FR-003).
- Q: How should the background sound be produced? → A: Only by an instruction in the existing GPT-Live voice prompt: no audio files, no Test page sound, no setting and no extra application logic. If the voice model does not handle it well, the instruction is removed and the background sound is dropped from this feature (FR-026, FR-027).
- Q: When should the background sound start during a wait? → A: The voice model decides, following its prompt; there is no start-time setting (FR-026).
- Q: How is the runtime rolled back after the test-slot store has moved to its new format? → A: With no test active, an operator deletes the store item manually, as documented in the rollback runbook, and the older runtime recreates it empty. Principle VIII is amended to allow this manual step (see Assumptions, "Runtime rollback").
- Q: May the feature add Azure resources, such as an alert rule? → A: Yes. Existing resources keep their names and are not recreated; new resources may be added (FR-010).
- Q: May a finding be recorded as an exception when a fix exists but cannot be applied without breaking a dependency? → A: Yes, with the reason (FR-005).
- Q: Do links to the old repository in recorded results change? → A: No. Recorded results keep their links, which the hosting platform redirects (FR-008).

## User Scenarios & Testing *(mandatory)*

### User Story 1 - A failed test never blocks the next one (Priority: P1)

A tester's voice or text test fails: the voice service drops, a model call fails, the connection is lost, or the end of the session cannot be confirmed. Today the tester then often sees "Another test is active or an earlier test is still being cleaned up" for minutes, and an operator sometimes has to release the slot by hand. With this feature the tester sees what went wrong and can start a new test within half a minute.

**Why this priority**: A held slot stops all testing for that manager, and repeated failures can use up the shared slots. It was the most frequent blocker during the feature 007 acceptance runs.

**Independent Test**: Inject each kind of failure into a voice and a text test, then start a new test with the same manager. Check that it starts within 30 seconds of the failure and that no operator action is needed.

**Acceptance Scenarios**:

1. **Given** a voice test whose voice service connection fails, **When** the failure is detected, **Then** the tester sees that the test ended because of an error, and a new test can start within 30 seconds.
2. **Given** a test in which a model call fails, the storage of test state is briefly unavailable, or the browser disconnects, **When** the test ends because of it, **Then** the slot is released within 30 seconds without operator action.
3. **Given** a voice test whose end the voice service does not confirm, **When** the test ends, **Then** the slot is still released within 30 seconds, and the unconfirmed end is recorded for operators.
4. **Given** a slot released after a failure, **When** the failed session tries to continue, **Then** it cannot use the released slot again.

---

### User Story 2 - The voice session says goodbye before the server ends it (Priority: P1)

A caller stops speaking and does not respond, or a voice session approaches its maximum duration. Today the session can end abruptly with an error. With this feature the conversation moves to the Goodbye agent, the voice assistant speaks a short goodbye, and only then does the server close the session.

**Why this priority**: An abrupt end with an error message is the worst ending a caller can experience, and every voice session that reaches a limit ends this way today.

**Independent Test**: Run a voice test and stay silent until the idle limit; run another until it nears the maximum duration. Check that both end with a complete spoken goodbye, followed by a normal end without an error message.

**Acceptance Scenarios**:

1. **Given** a voice session in which the caller has not responded for the idle limit, **When** the limit is reached, **Then** the Goodbye agent takes over, the voice assistant speaks the goodbye in full within 15 seconds, and the server then ends the session normally.
2. **Given** a voice session that approaches its maximum duration, **When** the time left is just enough for a goodbye, **Then** the goodbye starts, is spoken in full before the limit, and the server then ends the session.
3. **Given** a server-ended voice session, **When** it has ended, **Then** the tester sees why it ended (inactivity or time limit), the goodbye is part of the conversation record, and the slot is released.
4. **Given** the voice connection itself is broken, **When** the session must end, **Then** it ends without a goodbye, with a clear message, and the slot is released (User Story 1).
5. **Given** a caller who waits for the text agents or listens to a long answer, **When** that time exceeds the idle limit, **Then** no goodbye for inactivity starts, because idle time only counts once the voice assistant has finished speaking.

---

### User Story 3 - The caller knows the work is still in progress (Priority: P2)

A caller asks something that the text agents need some seconds to answer. Today there can be long silent stretches, and the caller cannot tell whether anything is happening. With this feature the voice assistant tells the caller that it is working on the request and repeats short progress remarks while the wait continues. In the gaps it makes a soft background sound, such as quiet typing or ambient office noise, if the voice model can produce one well enough.

**Why this priority**: Silence on a call reads as a dropped line. Clear feedback makes waits feel shorter and avoids callers repeating themselves or hanging up.

**Independent Test**: Run voice requests whose answers take 5, 15 and 25 seconds. Check that the caller never hears more than 5 seconds of silence while the background sound is in use (10 seconds without it), that a new progress remark follows every 10 seconds and the remarks vary, and that the background sound fills the gaps and stops when the answer starts.

**Acceptance Scenarios**:

1. **Given** a voice request whose answer is not ready at once, **When** the caller waits, **Then** the voice assistant says within 5 seconds that it is working on it.
2. **Given** a wait that goes on, **When** no answer is ready yet, **Then** the voice assistant gives a short progress remark every 10 seconds, without repeating the same sentence twice in a row and without inventing results.
3. **Given** a wait with the background sound in use, **When** the voice assistant is not speaking, **Then** it makes a soft, wordless background sound, which stops as soon as the answer or any other speech starts.
4. **Given** the work fails or is cancelled, **When** the wait ends, **Then** the background sound stops and the caller is told what happened.
5. **Given** the background sound is not in use (the voice model does not make it, or it was dropped from this feature), **When** the caller waits, **Then** only the spoken progress remarks are given, and the silence between them lasts no more than 10 seconds.

---

### User Story 4 - Text agents use the newer text model (Priority: P2)

An operator moves every text agent of the service to the newer GPT 6.2-sol model. Everything else stays as it is, including the reasoning effort, so answers improve without changing response speed by configuration.

**Why this priority**: The newer model is expected to improve answer quality and handover decisions for all agents at once.

**Independent Test**: After the upgrade, run the feature 007 acceptance set (A1–A9) by voice and by text on int. Check that every text model use runs on GPT 6.2-sol, that the reasoning setting is unchanged, and that the results are at least as good as before.

**Acceptance Scenarios**:

1. **Given** the upgraded service, **When** any text agent, the clarity check, the greeting or the condensing of long conversations calls the text model, **Then** it uses GPT 6.2-sol.
2. **Given** the upgraded service, **When** the reasoning settings are inspected, **Then** they are unchanged.
3. **Given** the acceptance set runs on int after the upgrade, **When** the results are compared with the feature 007 results, **Then** every scenario that passed before still passes.

---

### User Story 5 - Dependencies are current and known vulnerabilities are resolved (Priority: P1)

An operator looks at the project's security findings and dependency versions. Every dependency is on its latest version that works with the rest of the project, and every known vulnerability is either fixed or explicitly accepted with a reason.

**Why this priority**: Constitution II makes critical and high security findings release blockers. Outdated dependencies also caused the failing checks fixed in feature 007.

**Independent Test**: Run the project's dependency and image audits and review the repository's security findings. Check that no unresolved finding remains without a documented, approved exception, and that every check passes.

**Acceptance Scenarios**:

1. **Given** the upgraded project, **When** the dependency and image audits run, **Then** they report no known vulnerability that is not covered by a documented exception.
2. **Given** a dependency that cannot move to its latest version, **When** an operator reviews the dependency record, **Then** it names the version kept and why.
3. **Given** the upgraded project, **When** all automated checks run, **Then** they pass, and the service behaves as before.

---

### User Story 6 - The product is called Allegro (Priority: P3)

Editors and testers open the management frontend and see the product name "Allegro" instead of "Caller AI": in the header and logo, the browser tab titles and the sign-in page. The documentation and the repository use the same name. The Azure resources keep their names, so nothing has to be recreated.

**Why this priority**: The name change matters for how the product is presented, but it changes no behavior.

**Independent Test**: Open every page of the management frontend and read the documentation. Check that "Allegro" appears wherever the product name is shown, that "Caller AI" no longer appears there, and that builds and deployments work from the renamed repository.

**Acceptance Scenarios**:

1. **Given** the management frontend, **When** a user opens any page, including the sign-in page, **Then** the header, the logo and the browser tab title show "Allegro".
2. **Given** the current documentation, **When** a reader looks for the product name, **Then** it is "Allegro".
3. **Given** the repository is renamed to `allegro`, **When** a change is merged, **Then** checks, image publication and deployments to int still work, and links in documentation and alerts point to the renamed repository.
4. **Given** the Azure resources of int, **When** the rename is complete, **Then** none of them was renamed or recreated; only the text model deployment is replaced, as part of the model upgrade (FR-003).

---

### User Story 7 - Every community has a description (Priority: P3)

An editor creates or edits a community. The community description is required. Routing and the voice assistant can therefore always describe what each community handles.

**Why this priority**: Descriptions are what Routing and the voice assistant use to choose where a request belongs. A missing description weakens those decisions, and today a community without one is only listed by its name.

**Independent Test**: In the editor, try to save and publish a configuration with a community whose description is empty or blank. Check that it is refused with a message naming the community, and that configurations whose communities all have descriptions publish as before.

**Acceptance Scenarios**:

1. **Given** the community editor, **When** an editor views a community, **Then** the description field is marked as required.
2. **Given** a configuration in which a community has an empty or blank description, **When** the editor tries to publish it, **Then** publishing is refused with a message that names the community.
3. **Given** a configuration in which every community has a description, **When** it is published, **Then** it publishes and runs as before.

---

### Edge Cases

- **Failure while the session is already ending.** If a failure happens during the goodbye or during cleanup, the slot is still released within 30 seconds.
- **Several failures in a row.** Each failed test releases its own slot; repeated failures never accumulate held slots.
- **Failure in another manager's test.** It releases only that manager's slot and does not affect other active tests.
- **Service restart or deployment during a voice test.** The session ends without a goodbye and with a clear message, and the slot is released within 30 seconds.
- **Caller speaks just before the idle close.** Speaking resets the idle limit, and no goodbye starts. Once the goodbye for inactivity has started, it is completed and the session ends.
- **Long wait with a short idle limit.** With an idle limit of 30 seconds and a wait of up to 30 seconds, no goodbye for inactivity starts during the wait or the answer; idle time starts once the answer has been spoken.
- **Caller speaks during a goodbye for the time limit.** The goodbye is completed and the session ends; the time limit is not extended.
- **Time limit reached during a wait.** The wait is cancelled when the goodbye must start, the background sound stops, and the goodbye tells the caller that the request could not be finished in this call. An answer that arrives later is not spoken.
- **Goodbye agent cannot produce its goodbye in time.** If it has not produced the goodbye within 5 seconds, a short fixed goodbye is spoken instead, and the session still ends normally.
- **Goodbye for inactivity not finished after 15 seconds.** The session ends at that point, and the end is recorded with the goodbye as not delivered.
- **Idle limit reached shortly before the maximum duration.** The maximum duration still applies; the session never runs past it.
- **Answer arrives right after a progress remark started.** The remark is finished or cut short naturally, the background sound stops, and the answer follows without a long pause.
- **Caller speaks during a wait.** The voice assistant stops the background sound as it stops any output when the caller speaks. The sound is never recorded as caller speech or included in the conversation record.
- **Loudspeaker switched off on the Test page.** The background sound is silenced like any other playback.
- **Very short wait.** If the answer is ready before the first progress remark is due (2.5 seconds after the request), no remark is spoken. Whether the voice assistant makes the background sound in such a short pause is left to the voice model.
- **Conversation in another language.** If the caller has switched the conversation to another language, for example German, the progress remarks and the goodbye, including the short fixed goodbye, are spoken in that language.
- **New text model unavailable or failing.** Text agents fail as any model failure does today, the slot is released (User Story 1), and operators can switch back to the previous model by changing the environment configuration and rerunning the infrastructure deployment (FR-003).
- **Dependency upgrade that changes behavior.** The previous version is kept and recorded with the reason (User Story 5).
- **A community description that contains only spaces.** It counts as missing.
- **Old links to the repository.** Links in current documentation, runbooks and alerts point to `allegro`. Recorded results keep their links, and links that still use the old name keep working through the hosting platform's redirect.
- **Image publication right after the rename.** Images keep their current path. The first publication after the rename confirms that it still works before any deployment relies on it.

## Requirements *(mandatory)*

### Text model

- **FR-001**: Every use of the text model MUST run on GPT 6.2-sol: the working agents, the clarity check of voice requests, the greeting and the condensing of long conversations.
- **FR-002**: The reasoning settings MUST stay as they are: the same default effort, the same operator setting and the same output limits. The voice model is not changed.
- **FR-003**: The text model deployment `gpt-6.1-sol` MUST be replaced by a new deployment `gpt-6.2-sol` in one change, of type DataZoneStandard (EU data zone), with at least the request and token capacity of the current text model on int. Operators MUST be able to switch back to the previous model by changing the environment configuration and rerunning the infrastructure deployment.

### Dependencies and security findings

- **FR-004**: Every third-party dependency of the project MUST be upgraded to its latest version that is compatible with the rest of the project. This covers the dependencies of both applications and the project tooling, the frontend packages, the container base images, the build pipeline actions and the infrastructure providers. Python MUST move to its newest version that all dependencies support, in every application, tool, container image and pipeline. Node MUST stay on version 24 and Terraform on version 1.17, each on its latest patch. A dependency kept below its latest version, including a Python version kept below the newest, MUST be recorded with the version kept and the reason.
- **FR-005**: Every open security finding of the repository MUST be reviewed. This includes dependency vulnerability alerts, code and secret scanning alerts, and the findings of the project's own dependency and image audits, including exceptions approved earlier. Each finding MUST be fixed or, only where no fix exists or the fix cannot be applied without a behavior change, recorded as an exception with the reason, the risk, an accountable owner and a review date. Critical and high findings MUST NOT remain without an approved, time-limited exception (Constitution II).
- **FR-006**: After the upgrades, every automated check MUST pass, and the behavior of the service MUST stay the same. Any behavior change that an upgrade causes MUST be fixed or reverted.

### Product name

- **FR-007**: The management frontend MUST show the product name "Allegro" wherever it shows the product name today: the header, the logo, the browser tab titles and the sign-in page.
- **FR-008**: The current documentation and every other place where the product name is display text MUST use "Allegro": the API titles of both applications, the title of the API contract, package descriptions, code comments, and the project constitution through its amendment in this feature. Records of completed features (earlier feature specifications and recorded results) keep the name they had.
- **FR-009**: The repository MUST be renamed to `allegro`. Everything that depends on the repository name MUST keep working after the rename: automated checks, image publication, deployments to int, and links in documentation, runbooks and alerts.
- **FR-010**: Existing Azure resources MUST keep their names and MUST NOT be recreated: resource groups, container apps, the database, key vault, storage, model deployments and identities. The only exception is the replacement of the text model deployment (FR-003). New resources that this feature needs, such as an alert rule, MAY be added.
- **FR-011**: Beyond FR-007 to FR-009, only what the repository rename needs to keep working MUST change with it: the repository checks of the build and deployment workflows, the Azure sign-in of the deployment workflows, and links in documentation, runbooks and alerts. Container image paths (`ghcr.io/marvinbuss/caller-ai/...`) and internal names (code packages, environment setting prefixes, telemetry service names) MUST NOT change. Any further rename needs the requester's approval.

### Community descriptions

- **FR-012**: Every community, default and custom, MUST have a description that is not empty or blank. The editor MUST mark the field as required and MUST refuse to save or publish a configuration in which a community has none, naming each such community.
- **FR-013**: Because every community has a description, Routing and the voice assistant MUST always describe communities by their description. A community is no longer listed by its name because its description is missing.
- **FR-014**: Configurations published earlier MUST continue to load and run. All existing communities are assumed to have descriptions already.

### Slot release after failures

- **FR-015**: When a test ends because of a failure of any kind, the manager's test slot MUST be released within 30 seconds of the failure, without operator action. Failures include:
  - a failed start of the voice service;
  - a lost or failed voice service connection, or an end the voice service does not confirm;
  - a failed model call;
  - a failure of the storage of test state;
  - a lost browser connection;
  - a restart or deployment of the service;
  - a failure during cleanup.
- **FR-016**: Before or while the slot is released, any voice or model session the failed test started MUST be ended. If that end cannot be confirmed, the slot MUST still be released, and the unconfirmed end MUST be recorded for operators.
- **FR-017**: A failed test MUST tell the tester that it ended because of an error. The message that another test is active MUST NOT appear because of an earlier failed test once its slot has been released.
- **FR-018**: The existing concurrency limits MUST stay: one active test per manager and at most 5 occupied slots. A failed session MUST NOT be able to use its released slot again.

### Graceful server-side end of voice sessions

- **FR-019**: When the server has to end a voice session for a reason other than the tester stopping it, and the voice connection still works, the conversation MUST move to the Goodbye agent, the voice assistant MUST speak the goodbye in full, and the server MUST then end the session normally. The reasons are:
  - the caller has not responded within the idle limit;
  - the session is close to its maximum duration;
  - any other condition inside a running session that makes the server end it while the voice connection still works.

  A restart or deployment of the service is not such a reason. It ends active voice sessions without a goodbye, with a clear message, and the slot is released (FR-015).

  Idle time counts only while the caller is expected to respond. It starts when the voice assistant finishes speaking, and it pauses while the voice assistant waits for the text agents and while it speaks, including progress remarks. Caller speech resets it.
- **FR-020**: For the maximum duration, the goodbye MUST start early enough to be spoken in full before the limit. If the caller is still waiting for an answer from the text agents at that point, the wait MUST be cancelled, the background sound MUST stop, and the goodbye MUST mention that the request could not be finished in this call. For inactivity, the goodbye MUST start when the idle limit is reached, and the session MAY continue for up to 15 seconds after the limit so the goodbye can finish. The session MUST end no later than 15 seconds after the idle limit and never after the maximum duration.
  - *Outcome (T101 and T114 on int, kept by the requester on 2026-12-07)*: the inactivity goodbye starts 3 seconds before the idle limit, not at it. The admission gates refuse from the idle limit minus the allowed clock skew (1 second on int), so the goodbye's closing write must land before that; a goodbye due at the limit was lost to the caller's next audio frame. The caller therefore gets the idle limit minus 3 seconds of silence before the goodbye starts. The session still ends no later than 15 seconds after the idle limit and never after the maximum duration.
- **FR-021**: The goodbye MUST come from the Goodbye agent of the published configuration. If the Goodbye agent has not produced it within 5 seconds, a short fixed goodbye MUST be spoken instead, in the language the conversation is currently in.
- **FR-022**: After a server-side end, the Test page MUST show why the session ended (inactivity, time limit or other), the goodbye MUST be part of the conversation record, and the slot MUST be released.
- **FR-023**: If the voice connection itself is broken, the session MUST end without a goodbye, with a clear message, and the slot MUST be released (FR-015).

### Feedback while the caller waits

- **FR-024**: While the voice assistant waits for the text agents, it MUST say within 5 seconds that it is working on the request when the answer is not ready at once, and MUST give a new short progress remark every 10 seconds while the wait continues. The background sound fills the gaps between remarks, so the caller MUST NOT experience more than 5 seconds of silence while it is in use. Without the background sound, the gaps between remarks, of up to 10 seconds, are accepted.
- **FR-025**: Progress remarks MUST be spoken in the language the conversation is currently in, MUST vary their wording, MUST NOT repeat the same sentence twice in a row, and MUST NOT claim results that do not exist yet.
- **FR-026**: The existing voice prompt of the voice assistant (its shipped voice instructions, the GPT-Live prompt) MUST ask it to fill the pauses of a wait with a soft, wordless background sound, such as quiet typing or ambient office noise. The sound MUST stop as soon as the answer or any other speech starts, and MUST stop while the caller speaks. It MUST NOT contain words, be heard as caller speech, be transcribed or be recorded in the conversation. If a listening check on int shows that the voice model does not handle this well, the instruction is removed and the background sound is dropped from this feature; only the spoken remarks are given.
  - *Outcome (P4 on int, 2026-12-03 to 2026-12-05)*: the instruction was removed and the background sound is dropped. With the first sentence GPT-Live made no audible sound; with a more specific sentence it no longer heard the caller at all (no caller transcript, no request). Only the spoken remarks are given, so FR-024's 10-second gaps apply and FR-027 and FR-028's sound clauses have nothing to act on.
- **FR-027**: The background sound MUST be requested only through the voice prompt. There is no setting, no editor control, no sound produced by the Test page and no application logic that triggers it. Editors who replace the voice instructions decide whether to keep the instruction.
- **FR-028**: When the work fails or is cancelled, the background sound MUST stop, and the voice assistant MUST tell the caller what happened.

### Observability and documentation

- **FR-029**: The system MUST record content-free events for:
  - a slot released after a failure, with the failure category and the time it took;
  - a server-side end of a voice session, with the reason and whether the goodbye was delivered;
  - a wait with feedback, with its duration and the number of progress remarks.
- **FR-030**: The documentation MUST describe:
  - the text model and how to switch back;
  - the dependency record and the security exceptions;
  - the new product name;
  - the community description rule;
  - slot release after failures;
  - the graceful server-side end, with a Mermaid sequence diagram;
  - the feedback while the caller waits.

### Key Entities

- **Test slot**: The reservation that allows one manager to run one test at a time. It is released when the test ends normally or, with this feature, within 30 seconds of a failure.
- **Server-side end**: The end of a voice session that the server starts. It has a reason (inactivity, time limit, other) and a result (goodbye delivered or not).
- **Wait with feedback**: The period between a voice delegation and its answer. It has spoken progress remarks and, when in use, a background sound made by the voice assistant.
- **Waiting-sound instruction**: A sentence in the shipped voice instructions (the GPT-Live prompt) that asks the voice assistant to fill the pauses of a wait with a soft, wordless background sound.
- **Dependency record**: The list of dependencies kept below their latest version, with the version kept and the reason.
- **Security exception**: An open finding that cannot be fixed yet, with its reason, risk, owner and review date.
- **Community description**: A required, non-blank text that describes what a community handles.

## Success Criteria *(mandatory)*

### Measurable Outcomes

- **SC-001**: In 100 % of the failure tests, one per failure kind in both modalities, the same manager can start a new test within 30 seconds of the failure, without operator action.
- **SC-002**: In the acceptance runs on int, no tester sees the message that another test is active because of an earlier failed test.
- **SC-003**: In 100 % of server-side ends in the tests (inactivity and time limit), the caller hears the complete goodbye before the session ends, and the session ends without an error message.
- **SC-004**: In voice tests with answers that take 5, 15 and 25 seconds, the caller never hears more than 5 seconds of silence while waiting with the background sound in use, or more than 10 seconds without it, and a new progress remark follows every 10 seconds. When the background sound is in use, a listening check on int confirms in 5 of 5 waits that it is soft and wordless, fills the gaps, never appears in the transcript, and stops within about 1 second when the answer starts or the caller speaks.
- **SC-005**: After the model upgrade, every feature 007 acceptance scenario that passed on int still passes, and every answer still starts within the existing work budgets (20 seconds in text, 30 seconds in voice).
- **SC-006**: After the upgrades, the dependency and image audits report zero known vulnerabilities without a documented exception, zero critical or high findings without an approved, time-limited exception, and every automated check passes.
- **SC-007**: The product name "Caller AI" appears nowhere in the repository outside feature specifications and recorded results, and automated checks, image publication and an int deployment succeed from the repository named `allegro`.
- **SC-008**: 100 % of attempts to publish a configuration with a community that has an empty or blank description are refused, with a message naming the community.

## Assumptions

- **Text model.** "GPT 6.2-sol" is the GPT 6.2-sol model in Azure AI Foundry, version 2026-11-17. Planning verified on 2026-11-27 that it is available to the int Foundry account in its region. The GlobalStandard quota is used up by another account, so int uses DataZoneStandard with the current capacity (50 requests and 50,000 tokens per minute) (Constitution I).
- **Reasoning.** The current reasoning default (`low`, operator-configurable) and the output limits stay as they are.
- **Voice model.** The voice model is not part of this feature.
- **Session limits.** The existing limits apply: at most 600 seconds per voice session and a 120-second idle limit, configurable between 30 and 120 seconds. Idle time counts only while the caller is expected to respond (FR-019). The goodbye for the time limit works within them; the goodbye for inactivity may extend the idle limit by up to 15 seconds (FR-020).
- **Slot release.** Releasing a slot quickly is preferred over waiting for the voice service to confirm its end. The voice service ends its own sessions within its limits, and an unconfirmed end is recorded rather than holding the slot.
- **Background sound.** The voice model makes the background sound itself, following one instruction in its existing voice prompt; there are no audio files and no extra application logic. It is heard through the same output as the voice assistant, so it is quieted and stopped like any other output of the voice assistant. Whether the voice model handles it well is an experiment: a listening check on int decides whether the instruction stays.
- **Progress remarks.** They build on the progress updates and the quiet delegation update of features 006 and 007.
- **Dependency upgrades.** These include major versions when the project's checks pass with them, and the move from Python 3.12 to a newer Python version. Upgrades change no behavior. A required behavior change is out of scope and recorded instead.
- **Repository rename.** The owner renames the repository in its hosting settings. The hosting platform redirects old links, but documentation and alerts are updated to the new name.
- **Earlier records.** Earlier feature specifications and recorded results keep the name "Caller AI" as a historical record. The project constitution changes the product name and, for the runtime rollback below, Principle VIII, in one amendment (version 2.3.0), adopted with maintainer approval before implementation.
- **Runtime rollback.** The runtime's test-slot store moves to a format that earlier releases cannot read. To roll the runtime back, an operator waits until no test is active, deletes the store item manually as documented in the rollback runbook, and then deploys the earlier release, which recreates the item empty. Principle VIII is amended to allow such a documented manual rollback step.
- **Community descriptions.** As stated by the requester, every existing community already has a description.

## Out of Scope

- Upgrading the voice model.
- Moving Node beyond version 24 or Terraform beyond version 1.17.
- Renaming or recreating Azure resources, other than replacing the text model deployment (FR-003).
- Changes to how text conversations end, beyond releasing the slot after a failure.
- A check-in such as "Are you still there?" before ending an idle voice session.
- A goodbye when the service restarts or is deployed during a voice session.
- New features of the management frontend beyond the product name and the required community description.
- A background sound produced outside the voice model, such as audio files or sound generated by the Test page.
