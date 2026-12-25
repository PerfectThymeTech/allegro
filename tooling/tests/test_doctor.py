"""Run the preflight without executing tools, workflows or GitHub requests."""

from contextlib import redirect_stderr, redirect_stdout
from io import StringIO
import json
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from tooling.repo import doctor


REPO = "example/adopter"
RULESET = "tooling/repo/rulesets/main.json"
TEMPLATE_CHECKS = ("SDD gates", "Harness checks", "Dependency review", "Project checks")


def check_rule(checks):
    return {"type": "required_status_checks", "parameters": {
        "strict_required_status_checks_policy": False, "required_status_checks": checks}}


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
        self.api = {}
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
                        '  TIERS = {"strong":"claude-pro?effort=high","cheap":"claude-pro?effort=medium"}\n')
            self.put(doctor.WF + name + ".md", "---\nif: vars.AGENTIC_WORKFLOWS == 'on'\n"
                     "env:\n  COPILOT_GITHUB_TOKEN: ${{ secrets.COPILOT_GITHUB_TOKEN }}\n"
                     f"engine:\n  id: copilot\n  model: {engine}\nmodel-routing: false\n{body}---\n")
            meta = json.dumps({"agent_model": engine, "compiler_version": self.aw})
            manifest = json.dumps({"agent_metadata": profiles})
            self.put(doctor.WF + name + ".lock.yml", f"# gh-aw-metadata: {meta}\n# gh-aw-manifest: {manifest}\n")

    def github_fixture(self, checks, pages):
        self.put(RULESET, {
            "target": "branch", "enforcement": "active",
            "conditions": {"ref_name": {"include": ["~DEFAULT_BRANCH"], "exclude": []}},
            "rules": [check_rule(checks)],
        })
        self.api = {
            "": json.dumps({"owner": "Organization", "default_branch": "main"}),
            "/actions/secrets": "COPILOT_GITHUB_TOKEN",
            "/actions/organization-secrets": "GH_AW_AGENT_TOKEN",
            "/contents/.github/workflows": "\n".join(n + ".lock.yml" for n in doctor.WORKFLOWS),
            "/actions/permissions": "true",
            "/actions/variables": "",
            "/rules/branches/main?per_page=100": json.dumps(pages) if pages is not None else None,
        }

    def probe(self, instance, *args, live=False):
        self.calls.append(args)
        if args[:2] == ("gh", "api"):
            self.assertTrue(live)
            self.assertEqual(args[:7], ("gh", "api", "--method", "GET", "--hostname", "github.com", "--paginate"))
            if args[7] == "--slurp":
                path, = args[8:]
            else:
                path, flag, query = args[7:]
                self.assertEqual(flag, "--jq")
                if path == "repos/" + REPO:
                    self.assertIn(".owner.type", query)
                    self.assertIn(".default_branch", query)
                if "secrets" in path:
                    self.assertEqual(query, ".secrets[].name")
            self.assertTrue(path.startswith("repos/" + REPO))
            endpoint = path.removeprefix("repos/" + REPO)
            self.assertIn(endpoint, self.api)
            self.assertEqual(args[7] == "--slurp", endpoint.startswith("/rules/branches/"))
            return self.api[endpoint]
        self.assertFalse(live)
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

    def checkout_snapshot(self):
        return {p: p.read_bytes() if p.is_file() else None for p in self.root.rglob("*")}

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
        before = self.checkout_snapshot()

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
        self.assertEqual(before, self.checkout_snapshot())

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

    def test_expected_checks_union_providers_and_keep_exact_contexts(self):
        self.github_fixture([{"context": "Build"}, {"context": "build"},
                             {"context": "Build", "integration_id": 7}], [[]])
        policy = json.loads((self.root / RULESET).read_text())
        policy["rules"].extend([{"type": "deletion"}, check_rule([
            {"context": "Build", "integration_id": 7}, {"context": "Build", "integration_id": 42},
            {"context": "Build"}])])
        self.put(RULESET, policy)
        instance = doctor.Doctor(self.root, self.root)
        expected = {"Build": {7, 42}, "build": set()}
        self.assertEqual(instance.expected_checks("release/current"), expected)
        policy["conditions"]["ref_name"]["include"] = ["refs/heads/release/current"]
        self.put(RULESET, policy)
        self.assertEqual(instance.expected_checks("release/current"), expected)
        self.assertRaises(doctor.PolicyError, instance.expected_checks, "main")

    def test_expected_checks_require_active_unambiguous_nonempty_baseline(self):
        self.github_fixture([{"context": "Build"}], [[]])
        policy = json.loads((self.root / RULESET).read_text())
        instance = doctor.Doctor(self.root, self.root)
        for change in ({"target": "tag"}, {"enforcement": "evaluate"}, {"enforcement": "disabled"},
                       {"conditions": {}}, {"conditions": {"ref_name": {"include": ["~ALL"], "exclude": []}}},
                       {"conditions": {"ref_name": {"include": ["~DEFAULT_BRANCH"], "exclude": ["refs/heads/main"]}}},
                       {"rules": []}, {"rules": [{"type": "pull_request"}]}, {"rules": [check_rule([])]},
                       {"rules": None}):
            with self.subTest(change=change):
                self.put(RULESET, policy | change)
                self.assertRaises(doctor.PolicyError, instance.expected_checks, "main")
        self.assertFalse(instance.failed)

    def test_unreadable_or_ambiguous_baseline_is_not_a_doctor_failure(self):
        instance = doctor.Doctor(self.root, self.root)
        self.assertRaises(doctor.PolicyError, instance.expected_checks, "main")
        self.github_fixture([{"context": "Build"}], [[]])
        path = self.root / RULESET
        valid = path.read_text()
        other = path.rename(self.root / "other.json")
        path.symlink_to(other)
        self.assertRaises(doctor.PolicyError, instance.expected_checks, "main")
        path.unlink()
        for content in (b"\xff", b"{", b"[]", b'{"rules": [],' + valid[1:].encode()):
            with self.subTest(content=content):
                path.write_bytes(content)
                self.assertRaises(doctor.PolicyError, instance.expected_checks, "main")
        self.assertFalse(instance.failed)
        instance.failed = True
        self.assertRaises(doctor.PolicyError, instance.expected_checks, "main")
        self.assertTrue(instance.failed)

    def test_invalid_rule_or_check_invalidates_the_whole_inventory(self):
        valid = check_rule([{"context": "Build"}])
        for rule in (None, {}, {"type": " "}, {"type": "required_status_checks"},
                     {"type": "required_status_checks", "parameters": {}}, check_rule("Build")):
            with self.subTest(rule=rule):
                self.assertRaises(doctor.PolicyError, doctor.required_checks, [valid, rule])
        invalid = [None, {}, {"context": 1}, {"context": " "}, {"context": "test\nFAILED"},
                   {"context": "test\x1b"}, {"context": "\ud800"}]
        invalid.extend({"context": "Build", "integration_id": value}
                       for value in (None, True, 0, -1, 1.5, "7", []))
        for check in invalid:
            with self.subTest(check=check):
                self.assertRaises(doctor.PolicyError, doctor.required_checks, [valid, check_rule([check])])

    def test_effective_checks_use_encoded_default_branch_and_all_pages(self):
        first = check_rule([{"context": "Build"}])
        inherited = check_rule([{"context": "Build", "integration_id": 7}, {"context": "Review"}])
        inherited["ruleset_source_type"] = "Organization"
        self.github_fixture([], [[first], [{"type": "deletion"}, inherited]])
        self.api[""] = json.dumps({"owner": "User", "default_branch": "release/current"})
        endpoint = "/rules/branches/release%2Fcurrent?per_page=100"
        self.api[endpoint] = self.api.pop("/rules/branches/main?per_page=100")
        instance = doctor.Doctor(self.root, self.root)
        with patch.object(doctor.Doctor, "run", autospec=True, side_effect=self.probe):
            owner, branch = instance.github_metadata(REPO)
            self.assertEqual((owner, branch), ("User", "release/current"))
            self.assertEqual(instance.effective_checks(REPO, branch), {"Build": {7}, "Review": set()})
        self.assertEqual(len(self.calls), 2)
        self.assertEqual(self.calls[-1][7:], ("--slurp", "repos/" + REPO + endpoint))

    def test_effective_checks_distinguish_empty_from_incomplete_or_invalid(self):
        self.github_fixture([], [[]])
        instance = doctor.Doctor(self.root, self.root)
        valid = [check_rule([{"context": "Build"}])]
        with patch.object(doctor.Doctor, "run", autospec=True, side_effect=self.probe):
            for pages in ([[]], [[{"type": "deletion"}]], [[check_rule([])]]):
                self.api["/rules/branches/main?per_page=100"] = json.dumps(pages)
                self.assertEqual(instance.effective_checks(REPO, "main"), {})
            for response in (None, "", "[[", "[]", "{}", json.dumps(valid), json.dumps([valid, None]),
                             json.dumps([valid, [check_rule([{"context": "Build", "integration_id": None}])]]),
                             json.dumps([[check_rule([{"context": "Build\ufffd"}])]]),
                             '[[{"type":"required_status_checks","type":"deletion"}]]'):
                with self.subTest(response=response):
                    self.api["/rules/branches/main?per_page=100"] = response
                    self.assertRaises(doctor.PolicyError, instance.effective_checks, REPO, "main")
        self.assertFalse(instance.failed)

    def test_effective_checks_ignore_partial_output_on_failure(self):
        instance = doctor.Doctor(self.root, self.root)
        partial = json.dumps([[check_rule([{"context": "Build"}])]]).encode()
        with patch.object(instance, "tool", return_value="gh"), patch.object(doctor.subprocess, "run") as run:
            run.return_value = doctor.subprocess.CompletedProcess(["gh"], 1, stdout=partial)
            with self.assertRaisesRegex(doctor.PolicyError, "effective rules unavailable"):
                instance.effective_checks(REPO, "main")
            run.side_effect = doctor.subprocess.TimeoutExpired(["gh"], 90, output=partial)
            with self.assertRaisesRegex(doctor.PolicyError, "effective rules unavailable"):
                instance.effective_checks(REPO, "main")

    def test_github_metadata_validates_owner_and_branch_independently(self):
        self.github_fixture([], [[]])
        instance = doctor.Doctor(self.root, self.root)
        with patch.object(doctor.Doctor, "run", autospec=True, side_effect=self.probe):
            for response in (None, "", "[]", "not JSON"):
                self.api[""] = response
                self.assertEqual(instance.github_metadata(REPO), (None, None))
            self.api[""] = json.dumps({"owner": [], "default_branch": "main"})
            self.assertEqual(instance.github_metadata(REPO), (None, "main"))
            for branch in (None, 1, "", "@", "/main", "a//b", "a/../b", ".hidden", "a.lock/b",
                           "bad branch", "topic*", "topic?", "bad\nname", "bad\ud800", "bad\ufffd"):
                with self.subTest(branch=branch):
                    self.api[""] = json.dumps({"owner": "Organization", "default_branch": branch})
                    self.assertEqual(instance.github_metadata(REPO), ("Organization", None))
                    self.assertRaises(doctor.PolicyError, instance.effective_checks, REPO, branch)
        self.api[""] = json.dumps({"owner": "Organization"})
        _, output = self.diagnose("--github", "--repo", REPO)
        self.assertIn("VERIFIED GH_AW_AGENT_TOKEN name only", output)
        self.assertFalse(any("--slurp" in call for call in self.calls))

    def test_github_reports_only_the_missing_check_from_pr_188(self):
        checks = [{"context": name} for name in TEMPLATE_CHECKS]
        effective = [check for check in checks if check["context"] != "Dependency review"]
        self.github_fixture(checks, [[check_rule(effective)]])
        code, output = self.diagnose("--github", "--repo", REPO)
        self.assertEqual(code, 1)
        self.assertEqual([line for line in output.splitlines() if " main:" in line], [
            'FAILED   main: missing required checks: "Dependency review" (any provider)'
            ' - verify default-branch rules in Settings > Rules > Rulesets'])
        self.assertEqual(sum("--slurp" in call for call in self.calls), 1)

    def test_github_matches_split_inherited_rules_on_the_actual_branch(self):
        checks = [{"context": name} for name in TEMPLATE_CHECKS]
        checks[0]["integration_id"] = 42
        inherited = check_rule([checks[1], checks[0], checks[1]])
        inherited["ruleset_source_type"] = "Organization"
        self.github_fixture(checks, [[check_rule([checks[3], checks[2]])], [inherited]])
        self.api[""] = json.dumps({"owner": "Organization", "default_branch": "release/current"})
        self.api["/rules/branches/release%2Fcurrent?per_page=100"] = self.api.pop("/rules/branches/main?per_page=100")
        code, output = self.diagnose("--github", "--repo", REPO)
        self.assertEqual(code, 0, output)
        self.assertEqual([line for line in output.splitlines() if " release/current:" in line],
                         ["VERIFIED release/current: required checks match exactly"])

    def test_github_empty_policy_lists_every_missing_check_once(self):
        checks = [{"context": name} for name in TEMPLATE_CHECKS]
        self.github_fixture(checks + checks, [[]])
        code, output = self.diagnose("--github", "--repo", REPO)
        self.assertEqual(code, 1)
        gaps = ", ".join(f'"{name}" (any provider)' for name in sorted(TEMPLATE_CHECKS))
        self.assertEqual([line.split(" - ")[0] for line in output.splitlines() if " main:" in line],
                         ["FAILED   main: missing required checks: " + gaps])

    def test_github_quotes_branch_and_lists_missing_providers_in_order(self):
        self.github_fixture([{"context": "Build", "integration_id": i} for i in (42, 7, 42)], [[]])
        self.api[""] = json.dumps({"owner": "Organization", "default_branch": 'release/"v2"'})
        self.api["/rules/branches/release%2F%22v2%22?per_page=100"] = self.api.pop("/rules/branches/main?per_page=100")
        code, output = self.diagnose("--github", "--repo", REPO)
        self.assertEqual(code, 1)
        self.assertIn(r'FAILED   "release/\"v2\"": missing required checks: "Build" (providers 7, 42)', output)

    def test_github_reports_missing_and_inherited_checks_on_separate_lines(self):
        inherited = check_rule([{"context": "Legal review", "integration_id": 42}])
        inherited["ruleset_source_type"] = "Organization"
        self.github_fixture([{"context": "Dependency review"}], [[{"type": "deletion"}], [inherited]])
        code, output = self.diagnose("--github", "--repo", REPO)
        self.assertEqual(code, 1, output)
        self.assertEqual([line for line in output.splitlines() if " main:" in line], [
            'FAILED   main: missing required checks: "Dependency review" (any provider)'
            ' - verify default-branch rules in Settings > Rules > Rulesets',
            'VERIFIED main: additional or stricter requirements: "Legal review" (provider 42)'
            ' - confirm inherited policy with the organization owner'])

    def test_github_reports_both_directions_of_a_provider_replacement(self):
        expected = [{"context": "Build", "integration_id": i} for i in (42, 7)]
        actual = [{"context": "Build", "integration_id": i} for i in (99, 7, 11, 99)]
        self.github_fixture(expected, [[check_rule(actual)]])
        code, output = self.diagnose("--github", "--repo", REPO)
        self.assertEqual(code, 1, output)
        self.assertEqual([line.split(" - ")[0] for line in output.splitlines() if " main:" in line], [
            'FAILED   main: missing provider restriction: "Build" (expected 7, 42, actual 7, 11, 99; missing 42)',
            'VERIFIED main: additional or stricter requirements: "Build" (additional providers 11, 99)'])

    def test_github_reports_only_new_providers_when_all_expected_pins_remain(self):
        build = {"context": "Build", "integration_id": 7}
        self.github_fixture([build], [[check_rule([build])], [check_rule([build | {"integration_id": 42}])]])
        code, output = self.diagnose("--github", "--repo", REPO)
        self.assertEqual(code, 0, output)
        self.assertEqual([line.split(" - ")[0] for line in output.splitlines() if " main:" in line], [
            'VERIFIED main: additional or stricter requirements: "Build" (expected 7, actual 7, 42; additional 42)'])

    def test_github_groups_extra_checks_and_preserves_unrelated_failures(self):
        build = {"context": "Build"}
        extra = [{"context": "Review", "integration_id": i} for i in (42, 7, 42)]
        self.github_fixture([build], [[check_rule(extra)], [check_rule([build, {"context": "Audit"}])]])
        for status in (0, 1):
            with self.subTest(status=status):
                if status:
                    self.api["/actions/secrets"] = ""
                code, output = self.diagnose("--github", "--repo", REPO)
                self.assertEqual(code, status, output)
                self.assertEqual([line for line in output.splitlines() if " main:" in line], [
                    'VERIFIED main: additional or stricter requirements: "Audit" (any provider),'
                    ' "Review" (providers 7, 42) - confirm inherited policy with the organization owner'])
                if status:
                    self.assertIn("FAILED   COPILOT_GITHUB_TOKEN name only", output)

    def test_github_distinguishes_missing_and_stronger_provider_restrictions(self):
        check = {"context": 'Build "release"'}
        pinned = check | {"integration_id": 42}
        for expected, actual, status, label in (
                (pinned, check, 1, "FAILED   main: missing provider restriction"),
                (check, pinned, 0, "VERIFIED main: additional or stricter requirements")):
            with self.subTest(expected=expected):
                self.github_fixture([expected], [[check_rule([actual])]])
                code, output = self.diagnose("--github", "--repo", REPO)
                self.assertEqual(code, status, output)
                self.assertIn(label, output)
                self.assertNotIn("match exactly", output)
                if status:
                    self.assertIn(r'"Build \"release\"" (expected 42, actual any)', output)
                    self.assertNotIn("additional or stricter", output)
                else:
                    self.assertIn(r'"Build \"release\"" (expected any, actual 42)', output)

    def test_github_combines_missing_checks_and_pins_on_one_line(self):
        self.github_fixture([{"context": "Build", "integration_id": 42}, {"context": "Lint"}],
                            [[check_rule([{"context": "Build"}])]])
        code, output = self.diagnose("--github", "--repo", REPO)
        self.assertEqual(code, 1, output)
        self.assertEqual([line for line in output.splitlines() if " main:" in line], [
            'FAILED   main: missing required checks and provider restrictions: "Build" (expected 42, actual any),'
            ' "Lint" (any provider) - verify default-branch rules in Settings > Rules > Rulesets'])

    def test_github_never_reports_a_match_from_incomplete_evidence(self):
        checks = [{"context": "Build"}]
        self.github_fixture(checks, [[check_rule(checks)], None])
        code, output = self.diagnose("--github", "--repo", REPO)
        self.assertEqual(code, 0, output)
        lines = [line for line in output.splitlines() if " main:" in line]
        self.assertEqual(len(lines), 1)
        self.assertTrue(lines[0].startswith("UNKNOWN  main:"), lines)

    def assert_unknown_policy(self, reason, guidance, *, status=0):
        code, output = self.diagnose("--github", "--repo", REPO)
        self.assertEqual(code, status, output)
        lines = [line for line in output.splitlines() if " main:" in line or "default branch unavailable" in line]
        self.assertEqual(lines, [f"UNKNOWN  {reason} - {guidance}"])
        for text in ("match exactly", "missing required checks", "missing provider restriction",
                     "additional or stricter requirements", "PRIVATE_MARKER", "\x1b"):
            self.assertNotIn(text, output)
        self.assertIn("VERIFIED repository Actions enabled", output)
        return output

    def test_unknown_local_policy_explains_what_to_verify_without_requesting_rules(self):
        self.github_fixture([], [[check_rule([{"context": "Remote"}])]])
        path = self.root / RULESET
        baseline = json.loads(path.read_text())
        guidance = "verify the checkout's " + RULESET
        for policy, reason in (
                (None, "local ruleset unreadable"),
                ('{"PRIVATE_MARKER":', "invalid local ruleset"),
                (baseline | {"conditions": {}}, "cannot confirm local ruleset applies to the default branch"),
                (baseline | {"rules": [{"type": "deletion"}]}, "no local required checks declared"),
                (baseline, "no local required checks declared"),
                (baseline | {"rules": [check_rule([]), check_rule([{"context": "Build"}])]},
                 "empty local required-check list alongside declared checks"),
                (baseline | {"rules": [check_rule([{"context": "Build", "integration_id": -1}])]},
                 "ambiguous local check provider"),
                (baseline | {"rules": [check_rule([{"context": "Build\nFAILED PRIVATE_MARKER"}])]},
                 "invalid local check context")):
            with self.subTest(reason=reason):
                if policy is None:
                    path.unlink()
                else:
                    self.put(RULESET, policy)
                self.assert_unknown_policy("main: " + reason, guidance)
        self.assertFalse(any("--slurp" in call for call in self.calls))

    def test_unknown_effective_policy_does_not_expose_partial_or_malformed_evidence(self):
        self.github_fixture([{"context": "Build"}], None)
        first = [check_rule([{"context": "PRIVATE_MARKER"}])]
        for response, reason in (
                (None, "effective rules unavailable"),
                ("[]", "incomplete or invalid effective rules"),
                ('{"message":"PRIVATE_MARKER"}', "incomplete or invalid effective rules"),
                (json.dumps([first, None]), "incomplete or invalid effective rules"),
                (json.dumps([first, [check_rule([{"context": "Build", "integration_id": None}])]]),
                 "ambiguous effective check provider"),
                (json.dumps([first, [check_rule([{"context": "\x1b[31mFAILED\nPRIVATE_MARKER"}])]]),
                 "invalid effective check context")):
            with self.subTest(reason=reason):
                self.api["/rules/branches/main?per_page=100"] = response
                self.assert_unknown_policy("main: " + reason, "check branch rules and read access with an administrator")

    def test_unknown_branch_is_not_echoed_or_guessed(self):
        self.github_fixture([{"context": "Build"}], [[]])
        self.api[""] = json.dumps({"owner": "Organization", "default_branch": "bad\u2028FAILED PRIVATE_MARKER"})
        self.assert_unknown_policy("default branch unavailable", "verify the target repository and its default branch")
        self.assertFalse(any("--slurp" in call for call in self.calls))

    def test_unknown_policy_does_not_clear_an_earlier_failure(self):
        self.github_fixture([{"context": "Build"}], None)
        self.api["/actions/secrets"] = ""
        output = self.assert_unknown_policy("main: effective rules unavailable",
                                            "check branch rules and read access with an administrator", status=1)
        self.assertIn("FAILED   COPILOT_GITHUB_TOKEN name only", output)

    def test_ruleset_fixtures_do_not_enable_github(self):
        self.github_fixture([{"context": "Build"}], [[]])
        for args in ((), ("--repo", REPO), ("--compile", "--repo", REPO)):
            with self.subTest(args=args):
                code, output = self.diagnose(*args)
                self.assertEqual(code, 0, output)
                self.assertIn("UNKNOWN  remote activation metadata", output)
                self.assertFalse(any(call[:2] == ("gh", "api") for call in self.calls))

    def test_github_and_combined_reports_leave_checkout_unchanged(self):
        self.github_fixture([{"context": "Build"}], [[]])
        before = self.checkout_snapshot()
        for flags in ((), ("--compile",)):
            with self.subTest(flags=flags):
                self.calls.clear()
                code, output = self.diagnose("--github", "--repo", REPO, *flags)
                self.assertEqual(code, 1, output)
                self.assertIn('FAILED   main: missing required checks: "Build"', output)
                self.assertEqual(sum("--slurp" in call for call in self.calls), 1)
                compiles = sum(call[:3] == ("gh", "aw", "compile") for call in self.calls)
                self.assertEqual(compiles, 1 if flags else 0)
                if flags:
                    self.assertIn("VERIFIED generated locks for " + REPO, output)
                self.assertEqual(before, self.checkout_snapshot())

    def test_matching_rules_do_not_mask_compile_drift(self):
        checks = [{"context": "Build"}]
        self.github_fixture(checks, [[check_rule(checks)]])
        before = self.checkout_snapshot()

        def drift(copy):
            self.assertFalse((copy / RULESET).exists())
            (copy / doctor.ACTION_LOCK).write_text("{}")

        self.compile_copy = drift
        code, output = self.diagnose("--compile", "--github", "--repo", REPO)
        self.assertEqual(code, 1, output)
        self.assertIn("FAILED   generated locks for " + REPO, output)
        self.assertIn("VERIFIED main: required checks match exactly", output)
        self.assertEqual(before, self.checkout_snapshot())

    def test_invalid_github_arguments_exit_before_running_tools(self):
        for args in (("--github",), ("--compile", "--github"), ("--github", "--repo", "owner"),
                     ("--github", "--repo", "owner/.."), ("--github", "--repo", "owner/repo/extra")):
            with self.subTest(args=args), redirect_stderr(StringIO()) as errors:
                with self.assertRaises(SystemExit) as raised:
                    self.diagnose(*args)
                self.assertEqual(raised.exception.code, 2)
                self.assertIn("usage:", errors.getvalue())
                self.assertEqual(self.calls, [])

    def test_github_reads_only_names_and_distinguishes_denied_from_missing(self):
        self.github_fixture([{"context": "Build"}], [[]])
        self.api["/actions/secrets"] = "UNRELATED_REPO_NAME\nCOPILOT_GITHUB_TOKEN"
        self.api["/actions/variables"] = "SDD_INTAKE_ASSIGN\tMANUAL\nSDD_DASHBOARD\tOff\nAGENTIC_WORKFLOWS\tyes"
        for shared, expected in ((None, "UNKNOWN "), ("", "FAILED  "), ("GH_AW_AGENT_TOKEN", "VERIFIED")):
            self.api["/actions/organization-secrets"] = None if shared is None else "UNRELATED_ORG_NAME\n" + shared
            _, output = self.diagnose("--github", "--repo", REPO)
            self.assertIn(expected + " GH_AW_AGENT_TOKEN name only", output)
            self.assertIn("VERIFIED COPILOT_GITHUB_TOKEN name only", output)
            self.assertNotIn("UNRELATED_", output)
            self.assertIn("VERIFIED SDD_INTAKE_ASSIGN: MANUAL", output)
            self.assertIn("VERIFIED SDD_DASHBOARD: Off", output)
            self.assertIn("FAILED   AGENTIC_WORKFLOWS: unknown", output)


if __name__ == "__main__":
    unittest.main()
