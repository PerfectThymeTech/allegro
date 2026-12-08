import json
import os
import re
import shutil
import subprocess
import tempfile
import textwrap
import threading
import unittest
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
CI = (ROOT / ".github/workflows/ci.yml").read_text(encoding="utf-8")
RULESET = ROOT / "tooling/repo/rulesets/main.json"


def job_block(name):
    match = re.search(rf"^  [\w-]+:\n    name: {re.escape(name)}\n(.*?)(?=^  [\w-]+:\n|\Z)", CI, re.M | re.S)
    return match.group(0) if match else ""


def step_block(job, name):
    match = re.search(rf"^      - name: {re.escape(name)}\n(.*?)(?=^      - name:|\Z)", job, re.M | re.S)
    return match.group(0) if match else ""


def run_script(step):
    match = re.search(r"^        run: \|\n((?:^          .*\n|^\n)*)", step, re.M)
    if not match:
        raise AssertionError("workflow step has no block script")
    return textwrap.dedent(match.group(1))


class DependencyReviewTests(unittest.TestCase):
    def test_ruleset_requires_check(self):
        rules = json.loads(RULESET.read_text(encoding="utf-8"))["rules"]
        checks = next(r for r in rules if r["type"] == "required_status_checks")
        contexts = [c["context"] for c in checks["parameters"]["required_status_checks"]]
        self.assertIn("Dependency review", contexts)

    def test_job_reports_on_merge_queue(self):
        block = job_block("Dependency review")
        self.assertTrue(block, "ci.yml has no 'Dependency review' job")
        self.assertIn("merge_group:", CI)
        job_header = block.split("steps:")[0]
        self.assertNotIn("if:", job_header, "a job-level if would skip the required check")
        self.assertIn("fail-on-severity: high", block)
        self.assertIn("fail-on-scopes: runtime, development, unknown", block)
        self.assertIn("github.event_name == 'pull_request'", block)

    def test_workflow_dispatch_reviews_only_the_selected_pull_request(self):
        block = job_block("Dependency review")
        refs_step = step_block(block, "Resolve workflow-dispatch pull request refs")
        review_step = step_block(block, "Review dependency changes")
        self.assertIn("if: github.event_name == 'workflow_dispatch'", refs_step)
        self.assertIn('commits/${GITHUB_SHA}/pulls', refs_step)
        self.assertIn('select(.state == "open" and .head.sha == $sha)', refs_step)
        self.assertIn("if length == 1 then .[0] else empty end", refs_step)
        self.assertIn('if [[ -z "${pr}" ]]; then', refs_step)
        self.assertIn(
            'if [[ -z "${base_sha}" || "${base_sha}" == "null" || "${head_sha}" != "${GITHUB_SHA}" ]]; then',
            refs_step,
        )
        self.assertIn("exit 1", refs_step)
        self.assertIn("github.event_name == 'workflow_dispatch'", review_step)
        self.assertIn("base-ref: ${{ steps.dispatch-refs.outputs.base_ref }}", review_step)
        self.assertIn("head-ref: ${{ steps.dispatch-refs.outputs.head_ref }}", review_step)

    def test_review_action_is_sha_pinned(self):
        self.assertRegex(CI, r"actions/dependency-review-action@[0-9a-f]{40} # v\d")

    def test_synthetic_dependency_review_outcomes(self):
        action_path = os.environ.get("DEPENDENCY_REVIEW_ACTION")
        if not action_path:
            if os.environ.get("GITHUB_ACTIONS") == "true":
                self.fail("DEPENDENCY_REVIEW_ACTION must point to the pinned action in CI")
            self.skipTest("set DEPENDENCY_REVIEW_ACTION to the pinned action's dist/index.js")

        job = job_block("Dependency review")
        review = step_block(job, "Review dependency changes")
        checkout = step_block(job_block("Harness checks"), "Check out dependency review action for tests")
        sha = re.search(r"actions/dependency-review-action@([0-9a-f]{40})", review).group(1)
        self.assertIn(f"ref: {sha}", checkout)
        self.assertIn("fail-on-severity: high", review)
        self.assertNotIn("continue-on-error:", job)
        self.assertNotIn("continue-on-error:", review)
        self.assertNotIn("warn-only:", review)

        class Handler(BaseHTTPRequestHandler):
            def do_GET(self):
                self.server.requests.append(self.path)
                body = json.dumps(self.server.changes).encode()
                self.send_response(200)
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)

            def log_message(self, format, *args):
                pass

        change = {
            "change_type": "added", "manifest": "package-lock.json",
            "ecosystem": "npm", "name": "example-package", "version": "1.0.0",
            "package_url": "pkg:npm/example-package@1.0.0", "license": "MIT",
            "source_repository_url": None, "scope": "runtime",
            "vulnerabilities": [{
                "severity": "high", "advisory_ghsa_id": "GHSA-abcd-1234-5678",
                "advisory_summary": "Example advisory",
                "advisory_url": "https://github.com/advisories/GHSA-abcd-1234-5678",
            }],
        }
        critical_change = {
            **change,
            "vulnerabilities": [{**change["vulnerabilities"][0], "severity": "critical"}],
        }
        moderate_change = {
            **change,
            "vulnerabilities": [{**change["vulnerabilities"][0], "severity": "moderate"}],
        }
        server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()
        try:
            with tempfile.TemporaryDirectory() as tmp:
                event = Path(tmp, "event.json")
                event.write_text(json.dumps({"pull_request": {
                    "number": 1, "base": {"sha": "base"}, "head": {"sha": "head"},
                }}))
                summary = Path(tmp, "summary")
                summary.touch()
                env = {k: v for k, v in os.environ.items()
                       if not k.startswith(("INPUT_", "GITHUB_"))}
                env.update({
                    "GITHUB_API_URL": f"http://127.0.0.1:{server.server_port}",
                    "GITHUB_REPOSITORY": "example/project",
                    "GITHUB_EVENT_NAME": "pull_request",
                    "GITHUB_EVENT_PATH": str(event),
                    "GITHUB_STEP_SUMMARY": str(summary),
                    "INPUT_REPO-TOKEN": "test",
                })
                for key, value in re.findall(r"^          ([\w-]+): (.+)$", review, re.M):
                    if not value.startswith("${{"):
                        env[f"INPUT_{key.upper()}"] = value
                # Keep the synthetic test offline; scorecard lookups use external services.
                env["INPUT_SHOW-OPENSSF-SCORECARD"] = "false"
                for changes, expected, assert_advisory in (
                    ([], 0, False),
                    ([change], 1, True),
                    ([{**change, "scope": "development"}], 1, True),
                    ([{**change, "scope": "unknown"}], 1, True),
                    ([critical_change], 1, True),
                    ([moderate_change], 0, False),
                ):
                    with self.subTest(changes=changes):
                        server.changes = changes
                        server.requests = []
                        result = subprocess.run(
                            ["node", str(Path(action_path).resolve())],
                            cwd=tmp, env=env, capture_output=True, text=True, timeout=30,
                        )
                        self.assertEqual(result.returncode, expected, result.stdout + result.stderr)
                        self.assertEqual(len(server.requests), 1, server.requests)
                        self.assertIn("/repos/example/project/dependency-graph/compare/base...head",
                                      server.requests[0])
                        if assert_advisory:
                            self.assertIn("example-package", result.stdout)
                            self.assertIn("GHSA-abcd-1234-5678", result.stdout)
        finally:
            server.shutdown()
            thread.join()
            server.server_close()


