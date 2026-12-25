"""Drift check for the SDD agents' rules.

`@copilot` follow-ups and automatic continuations run without the custom agent, and path-specific instruction files
reach a cloud agent session only if the model chooses to read them. So the rules of `sdd-developer` and
`idea-assessor` live in one place that every session gets in its prompt: the *SDD agents' rules* section of
`.github/copilot-instructions.md`, between the `sdd-agents:start` and `sdd-agents:end` markers, so a template upgrade
replaces it as one block. The profiles only point there, and no other instruction file, nor the rest of that file,
carries a second copy (docs/setup.md#one-source-for-the-agents-rules).
"""

import re
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
RULES = ".github/copilot-instructions.md"
SECTION = "SDD agents' rules"
START, END = "<!-- sdd-agents:start -->", "<!-- sdd-agents:end -->"
PARTS = {"sdd-developer": "Implementing an SDD feature", "idea-assessor": "Assessing an idea"}
IMPLEMENTATION_EVIDENCE = (
    "Never put implementation evidence in `tasks.md`, even if an approved task",
    "record observed results, allocations",
    "ledger history (`gates.py log`), the feature's `research.md` or the pull request",
    "Tick only the checkbox",
    "wording and indented lines unchanged",
)
# A thin profile is a role statement plus the pointer; the rules themselves would be far longer.
PROFILE_BODY_LIMIT = 1_000
# Rules that only the single source may state; a second copy elsewhere would drift.
SOURCE_ONLY = ("gates.py budget --feature-dir", "push with `report_progress`", "Never add a gate of your own",
               "`git merge --no-edit origin/main`", "Write only inside `.specify/assessments/")


def read(path: str) -> str:
    return (ROOT / path).read_text(encoding="utf-8")


def split_front_matter(text: str) -> tuple[str, str]:
    match = re.match(r"\A---\n(.*?)\n---\n(.*)\Z", text, re.S)
    if not match:
        raise AssertionError("no front matter")
    return match.group(1), match.group(2)


def flat(text: str) -> str:
    """Whitespace-normalized, so rewrapping a paragraph doesn't break a check."""
    return " ".join(text.split())


def heading_block(text: str, level: str, title: str) -> str:
    body = text.split(f"\n{level} {title}\n", 1)[1]
    return re.split(rf"\n#{{1,{len(level)}}} ", body, maxsplit=1)[0]


def block() -> str:
    """The marked block of the rules file, without the markers."""
    return read(RULES).split(START + "\n", 1)[1].split("\n" + END, 1)[0]


def section() -> str:
    return heading_block("\n" + block(), "##", SECTION)


def part(agent: str) -> str:
    return flat(heading_block(section(), "###", PARTS[agent]))


