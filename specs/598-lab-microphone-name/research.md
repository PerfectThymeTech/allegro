# Decisions

The change was tried in a copy outside the repository. No code changed on this branch.

## The name

- **Decision**: "Mute the microphone" and "Unmute the microphone", the examples of the issue.
- **Rationale**: they say what a press does. The status says the rest.
- **Alternatives**: add the state ("Mute the microphone, listening"): then two places say the state, which
  the issue doesn't want.

## No "pressed"

- **Decision**: the button no longer sets `aria-pressed`.
- **Rationale**: the [W3C pattern for buttons](https://www.w3.org/WAI/ARIA/apg/patterns/button/) has the same
  example: a button with "pressed" keeps its name, and a button whose name changes from "Mute" to "Unmute"
  doesn't need "pressed". Both together would say "Unmute the microphone, not pressed".
- **Alternatives**:
  - Keep "pressed" with a fixed name, like the small control: then the button doesn't say what it does.
  - Change the small control too: @marvinbuss decided against it (Q1).

## The mark for the look

- **Decision**: `data-microphone` with `on` or `off`. It is empty outside a voice test.
- **Rationale**: screen readers ignore it, and the look doesn't depend on a text.
- **Alternatives**: a style rule that looks at the name: a new wording would break the look.
- **Observed**: in forced colors, the app gives every "pressed" button an outline. Without a rule of its own,
  the button would lose it while the microphone is on. With the rule, its colors, border, outline, shadow and
  size were the same before and after the change in all 32 combinations: not started, on, off and on again;
  light and dark; normal and forced colors; with and without focus.

## The tests

- **Decision**: change the existing test of the voice controls, and check the name in two more existing tests:
  the one that goes through every state of the status, and the one that restarts a voice test.
- **Rationale**: all three already run a voice test on the real page. No new file or fixture is needed.
- **Observed**: the changed test of the controls fails today with "Actual value: Listening". With the change,
  all 229 tests of the files in [quickstart.md](quickstart.md) pass.
- **Note**: "Unmute the microphone" contains "mute the microphone", and Playwright ignores case and accepts
  parts of a name by default. So the tests find the button by its ID and compare the whole name.
