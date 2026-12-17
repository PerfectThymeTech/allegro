"""Run the preflight without executing tools, workflows or GitHub requests."""

from contextlib import redirect_stdout
from io import StringIO
import json
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from tooling.ci import auto_continue
from tooling.repo import doctor


REPO = "example/adopter"


class DoctorTest(unittest.TestCase):
    def put(self, path, value):
        target = self.root / path
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(value if isinstance(value, str) else json.dumps(value), encoding="utf-8")

    def setUp(self):
        # An adopter's real project job, tools, switches and hooks must not become test requirements.
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name).resolve()
        self.aw = "v1.4.8"
        self.specify = "1.4.7"
        self.calls = []
        self.put("tooling/TEMPLATE_VERSION", "1.5.0")
        self.put("tooling/speckit/VERSION", self.specify)
        self.put(".specify/init-options.json", {"integration": "copilot", "speckit_version": self.specify,
                                                "ai_skills": True})
        self.put(".specify/integration.json", {"default_integration": "copilot", "version": self.specify})
        self.put(".specify/events.py", "dispatcher")
        for slug in ("start", "assess", "status", "pr", "context", "budget"):
            self.put(f".github/skills/speckit-agentic-{slug}/SKILL.md", slug)
        for prefix in ("tooling/speckit/", ".specify/"):
            for name in ("python/gates.py", "bash/resolve-feature.sh"):
                self.put(prefix + "extensions/agentic/scripts/" + name, "helper")
        hooks = {}
        events = "events:\n"
        for key, event, command in (("postToolUse", "post_tool_use", "budget"), ("sessionStart", "session_start", "context")):
            args = f".specify/events.py speckit.agentic.{command} {event} 10"
            hooks[key] = [{"type": "command", "bash": "python3 " + args, "powershell": "& python " + args}]
            events += f"  {event}:\n    command: speckit.agentic.{command}\n"
        self.put(".github/hooks/speckit.json", {"hooks": hooks})
        self.put(".specify/extensions/agentic/extension.yml", events)
        self.put(doctor.WF + "copilot-setup-steps.yml", """  copilot-setup-steps:
    timeout-minutes: 59
    steps:
      - run: echo "SDD_SESSION_START=$(date -u +%s)" >> "$GITHUB_ENV"
      - run: tee .specify/extensions/agentic/.runtime/session-start > /tmp/sdd-session-start
      - run: version=$(cat tooling/speckit/VERSION) && uv tool install specify-cli==${version}
      - run: python3 gates.py budget
""")
        self.put(doctor.WF + "ci.yml", f"  GH_AW_VERSION: {self.aw}\n"
                 f"  uses: github/gh-aw/actions/setup-cli@{'a' * 40} # {self.aw}\n"
                 "  version: ${{ env.GH_AW_VERSION }}\n  project:\n    steps:\n      - run: python3 -m unittest\n")
        self.put(doctor.WF + "aw.json", {})
        self.put(doctor.ACTION_LOCK, {"entries": {f"github/gh-aw-actions/setup@{self.aw}": {}}})
        profiles = {}
        for agent, model in (("sdd-developer", "gpt-dev"), ("idea-assessor", "gpt-dev"),
                             ("spec-reviewer", "claude-pro"), ("review-triager", "claude-pro")):
            profiles[agent] = {"name": agent, "model": model}
            self.put(f".github/agents/{agent}.agent.md", f"---\nname: {agent}\nmodel: {model}\n---\n")
        for name in doctor.WORKFLOWS:
            engine = "claude-pro?effort=high"
            body = ""
            if name.endswith("-intake"):
                agent = "sdd-developer" if name == "sdd-intake" else "idea-assessor"
                body = ("safe-outputs:\n  assign-to-agent:\n    custom-agent: " + agent + "\n    model: gpt-dev\n"
                        "    reasoning-effort: high\n    github-token: ${{ secrets.GH_AW_AGENT_TOKEN }}\n"
                        "    staged: ${{ vars.SDD_INTAKE_ASSIGN == 'manual' }}\n")
            if name == "sdd-spec-review":
                body = "imports:\n  - .github/agents/spec-reviewer.agent.md\n"
            if name == "sdd-review-triage":
                engine = "${{ needs.lock.outputs.model || 'claude-pro?effort=high' }}"
                body = ("imports:\n  - .github/agents/review-triager.agent.md\n"
                        'tools:\n  bash: ["python3:*"]\n'
                        "safe-outputs:\n  threat-detection:\n    engine:\n      model: claude-pro?effort=high\n"
                        '  TIERS = {"strong":"claude-pro?effort=high","cheap":"claude-small?effort=medium"}\n')
            self.put(doctor.WF + name + ".md", "---\nif: vars.AGENTIC_WORKFLOWS == 'on'\n"
                     "env:\n  COPILOT_GITHUB_TOKEN: ${{ secrets.COPILOT_GITHUB_TOKEN }}\n"
                     f"engine:\n  id: copilot\n  model: {engine}\nmodel-routing: false\n{body}---\n")
            meta = json.dumps({"agent_model": engine, "compiler_version": self.aw})
            manifest = json.dumps({"agent_metadata": profiles})
            self.put(doctor.WF + name + ".lock.yml", f"# gh-aw-metadata: {meta}\n# gh-aw-manifest: {manifest}\n")

    def probe(self, instance, *args, live=False):
        self.calls.append(args)
        if args == ("specify", "--version"):
            return "specify " + self.specify
        if args == ("gh", "aw", "version"):
            return "gh aw version " + self.aw if self.aw else None
        if args[:2] == ("git", "-C"):
            return None
        if args[0] == "git" and args[1] in ("init", "remote"):
            self.assertFalse(instance.scratch.is_relative_to(self.root))
            return ""
        if args[:3] == ("gh", "aw", "compile"):
            self.assertEqual(args[-2:], ("--schedule-seed", REPO))
            self.assertIn(("git", "remote", "add", "origin", f"https://github.com/{REPO}.git"), self.calls)
            self.assertNotIn("GH_TOKEN", instance.env)
            self.assertNotIn("GIT_DIR", instance.env)
            self.assertFalse((instance.scratch / ".env").exists())
            self.assertFalse((instance.scratch / ".git").is_file())
            self.assertFalse((instance.scratch / ".github/workflows/ci.yml").exists())
            self.compile_copy(instance.scratch)
            return ""
        self.fail(f"unexpected command: {args}")

    def compile_copy(self, scratch):
        self.assertTrue((scratch / ".github/agents/sdd-developer.agent.md").is_file())

    def diagnose(self, *args):
        output = StringIO()
        with patch("sys.argv", ["doctor", *args]), patch.object(Path, "cwd", return_value=self.root), \
                patch.object(doctor.Doctor, "tool", return_value="available"), \
                patch.object(doctor.Doctor, "run", autospec=True, side_effect=self.probe), redirect_stdout(output):
            code = doctor.main()
        return code, output.getvalue()

    def test_clean_checkout_offline_never_reports_runtime_access(self):
        code, output = self.diagnose()
        self.assertEqual(code, 0, output)
        self.assertIn("VERIFIED postToolUse budget hook", output)
        self.assertIn("UNKNOWN  runtime access", output)
        self.assertIn("UNKNOWN  full lock agreement", output)
        self.assertNotIn("FAILED", output)
        self.assertFalse(any("compile" in call for call in self.calls))
        code, output = self.diagnose("--compile", "--repo", REPO)
        self.assertEqual(code, 0, output)
        self.assertIn("VERIFIED generated locks for " + REPO, output)

    def test_missing_and_wrong_cli_skip_comparison(self):
        for value in (None, "v0.0.1"):
            with self.subTest(value=value):
                self.aw = value
                code, output = self.diagnose("--compile", "--repo", REPO)
                self.assertEqual(code, 1)
                self.assertIn("FAILED   gh-aw", output)
                self.assertIn("UNKNOWN  lock comparison", output)
                self.assertFalse(any("compile" in call for call in self.calls))

    def test_compile_uses_working_copy_and_discards_all_writes(self):
        (self.root / ".git").write_text("gitdir: do-not-follow")
        (self.root / ".env").write_text("not a compiler input")
        path = ".github/workflows/sdd-intake.md"
        source = (self.root / path).read_text(encoding="utf-8") + "\nLocal edit\n"
        (self.root / path).write_text(source, encoding="utf-8")
        before = {p: p.read_bytes() for p in self.root.rglob("*") if p.is_file()}

        def drift(copy):
            self.assertEqual((copy / path).read_text(encoding="utf-8"), source)
            (copy / ".github/workflows/sdd-intake.lock.yml").write_text("recompiled")
            (copy / doctor.ACTION_LOCK).write_text("{}")
            self.copy = copy

        self.compile_copy = drift
        with patch.dict(os.environ, GH_TOKEN="do-not-pass", GIT_DIR=str(self.root)):
            code, output = self.diagnose("--compile", "--repo", REPO)
        self.assertEqual(code, 1)
        self.assertEqual(output.count("FAILED"), 1, output)
        self.assertIn("FAILED   generated locks", output)
        self.assertIn("sdd-intake.lock.yml", output)
        self.assertIn(doctor.ACTION_LOCK, output)
        self.assertFalse(self.copy.exists())
        self.assertEqual(before, {p: p.read_bytes() for p in self.root.rglob("*") if p.is_file()})

    def test_custom_import_is_not_resolved(self):
        path = self.root / ".github/workflows/sdd-spec-review.md"
        path.write_text(path.read_text(encoding="utf-8").replace("imports:\n", "imports:\n  - ../outside.md\n"),
                        encoding="utf-8")
        code, output = self.diagnose("--compile", "--repo", REPO)
        self.assertEqual(code, 0, output)
        self.assertIn("UNKNOWN  lock comparison", output)
        self.assertFalse(any("compile" in call for call in self.calls))

    def test_local_template_comparison_reports_adopter_changes(self):
        def baseline(*args):
            self.assertIn("refs/template/tags/v", args[-1])
            path = self.root / args[-1].split(":", 1)[1]
            if not path.exists():
                self.put(path, "unchanged")
            return path.read_text(encoding="utf-8").strip()

        output = StringIO()
        instance = doctor.Doctor(self.root, self.root)
        instance.files[".github/workflows/ci.yml"] = "custom build"
        with patch.object(instance, "run", side_effect=baseline), redirect_stdout(output):
            instance.customizations()
        self.assertIn("preserve local changes in .github/workflows/ci.yml", output.getvalue())
        self.assertNotIn("FAILED", output.getvalue())

    def test_malformed_hook_and_assignment_drift(self):
        (self.root / ".github/hooks/speckit.json").write_text('{"hooks":{"postToolUse":42}}')
        intake = self.root / ".github/workflows/assess-intake.md"
        intake.write_text(intake.read_text(encoding="utf-8").replace("reasoning-effort: high", "reasoning-effort: low"),
                          encoding="utf-8")
        code, output = self.diagnose()
        self.assertEqual(code, 1)
        self.assertIn("FAILED   postToolUse budget hook", output)
        self.assertIn("FAILED   assess-intake assignment", output)

    def test_project_commands_and_network_are_independent_and_never_executed(self):
        job = "  project:\n    steps:\n      - run: |\n          npm ci && npm test\n          ${{ inputs.check }}\n"
        for tools, network, failures, install in (
            ('["git:*"]', "network: defaults", ("tools.bash: npm", "network.allowed: node"), "npm ci"),
            ('["npm:*"]', "network: defaults", ("network.allowed: node",), "npm ci"),
            ('["npm:*"]', "network:\n  allowed: [defaults, node]", (), "npm ci"),
            ('["npm:*"]', "network: defaults", (), "npm ci --offline"),
        ):
            with self.subTest(tools=tools, network=network):
                output = StringIO()
                with redirect_stdout(output):
                    instance = doctor.Doctor(self.root, self.root)
                    instance.project(job.replace("npm ci", install), f"tools:\n  bash: {tools}\n{network}\n")
                self.assertIn("UNKNOWN  custom or dynamic commands", output.getvalue())
                self.assertEqual(output.getvalue().count("FAILED"), len(failures))
                for failure in failures:
                    self.assertIn("FAILED   " + failure, output.getvalue())

    def project_report(self, command):
        job = f"  project:\n    steps:\n      - run: {command}\n"
        triage = 'tools:\n  bash: ["poetry:*", "uv:*", "pip:*", "python3:*", "npm:*"]\nnetwork: defaults\n'
        output = StringIO()
        instance = doctor.Doctor(self.root, self.root)
        with patch.object(instance, "tool", return_value="available"), redirect_stdout(output):
            instance.project(job, triage)
        return instance.failed, output.getvalue()

    def test_poetry_run_executes_without_syncing_unlike_uv_run(self):
        for command, needs_registry in (("poetry run pytest", False), ("poetry run make install", False),
                                        ("poetry install", True), ("uv run pytest", True)):
            with self.subTest(command=command):
                failed, output = self.project_report(command)
                self.assertEqual(failed, needs_registry, output)
                self.assertEqual("network.allowed: python" in output, needs_registry)

    def test_no_index_needs_manual_source_verification_not_an_offline_assumption(self):
        for command in ("pip install --no-index --no-deps ./vendor/example-1.0-py3-none-any.whl",
                        "python3 -m pip install --no-index --find-links=https://example.org/wheels demo"):
            with self.subTest(command=command):
                failed, output = self.project_report(command)
                self.assertFalse(failed, output)
                self.assertIn("UNKNOWN  network.allowed: python (--no-index)", output)
                self.assertNotIn("(offline)", output)

        failed, output = self.project_report("pip install --no-index ./local.whl && pip install demo")
        self.assertTrue(failed)
        self.assertIn("FAILED   network.allowed: python", output)

    def test_uv_run_separates_sync_options_from_forwarded_arguments(self):
        for command, needs_registry in (
            ("uv run --no-sync pytest", False),
            ("uv run --no-sync pytest --with plugin", False),
            ("uv run --no-sync --with pytest pytest", True),
            ("uv run --with=pytest --no-sync pytest", True),
            ("uv run --no-sync --with-requirements dev.txt pytest", True),
            ("uv run pytest --no-sync --offline", True),
        ):
            with self.subTest(command=command):
                failed, output = self.project_report(command)
                self.assertEqual(failed, needs_registry, output)

    def test_npm_scripts_and_forwarded_arguments_are_not_install_commands(self):
        for command in ("npm run install", "npm run-script ci", "npm test -- install",
                        "npm run check -- --offline ci"):
            with self.subTest(command=command):
                failed, output = self.project_report(command)
                self.assertFalse(failed, output)
                self.assertNotIn("network.allowed: node", output)
                self.assertIn("UNKNOWN", output)
        for command in ("npm --prefix web ci", "npm install", "npm run check -- --registry=local && npm ci"):
            with self.subTest(command=command):
                failed, output = self.project_report(command)
                self.assertTrue(failed, output)
                self.assertIn("FAILED   network.allowed: node", output)

    def github_report(self, variables, shared="GH_AW_AGENT_TOKEN"):
        def get(*args, live):
            self.assertTrue(live)
            self.assertEqual(args[:7], ("gh", "api", "--method", "GET", "--hostname", "github.com", "--paginate"))
            endpoint = args[7].removeprefix("repos/" + REPO)
            if "secrets" in endpoint:
                self.assertEqual(args[-1], ".secrets[].name")
            return answers[endpoint]

        names = "UNRELATED_REPO_NAME\nCOPILOT_GITHUB_TOKEN"
        answers = {"": "Organization", "/actions/secrets": names,
                   "/actions/organization-secrets": None if shared is None else "UNRELATED_ORG_NAME\n" + shared,
                   "/contents/.github/workflows": "\n".join(n + ".lock.yml" for n in doctor.WORKFLOWS),
                   "/actions/permissions": "true", "/actions/variables": variables}
        output = StringIO()
        instance = doctor.Doctor(self.root, self.root)
        with patch.object(instance, "run", side_effect=get), redirect_stdout(output):
            instance.github(REPO)
        return instance.failed, output.getvalue()

    def test_github_accepts_continuation_aliases_and_only_surrounding_padding(self):
        for value in (*sorted(auto_continue.ENABLED_VALUES), " On ", "\tYeS\r\n", " Off ", "y\tes", "\\ton", "typo"):
            with self.subTest(value=value):
                # jq @tsv escapes field whitespace and literal backslashes.
                encoded = json.dumps(value)[1:-1]
                failed, output = self.github_report(f"SDD_AUTO_CONTINUE\t{encoded}\nSDD_DASHBOARD\toff")
                valid = auto_continue.enabled(value) or value.strip().lower() == "off"
                self.assertEqual(failed, not valid, output)
                if valid:
                    self.assertIn(f"VERIFIED SDD_AUTO_CONTINUE: {value.strip()}\n", output)
                else:
                    self.assertIn("FAILED   SDD_AUTO_CONTINUE: unknown", output)
                    self.assertNotIn(encoded, output)

    def test_github_reads_only_names_and_distinguishes_denied_from_missing(self):
        variables = "SDD_INTAKE_ASSIGN\tMANUAL\nSDD_DASHBOARD\tOff\nAGENTIC_WORKFLOWS\tyes"
        for shared, expected in ((None, "UNKNOWN "), ("", "FAILED  "), ("GH_AW_AGENT_TOKEN", "VERIFIED")):
            _, output = self.github_report(variables, shared)
            self.assertIn(expected + " GH_AW_AGENT_TOKEN name only", output)
            self.assertIn("VERIFIED COPILOT_GITHUB_TOKEN name only", output)
            self.assertNotIn("UNRELATED_", output)
            self.assertIn("VERIFIED SDD_INTAKE_ASSIGN: MANUAL", output)
            self.assertIn("VERIFIED SDD_DASHBOARD: Off", output)
            self.assertIn("FAILED   AGENTIC_WORKFLOWS: unknown", output)
            self.assertIn("UNKNOWN  SDD_AUTO_CONTINUE: unset", output)


if __name__ == "__main__":
    unittest.main()