class PowerShellLintTests(unittest.TestCase):
    def test_analyzer_scans_tooling_not_generated(self):
        job = job_block("Harness checks")
        install = step_block(job, "Install PSScriptAnalyzer")
        lint = step_block(job, "Lint PowerShell scripts")
        self.assertIn("Install-Module -Name PSScriptAnalyzer -RequiredVersion 1.24.0", install)
        self.assertIn("Import-Module PSScriptAnalyzer -RequiredVersion 1.24.0", lint)
        self.assertIn("Invoke-ScriptAnalyzer", lint)
        self.assertIn("-Path tooling", lint)
        self.assertNotIn("-Path .specify", CI)

    def test_analyzer_errors_fail_with_rule_and_location_annotations(self):
        lint = step_block(job_block("Harness checks"), "Lint PowerShell scripts")
        self.assertIn("-Severity Error,Warning", lint)
        self.assertIn("$results | Where-Object Severity -eq 'Error'", lint)
        self.assertIn("if (@($results | Where-Object Severity -eq 'Error').Count -gt 0) { exit 1 }", lint)
        self.assertIn("::$level file=$($r.ScriptPath),line=$($r.Line)::", lint)
        self.assertIn("$($r.RuleName): $($r.Message)", lint)

    def test_lint_step_on_fixture_scripts(self):
        if not shutil.which("pwsh"):
            if os.environ.get("GITHUB_ACTIONS") == "true":
                self.fail("pwsh is required in CI")
            self.skipTest("pwsh is not installed")
        available = subprocess.run(
            ["pwsh", "-NoProfile", "-Command",
             "if (-not (Get-Module -ListAvailable PSScriptAnalyzer | "
             "Where-Object Version -eq '1.24.0')) { exit 1 }"],
            capture_output=True, text=True,
        )
        if available.returncode:
            if os.environ.get("GITHUB_ACTIONS") == "true":
                self.fail("PSScriptAnalyzer 1.24.0 is required in CI")
            self.skipTest("PSScriptAnalyzer 1.24.0 is not installed")

        script = run_script(step_block(job_block("Harness checks"), "Lint PowerShell scripts"))
        cases = (
            ("error", "ConvertTo-SecureString 'sample' -AsPlainText -Force\n",
             1, "error", "PSAvoidUsingConvertToSecureStringWithPlainText"),
            ("warning", 'Write-Host "hello"\n', 0, "warning", "PSAvoidUsingWriteHost"),
            ("clean", 'Write-Output "hello"\n', 0, None, None),
        )
        for name, content, status, level, rule in cases:
            with self.subTest(name=name), tempfile.TemporaryDirectory() as tmp:
                tooling = Path(tmp, "tooling")
                tooling.mkdir()
                fixture = tooling / f"{name}.ps1"
                fixture.write_text(content)
                result = subprocess.run(
                    ["pwsh", "-NoProfile", "-NonInteractive", "-Command",
                     "$ErrorActionPreference = 'Stop'\n" + script],
                    cwd=tmp, capture_output=True, text=True, timeout=30,
                )
                self.assertEqual(result.returncode, status, result.stdout + result.stderr)
                annotations = [line for line in result.stdout.splitlines()
                               if line.startswith(("::error ", "::warning "))]
                if level:
                    self.assertEqual(len(annotations), 1, result.stdout)
                    self.assertIn(f"::{level} file={fixture},line=1::{rule}:", annotations[0])
                else:
                    self.assertEqual(annotations, [], result.stdout)


if __name__ == "__main__":
    unittest.main()