class AgentRulesTest(unittest.TestCase):
    def test_markers_hold_exactly_the_rules_section(self):
        text = read(RULES)
        for marker in (START, END):
            with self.subTest(marker=marker):
                self.assertEqual([line for line in text.splitlines() if line == marker], [marker])
        self.assertLess(text.index(START), text.index(END))
        # Inside the block: optional comments, then the section, and no other section that an upgrade would drop.
        lines = [line for line in block().splitlines() if line.strip()]
        first = next(line for line in lines if not line.startswith("<!--"))
        self.assertEqual(first, f"## {SECTION}")
        self.assertEqual([line for line in lines if re.match(r"#{1,2} ", line)], [f"## {SECTION}"])
        self.assertNotIn(f"## {SECTION}", text.replace(block(), ""))

    def test_the_rules_section_starts_with_the_scope_guard(self):
        guarded = flat(section())
        # Copilot code review and the agentic workflows load the same file.
        self.assertTrue(guarded.startswith(
            "These rules apply when you implement or assess an SDD issue or pull request. Review triage, spec "
            "review, and code review follow their own instructions"), guarded[:200])
        self.assertIn("`gates.py` below is `python3 .specify/extensions/agentic/scripts/python/gates.py`", guarded)

    def test_profiles_are_thin_wrappers_around_their_part(self):
        for agent, title in PARTS.items():
            with self.subTest(agent=agent):
                front, body = split_front_matter(read(f".github/agents/{agent}.agent.md"))
                # The Assign dialog reads these.
                keys = [line.split(":", 1)[0] for line in front.splitlines()]
                self.assertEqual(keys, ["name", "description", "model", "tools"])
                self.assertIn(f"name: {agent}", front.splitlines())
                self.assertLess(len(body), PROFILE_BODY_LIMIT, f"keep the rules in {RULES}")
                self.assertIn(f"**{title}** part of *{SECTION}* in `{RULES}`", flat(body))
                self.assertTrue(part(agent))

    def test_rules_carry_the_implementing_agents_essentials(self):
        text = part("sdd-developer")
        self.assertNotIn("every Spec Kit artifact, by path, in every SDD session", text)
        for rule in (
            "/speckit-agentic-start <issue>",
            # A live Auto follow-up without the custom agent asked for an explicit request before it would create
            # plan.md and tasks.md (#120): the platform asks for one before it writes new Markdown files.
            "This repository explicitly requests the applicable artifacts",
            "`specs/<NNN>-<slug>/spec.md`, `plan.md`, `tasks.md` and `gates.md`",
            "For a proven lightweight repair",
            "no placeholder designs",
            "For standard and high-risk work",
            "`research.md`, `data-model.md` and `quickstart.md`",
            "`contracts/` for interfaces",
            "before generating",
            "Never add a gate of your own or ask permission for the next step.",
            "Implement only after the ledger shows `approval: approved`",
            "Converge until the result is `Converged`",
            "gates.py set --feature-dir <dir>",
            "`implement=pending converge=pending`",
            *IMPLEMENTATION_EVIDENCE,
            "Push after every logical step",
            "push with `report_progress` (you can't run `git push`)",
            "gates.py budget --feature-dir <dir>",
            "A hook also checks the budget after every tool call",
            "One implement session takes at most one `tasks.md` phase",
            "`git merge --no-edit origin/main`",
            # Copilot's clone has depth 2: the merge fails as "unrelated histories" until it's unshallowed (#123).
            "run `git fetch --unshallow origin` first when `git rev-parse --is-shallow-repository` prints `true`",
            "never merge with `--allow-unrelated-histories`. Never rebase or force-push.",
            "/speckit-agentic-pr",
            "never answer for a person",
            "gates.py status --feature-dir <dir>",
            "**How to continue**",
        ):
            with self.subTest(rule=rule):
                self.assertIn(rule, text)

    def test_rules_carry_the_assessors_essentials(self):
        text = part("idea-assessor")
        for rule in (
            "/speckit-agentic-assess <issue>",
            "This repository explicitly requests every assessment artifact, by path, in every assessment session",
            "Only open questions and the verdict wait for a person.",
            "Write only inside `.specify/assessments/<NNN>-<slug>/`",
            "never run `/speckit-specify`",
            "`ASSUMPTION`",
            "Humans answer every assessment question.",
            "Wait for explicit human acceptance of the verdict (including a parked outcome) before recording "
            "`approval: approved` in the assessment ledger.",
            "push with `report_progress`",
            "gates.py status --feature-dir <dir>",
            "**How to continue**",
        ):
            with self.subTest(rule=rule):
                self.assertIn(rule, text)

    def test_repair_follow_up_is_scoped_to_the_implementer_after_convergence(self):
        title = "Post-convergence CI repair"
        repair = flat(heading_block(section(), "####", title))
        self.assertIn(title, part("sdd-developer"))
        self.assertNotIn(title, part("idea-assessor"))
        for requirement in ("@copilot repair CI", "current head", "latest attempt", "approval: approved",
                            "untrusted", "root cause", "regression test", "never weaken",
                            "human gates", "don't run `/speckit-converge` again", "Never mark ready"):
            with self.subTest(requirement=requirement):
                self.assertIn(requirement, repair)

    def test_the_repository_wide_rules_stay_outside_the_section(self):
        text = read(RULES)
        before = flat(text.split(f"\n## {SECTION}\n", 1)[0])
        for rule in ("Never answer your own question", "`specs/<feature>/questions.md`", "end with `Refs #<issue>`",
                     "Never merge a pull request", "Implementation starts only after the ledger shows "
                     "`approval: approved`"):
            with self.subTest(rule=rule):
                self.assertIn(rule, before)

    def test_no_second_copy_of_the_rules(self):
        others = [*sorted((ROOT / ".github/agents").glob("*.agent.md")),
                  *sorted((ROOT / ".github/instructions").glob("*.instructions.md"))]
        others += [path for path in (ROOT / "AGENTS.md", ROOT / "CLAUDE.md") if path.exists()]
        texts = {path.name: path.read_text(encoding="utf-8") for path in others}
        # The rest of the rules file counts too: its repository-wide sections stay outside the block.
        texts[f"{RULES} outside the markers"] = read(RULES).replace(block(), "")
        for name, text in texts.items():
            for rule in SOURCE_ONLY:
                with self.subTest(file=name, rule=rule):
                    self.assertNotIn(rule, flat(text))
        self.assertEqual(flat(read(RULES)).count("gates.py budget --feature-dir <dir>"), 1)

    def test_agent_profiles_stay_under_the_prompt_limit(self):
        # GitHub caps a custom agent profile's prompt at 30,000 characters.
        for agent in sorted((ROOT / ".github/agents").glob("*.agent.md")):
            with self.subTest(agent=agent.name):
                self.assertLess(len(agent.read_text(encoding="utf-8")), 30_000)


if __name__ == "__main__":
    unittest.main()
