"""Drift check for the SDD agents' rules.

`@copilot` follow-ups and automatic continuations run without the custom agent, and path-specific instruction files
reach a cloud agent session only if the model chooses to read them. So the rules of `sdd-developer` and
`idea-assessor` live in one place that every session gets in its prompt: the *SDD agents' rules* section of
`.github/copilot-instructions.md`, between the `sdd-agents:start` and `sdd-agents:end` markers, so a template upgrade
replaces it as one block. The profiles only point there, and no other instruction file, nor the rest of that file,
carries a second copy (docs/setup.md#one-source-for-the-agents-rules).
"""

import os
import re
import subprocess
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
RULES = ".github/copilot-instructions.md"
SECTION = "SDD agents' rules"
START, END = "<!-- sdd-agents:start -->", "<!-- sdd-agents:end -->"
PARTS = {"sdd-developer": "Implementing an SDD feature", "idea-assessor": "Assessing an idea"}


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

    def test_project_has_its_own_section_above_the_replaced_block(self):
        # Only the heading: the text below it belongs to the project.
        heading = "## This project's working rules"
        self.assertIn(heading, read(RULES).partition(START)[0].splitlines(),
                      f"add the section '{heading}' to {RULES}, above {START}: template upgrades replace what is below")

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

    def test_every_session_reads_the_key_rules(self):
        """The rules that keep a decision with a person or work from getting lost (docs/setup.md lists them)."""
        everyone = flat(read(RULES).split(f"\n## {SECTION}\n", 1)[0])
        developer, assessor = part("sdd-developer"), part("idea-assessor")
        for text, rule in (
            (flat(section()), "Review triage, spec review, and code review follow their own instructions"),
            (everyone, "Never answer your own question"),
            (everyone, "Implementation starts only after the ledger shows `approval: approved`"),
            (everyone, "Never merge a pull request"),
            (developer, "Implement only after the ledger shows `approval: approved`"),
            (developer, "never answer for a person"),
            (developer, "Changing an approved design reopens its gates."),
            (developer, "#### Finish every session with"),
            (assessor, "Humans answer every assessment question."),
            (assessor, "Wait for explicit human acceptance of the verdict"),
            # Without an explicit request, the platform asks a person before it writes new Markdown files (#120).
            (developer, "This repository explicitly requests the applicable artifacts"),
            (assessor, "This repository explicitly requests every assessment artifact, by path"),
            *((flat(section()), rule) for rule in SOURCE_ONLY),
        ):
            with self.subTest(rule=rule):
                self.assertIn(rule, text)

    def test_everyone_who_checks_approvals_uses_one_rule(self):
        self.assertEqual(read("REVIEW.md").count("\n## Who decided\n"), 1)
        checkers = {name: read(f".github/{name}") for name in (
            "agents/spec-reviewer.agent.md", "agents/review-triager.agent.md", "workflows/sdd-spec-review.md",
            "workflows/sdd-review-triage.md")}
        checkers["SDD agents' rules"] = block()
        for name, text in checkers.items():
            with self.subTest(checker=name):
                self.assertIn("*Who decided* in `REVIEW.md`", flat(text))
                self.assertNotIn("standing instruction", flat(text))

    # Only in the template's own CI: a project may number the principles in its own texts.
    @unittest.skipUnless(os.environ.get("GITHUB_REPOSITORY") == "PerfectThymeTech/agentic-engineering", "template only")
    def test_shared_files_name_principles_instead_of_numbering_them(self):
        """A project's constitution can have the same principles under other numbers (#441)."""
        history = ("specs", ".specify/assessments", "CHANGELOG.md", ".specify/memory/constitution.md", "tooling/tests")
        files = subprocess.run(["git", "ls-files", "-z", "--", ".", *(f":(exclude){path}" for path in history)],
                               cwd=ROOT, capture_output=True, text=True, check=True).stdout.split("\0")
        self.assertIn("REVIEW.md", files)
        number = re.compile(r"(?:[Pp]rinciples?\s+\(?|constitution:)(?:[IVXLC]+|[0-9]+)\b")
        for path in filter(None, files):
            with self.subTest(file=path):
                found = number.findall((ROOT / path).read_text(encoding="utf-8", errors="replace"))
                self.assertEqual(found, [], "use the principle's name, because other constitutions have other numbers")

    def test_ledger_guidance_uses_the_canonical_approval_rule(self):
        for path in (
            ".github/instructions/assessments.instructions.md",
            ".github/instructions/specs.instructions.md",
            "tooling/speckit/extensions/agentic/templates/gates-template.md",
            "tooling/speckit/extensions/agentic/templates/assess-gates-template.md",
        ):
            with self.subTest(path=path):
                text = flat(read(path))
                self.assertIn("*Who decided* in `REVIEW.md`", text)
                self.assertNotIn("standing instruction", text)
                self.assertNotIn("on the human's behalf", text)

    def test_post_convergence_ci_repair_keeps_its_guardrails(self):
        title = "Post-convergence CI repair"
        repair = flat(heading_block(heading_block(section(), "###", PARTS["sdd-developer"]), "####", title))
        for rule in (
            "authorized maintainer", "current head and tested revision", "latest attempt and linked job IDs",
            "same configured build or test step failing again after retry", "`approval: approved`",
            "no human gate and no competing repair or triage", "Stop on stale evidence", "regression test",
            "never weaken checks or tests", "stop for the affected human gates", "don't run `/speckit-converge` again",
            "Never mark ready, approve, merge or enqueue the PR as part of a repair",
        ):
            with self.subTest(rule=rule):
                self.assertIn(rule, repair)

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
