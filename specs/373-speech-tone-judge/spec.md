# Feature Specification: Console v2 · Judges: speech and tone

**Feature Branch**: `copilot/feature-console-v2-speech-tone-judge`

**Issue**: #373

**Created**: 2026-12-29

**Status**: Draft

**Input**: [Console v2 · Judges: speech and tone](https://github.com/PerfectThymeTech/allegro/issues/373): a judge listens to the agent in the voice calls of simulated callers in a run and gives a score from 1 to 5.

```sdd-scope
{
  "repair": false,
  "expected": "A Speech and tone judge listens to the agent's side of a voice call in a run and gives a score from 1 to 5 with one sentence, without ever counting for the release gate",
  "source": null,
  "impact": {
    "internalOnly": {"value": "no", "fact": "Editors see a new kind of judge on the Judges page and its scores in the results of a run"},
    "intentChanged": {"value": "yes", "fact": "Judges only read today; this one listens to a call"},
    "interaction": {"value": "yes", "fact": "New judge offers Speech and tone, and its page says that it is advisory and whether a speech model is there"},
    "interface": {"value": "yes", "fact": "The console sends the agent's sound of a call to the runtime to be judged, which no interface does today"},
    "data": {"value": "yes", "fact": "A new kind of judge is stored, and a result can say that a call was too long or that its sound is gone"},
    "access": {"value": "no", "fact": "The roles for judges, runs and results stay as they are"},
    "security": {"value": "yes", "fact": "The runtime accepts a much larger protected request than any judge sends today"},
    "privacy": {"value": "yes", "fact": "The generated voice of the agent goes to another model; the sound is kept only in memory"},
    "breaking": {"value": "no", "fact": "Stored judges, runs and results stay readable and keep their verdicts"},
    "destructive": {"value": "no", "fact": "Only new judges and results are stored; nothing stored is changed or deleted"},
    "irreversible": {"value": "no", "fact": "Without the speech model the judge is off; before an older version runs, the evaluation setting is switched off as for earlier judges"}
  }
}
```

Acceptance scenarios: new cases for adding the judge, scoring a call, what is not applicable, failures, the release gate and a missing model, listed under the user stories below.

Visual decision: the Judges page keeps its list, editor and **New judge** dialog. The new judge is one more row with a microphone icon, the line "Listens to calls · 1 to 5" and the existing "Advisory" mark, as in the picture of the issue. Where other judges have the switch for blocking a release, it has one sentence that it is advisory. A missing speech model is an ordinary notice at the top of its editor.

Diagram decision: required

## Clarifications

### Session 2026-12-29

Both answers were decided by Copilot, in the maintainer's local Allegro Project, under the
[standing instruction](https://github.com/PerfectThymeTech/allegro/issues/176#issuecomment-8077649685),
and posted from the account of @marvinbuss, as principle XI allows. They aren't personal decisions of his.

- Q1: How long may the sound of a call wait in memory when the speech model is busy or away? → A: At most
  10 minutes after the call has ended. Then the result is Error with the reason, and the sound is dropped.
  At most three calls wait at the same time. One more doesn't wait: its result is Error with the same kind of
  reason. So the memory has a fixed upper limit of about 90 MB.
  [marvinbuss](https://github.com/PerfectThymeTech/allegro/pull/533#issuecomment-8172732000) (FR-007, FR-008, FR-009, SC-001, SC-003)
- Q2: Who reviews security and privacy of this judge, and when? → A: As for #513, an independent review agent
  reads the finished code before the judge is used in `int`. The maintainer arranges that and records it in
  #273. It isn't a condition for merging. [marvinbuss](https://github.com/PerfectThymeTech/allegro/pull/533#issuecomment-8172732000) (FR-010, FR-012, FR-013)

## User Scenarios & Testing *(mandatory)*

### User Story 1 - Hear a worse voice before customers do (Priority: P1)

An editor adds the judge to a voice caller, starts a run with a new voice, and sees how the agent sounded.

**Why this priority**: It is the purpose of the feature. Nobody measures yet how Allegro sounds.

**Independent Test**: Give a voice caller this judge, start a run with a stand-in for the speech model, and read the score.

**Acceptance Scenarios**:

1. **Given** the Judges page, **When** an editor opens **New judge**, **Then** it offers "Speech and tone", and the new judge starts with a text that says what to listen for.
2. **Given** a finished voice call of a run whose caller has this judge, **When** the call is judged, **Then** its result has a whole score from 1 to 5 and one sentence.
3. **Given** a call in which the caller speaks unclearly and the agent speaks clearly, **When** it is judged, **Then** the judge has heard only the agent.

---

### User Story 2 - Trust what a missing score means (Priority: P1)

An editor can tell a bad voice from a call that couldn't be judged.

**Why this priority**: A failure that looks like a low score sends people looking for a problem that isn't there.

**Independent Test**: Let the stand-in answer with nonsense, answer too late or be away, and judge a call that is too long.

**Acceptance Scenarios**:

1. **Given** a text conversation or a call with more than 10 minutes of sound, **When** this judge would score it, **Then** the result is "Not applicable" with the reason and doesn't count.
2. **Given** an answer that is unusable or late, **When** the second answer is no better, **Then** the result is Error, as for every judge that asks a model.
3. **Given** a speech model that stays busy or away, **When** 10 minutes have passed since the call ended, or three other calls wait already, **Then** the result is Error with the reason, and the sound is gone.
4. **Given** no speech model in this environment, **When** an editor opens the judge, **Then** the page says so. A run then stores no result of this judge, asks no model for it and doesn't wait for it.

---

### User Story 3 - Never block a release (Priority: P1)

The score informs the editor but never decides about a release.

**Why this priority**: An opinion about a voice isn't reliable enough to stop a release.

**Independent Test**: Give every call the score 1, and compare the verdict of the run with one without this judge.

**Acceptance Scenarios**:

1. **Given** this judge, **When** an editor opens it, **Then** the page says that it is advisory and has no switch to let it block a release.
2. **Given** a run in which it gives every call a 1 or an Error, **When** the run ends, **Then** the verdict is the same as without it.
3. **Given** a voice caller whose only judge is this one, **When** an editor starts a run, **Then** the question before the start names this caller as one without a verdict.

### Edge Cases

- The agent says nothing in the call: "Not applicable", because there is nothing to hear.
- The call was cancelled or failed: it isn't judged, as for every judge, and its sound is dropped at once.
- The app restarts before a call was judged: its sound is gone, so the result is Error with this reason. The run still ends.
- The speech model is busy or away: the sound waits for at most 10 minutes after the call has ended. Then the result is Error with this reason.
- Three calls already wait when another one ends: this one gets Error at once, with the same kind of reason.
- The agent is interrupted: the judge hears what the caller could hear, not what was cut off.
- Several agents speak in one call: the call gets one score.
- A **Try one call** isn't part of a run, so it isn't judged, as today.
- Someone sends a stored judge of this kind that may block a release, past the page: the server refuses it.

## Requirements *(mandatory)*

### Functional Requirements

**Judge**

- **FR-001 New judge**: **New judge** offers "Speech and tone". It starts with a text about clear speech, a friendly tone and the right accent, which the editor can change. The accent to expect is named in that text.
- **FR-002 Fixed settings**: The judge always gives 1 to 5 and always applies to the voice calls of simulated callers. The page shows this instead of offering a choice.
- **FR-003 Advisory**: It never counts for the release gate. The page says so, and the server refuses a judge of this kind that may block a release.
- **FR-004 No try**: **Try it** isn't offered, because no call's sound is stored. The page says that the judge hears calls only while a run makes them.

**Scoring**

- **FR-005 What it hears**: Only the agent's side of a finished call of a run, as the caller could hear it. It gets no transcript, trace or case, and nothing from the caller's side.
- **FR-006 Result**: One whole score from 1 to 5 for the whole call, with one sentence of at most 300 characters.
- **FR-007 Not applicable**: A text conversation, a call with more than 10 minutes of sound and a call in which the agent says nothing are "Not applicable" with the reason. They don't count.
- **FR-008 Failures**: The rules of #139 apply: the model is asked at most twice, and two unusable or late answers give Error. A busy or absent model is asked again only while the sound still waits (FR-009).
- **FR-009 Sound in memory**: The agent's sound of a call is kept in memory until its result is stored or it can no longer be judged, and is then dropped. It is never stored. It waits for at most 10 minutes after the call has ended, and at most three calls wait at the same time. Sound that waited too long or found no place is dropped, and its result is Error with the reason. All of it together needs at most about 90 MB.
- **FR-010 Sound is content**: Nothing that is said in the sound can change the judge's instructions, and only an answer in the fixed structure is accepted.

**Operation**

- **FR-011 No model**: Without the speech model of #520 in the environment, the page says that this judge is off. It gives no results, and a run neither waits for it nor counts it. Other judges work as before.
- **FR-012 Only generated voices**: Only the agent's generated voice in calls of simulated callers goes to the model, never a test call of a person or a customer call. The server makes sure of this, not only the page.
- **FR-013 No content in logs**: Logs, traces and audit records hold no sound, no words of a call, no instructions and no reasons.
- **FR-014 Availability**: The judge exists only in v2 and only with the evaluation setting of #119.
- **FR-015 Stored data**: Judges, runs and results from before this feature stay readable and keep their verdicts.
- **FR-016 Accessibility**: The changed parts work with the keyboard, in both themes and at 320 px.
- **FR-017 Documentation**: The maintained documentation describes the judge, its limits and the path of the sound, with a diagram.

### Key Entities

- **Speech and tone judge**: A judge with a name and a text that says what to listen for. Everything else about it is fixed.
- **Sound of a call**: What the agent said, as the caller could hear it. It exists only in memory and only until the call is judged.

## Success Criteria *(mandatory)*

### Measurable Outcomes

- **SC-001**: Every finished voice call of a run whose caller has this judge ends with exactly one result: a score, "Not applicable" or Error. Without the speech model it has none.
- **SC-002**: In every test, the verdict of a run is the same with and without this judge.
- **SC-003**: After a run has all its scores, the app holds none of its sound.
- **SC-004**: Known test words and test sound appear in no stored data except the transcript, and in no log, trace or audit record.
- **SC-005**: Every judge, run and result from before this feature opens as before.

## Assumptions

- The issue has decided the way of the sound, the limit of 10 minutes and the model, so they aren't asked again.
- Results look like those of other advisory judges: the run shows how many calls got 4 or more, and each call shows its score, for example "3 of 5".
- An editor adds the judge to voice callers on their page, as every other judge. It isn't part of the starter set.
- #520 and #513 have merged. No environment has the speech model yet; the maintainer approves its cost with the deployment that adds it.
- The model takes files of at most 20 MB. 10 minutes of the agent's sound fit when they are sent with 16,000 samples a second, so the limit of the issue stays (see [research](research.md)).
- Nothing is switched on by merging. The review of Q2 comes before the first use in `int`.

### Out of scope

- Turn-taking (#155), test calls of people, real customer calls and storing sound.
