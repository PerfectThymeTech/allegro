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
HARNESS_FILES = "".join(re.findall(r"^  HARNESS_FILES: \|\n((?:    .*\n)+)", CI, re.M))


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


class SpecOnlyChangesTests(unittest.TestCase):
    """The `changes` job may skip the expensive jobs only if no code is untested."""

    def setUp(self):
        self.job = job_block("Changed files")
        if not self.job:
            self.skipTest("ci.yml has no 'Changed files' job")
        for tool in ("bash", "git", "jq"):
            if not shutil.which(tool):
                if os.environ.get("GITHUB_ACTIONS") == "true":
                    self.fail(f"{tool} is required in CI")
                self.skipTest(f"{tool} is not installed")
        tmp = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
        self.addCleanup(tmp.cleanup)
        self.tmp = Path(tmp.name)
        self.origin = self.tmp / "origin"
        self.origin.mkdir()
        self.git("init", "-q", "-b", "main")
        self.commit("base", {"src/app.py": "1\n", "specs/001-a/spec.md": "1\n"})
        self.git("checkout", "-q", "-b", "feature")

    def git(self, *args, cwd=None):
        return subprocess.run(
            ["git", "-c", "user.name=t", "-c", "user.email=t@example.com", "-c", "commit.gpgsign=false",
             "-c", "core.autocrlf=false", *args],
            cwd=cwd or self.origin, check=True, capture_output=True, text=True).stdout.strip()

    def commit(self, message, files):
        for name, content in files.items():
            path = self.origin / name
            if content is None:
                path.unlink()
                continue
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(content, encoding="utf-8")
        self.git("add", "-A")
        self.git("commit", "-q", "-m", message)
        return self.git("rev-parse", "HEAD")

    def decide(self, commits=(), api_fails=False, merge=True, base="main", output="code", **env):
        """Run the step on a shallow checkout; `commits` are (sha, run result, `Project checks` result)."""
        if merge:
            self.git("checkout", "-q", "--detach", base)
            self.git("merge", "-q", "--no-ff", "-m", "test merge", "feature")
        self.git("update-ref", "refs/pull/1/merge", "HEAD")
        self.git("checkout", "-q", "feature")
        with tempfile.TemporaryDirectory(dir=self.tmp, ignore_cleanup_errors=True) as tmp:
            work, tools = Path(tmp, "work"), Path(tmp, "tools")
            work.mkdir()
            tools.mkdir()
            self.git("init", "-q", cwd=work)
            self.git("remote", "add", "origin", self.origin.as_uri(), cwd=work)
            self.git("fetch", "-q", "--depth=2", "origin", "refs/pull/1/merge", cwd=work)
            self.git("checkout", "-q", "--detach", "FETCH_HEAD", cwd=work)
            nodes = [{"commit": {"oid": sha, "checkSuites": {"nodes": [
                {"conclusion": "SUCCESS", "checkRuns": {"nodes": []}},
                {"conclusion": run, "checkRuns": {"nodes": [{"conclusion": project}]}},
            ]}}} for sha, run, project in commits]
            Path(tmp, "response.json").write_text(json.dumps(
                {"data": {"repository": {"pullRequest": {"commits": {"nodes": nodes}}}}}), encoding="utf-8")
            gh = tools / "gh"
            gh.write_text("#!/bin/bash\n" + ("exit 1\n" if api_fails else 'cat "$RESPONSE"\n'),
                          encoding="utf-8", newline="\n")
            gh.chmod(0o755)
            script = Path(tmp, "step.sh")
            script.write_text(run_script(step_block(self.job, "Compare with the base and the last green commit")),
                              encoding="utf-8", newline="\n")
            written = Path(tmp, "output")
            written.touch()
            result = subprocess.run(
                [shutil.which("bash"), "-e", script.as_posix()], cwd=work, capture_output=True, text=True, timeout=60,
                env={**os.environ, "PATH": f"{tools}{os.pathsep}{os.environ['PATH']}", "PR": "1",
                     "GITHUB_EVENT_NAME": "pull_request", "GITHUB_REF": "", "DEFAULT_BRANCH": "main",
                     "HARNESS_FILES": HARNESS_FILES,
                     "GITHUB_REPOSITORY": "octo/repo", "GITHUB_OUTPUT": written.as_posix(),
                     "RESPONSE": Path(tmp, "response.json").as_posix(), **env})
            self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
            return next(line for line in written.read_text(encoding="utf-8").split() if line.startswith(f"{output}="))

    def test_pull_request_that_changes_only_specs_skips(self):
        self.commit("spec", {"specs/002-b/spec.md": "1\n"})
        self.git("checkout", "-q", "main")
        self.commit("main moved", {"src/app.py": "2\n"})
        self.assertEqual(self.decide(api_fails=True), "code=false")

    def test_spec_push_after_a_green_commit_skips(self):
        green = self.commit("code", {"src/app.py": "2\n"})
        self.commit("ledger", {"specs/001-a/gates.md": "1\n"})
        cancelled = self.commit("ledger", {"specs/001-a/gates.md": "2\n"})
        self.commit("ledger", {"specs/001-a/gates.md": "3\n"})
        self.assertEqual(self.decide([(green, "SUCCESS", "SUCCESS"), (cancelled, "CANCELLED", "CANCELLED")]),
                         "code=false")

    def test_only_a_green_run_that_included_project_checks_counts(self):
        code = self.commit("code", {"src/app.py": "2\n"})
        self.commit("ledger", {"specs/001-a/gates.md": "1\n"})
        for run, project in (("FAILURE", "FAILURE"), ("FAILURE", "SUCCESS"), ("CANCELLED", "SUCCESS"),
                             (None, "SUCCESS"), (None, None), ("SUCCESS", "SKIPPED")):
            with self.subTest(run=run, project=project):
                self.assertEqual(self.decide([(code, run, project)]), "code=true")

    def test_code_after_the_green_commit_runs(self):
        for name, files in (
            ("edit", {"src/app.py": "3\n"}),
            ("move into specs/", {"src/app.py": None, "specs/001-a/app.py": "2\n"}),
            ("similar names", {"specs.py": "1\n"}),
            ("nested specs/", {"src/specs/a.py": "1\n"}),
        ):
            with self.subTest(name):
                self.git("checkout", "-q", "-B", "feature", "main")
                green = self.commit("code", {"src/app.py": "2\n"})
                self.commit(name, files)
                self.commit("ledger", {"specs/001-a/gates.md": "1\n"})
                self.assertEqual(self.decide([(green, "SUCCESS", "SUCCESS")]), "code=true")

    def test_impossible_comparison_runs(self):
        self.commit("code", {"src/app.py": "2\n"})
        self.assertEqual(self.decide(), "code=true")
        self.assertEqual(self.decide(api_fails=True), "code=true")
        self.assertEqual(self.decide([("0" * 40, "SUCCESS", "SUCCESS")]), "code=true")
        self.commit("ledger", {"specs/001-a/gates.md": "1\n"})
        self.assertEqual(self.decide(merge=False), "code=true")

    def test_a_push_skips_only_what_the_merge_queue_tested(self):
        queue, commit = "gh-readonly-queue/main/pr-7-abc", "a" * 40
        green = (queue, "success", "success")
        for why, suites, missing, code in (
            ("tested in the queue", [("main", None, None), green], "", "false"),
            ("no queue", [("main", "success", "success"), (None, "success", "success")], "", "true"),
            ("failed", [(queue, "failure", "failure")], "", "true"),
            ("another job failed", [(queue, "failure", "success")], "", "true"),
            ("still running", [(queue, None, "success")], "", "true"),
            ("the pull request's run tested it", [(queue, "success", "skipped")], "", "false"),
            ("skipped in a failed run", [(queue, "failure", "skipped")], "", "true"),
            ("not included", [(queue, "success", None), ("main", "success", "success")], "", "true"),
            ("no result", [], "", "true"),
            ("suites unavailable", [green], "check-suites", "true"),
            ("checks unavailable", [green], "check-runs", "true"),
        ):
            with self.subTest(why), tempfile.TemporaryDirectory(dir=self.tmp) as tmp:
                for name, answer in (
                    ("check-suites", {"check_suites": [{"id": i, "app": {"slug": "github-actions"}, "head_branch": branch,
                                                        "conclusion": run} for i, (branch, run, _) in enumerate(suites)]}),
                    ("check-runs", {"check_runs": [{"conclusion": project, "check_suite": {"id": i}}
                                                   for i, (_, _, project) in enumerate(suites)]}),
                ):
                    if name != missing:
                        Path(tmp, name).write_text(json.dumps(answer), encoding="utf-8")
                self.assertEqual(self.answered(tmp, f"repos/octo/repo/commits/{commit}/", GITHUB_EVENT_NAME="push",
                                               GITHUB_SHA=commit)[0], f"code={code}")

    def answered(self, folder, prefix, **env):
        """Run the step on the checked-out commit; `gh api` returns the file in `folder` that is named like the path
        after `prefix`, with `-` for `/`."""
        gh = Path(folder, "gh")
        gh.write_text(f'#!/bin/bash\npath="${{2%%\\?*}}"\npath="${{path#{prefix}}}"\n'
                      f'cat "{Path(folder).as_posix()}/${{path//\\//-}}"\n', encoding="utf-8", newline="\n")
        gh.chmod(0o755)
        script, output = Path(folder, "step.sh"), Path(folder, "output")
        script.write_text(run_script(step_block(self.job, "Compare with the base and the last green commit")),
                          encoding="utf-8", newline="\n")
        output.write_text("", encoding="utf-8")
        result = subprocess.run(
            [shutil.which("bash"), "-e", script.as_posix()], cwd=self.origin, capture_output=True, text=True, timeout=60,
            env={**os.environ, "PATH": f"{folder}{os.pathsep}{os.environ['PATH']}", "GITHUB_REPOSITORY": "octo/repo",
                 "GITHUB_SERVER_URL": "https://github.com", "GITHUB_OUTPUT": output.as_posix(), **env})
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        return (*output.read_text(encoding="utf-8").split(), result.stdout)

    def test_the_queue_skips_only_what_a_green_run_of_the_pull_request_tested(self):
        """#481: the queue ran everything again, although `main` hadn't moved since the pull request's run."""
        pull = {"head": {"ref": "feature", "repo": {"id": 1}}, "base": {"repo": {"id": 1}}}
        fork = {**pull, "head": {"ref": "feature", "repo": {"id": 2}}}
        origin = {"id": 5, "head_branch": "feature", "repository_id": 1, "head_repository_id": 1}
        run = {"event": "pull_request", "path": ".github/workflows/ci.yml", "conclusion": "success"}
        ref = "refs/heads/gh-readonly-queue/main/pr-7-" + "a" * 40
        for why, change, code in (
            ("tested", {}, "false"),
            ("an older run with the same files", {"artifacts": [{**origin, "id": 4}, origin], "runs-4": {**run, "event": "push"}},
             "false"),
            ("no proof for these files", {"artifacts": []}, "true"),
            ("proof expired", {"expired": True}, "true"),
            ("another pull request", {"artifacts": [{**origin, "head_branch": "other"}]}, "true"),
            ("a fork's branch of the same name", {"artifacts": [{**origin, "head_repository_id": 2}]}, "true"),
            ("the pull request is from a fork", {"pulls-7": fork}, "true"),
            ("another workflow", {"runs-5": {**run, "path": ".github/workflows/other.yml"}}, "true"),
            ("another event", {"runs-5": {**run, "event": "workflow_dispatch"}}, "true"),
            ("another job failed", {"runs-5": {**run, "conclusion": "failure"}}, "true"),
            ("canceled", {"runs-5": {**run, "conclusion": "cancelled"}}, "true"),
            ("rerun not finished", {"runs-5": {**run, "conclusion": None}}, "true"),
            ("no pull request in the ref", {"ref": "refs/heads/main"}, "true"),
            ("pull request unavailable", {"pulls-7": None}, "true"),
            ("artifacts unavailable", {"artifacts": None}, "true"),
            ("run unavailable", {"runs-5": None}, "true"),
        ):
            with self.subTest(why), tempfile.TemporaryDirectory(dir=self.tmp) as tmp:
                case = {"ref": ref, "pulls-7": pull, "artifacts": [origin], "runs-5": run, "expired": False, **change}
                found = case["artifacts"]
                for name, answer in {
                    "pulls-7": case["pulls-7"], "actions-runs-4": case.get("runs-4"), "actions-runs-5": case["runs-5"],
                    "actions-artifacts": None if found is None else {
                        "artifacts": [{"expired": case["expired"], "workflow_run": r} for r in found]},
                }.items():
                    if answer is not None:
                        Path(tmp, name).write_text(json.dumps(answer), encoding="utf-8")
                got, *_, log = self.answered(tmp, "repos/octo/repo/", GITHUB_EVENT_NAME="merge_group", GITHUB_REF=case["ref"])
                self.assertEqual(got, f"code={code}")
                self.assertEqual("https://github.com/octo/repo/actions/runs/5" in log, code == "false")

    def test_the_key_names_every_tested_file_but_not_specs(self):
        def key(message, files):
            self.commit(message, files)
            with tempfile.TemporaryDirectory(dir=self.tmp) as tmp:
                return self.answered(tmp, "", GITHUB_EVENT_NAME="merge_group", GITHUB_REF="")[1]

        first = key("code", {"src/app.py": "2\n"})
        self.assertRegex(first, r"^key=[0-9a-f]{64}$")
        self.assertEqual(key("ledger", {"specs/001-a/gates.md": "1\n", "specs/001-a/\u00e4.md": "1\n"}), first)
        keys = [first, key("edit", {"src/app.py": "3\n"}), key("workflow", {".github/workflows/ci.yml": "x\n"}),
                key("similar name", {"specs.py": "1\n"}), key("nested", {"src/specs/a.py": "1\n"})]
        self.assertEqual(len(set(keys)), len(keys))
        self.assertEqual(key("back", {"specs.py": None, "src/specs/a.py": None, ".github/workflows/ci.yml": None,
                                      "src/app.py": "2\n"}), first)

    def test_the_proof_is_stored_last_and_only_after_real_tests(self):
        steps = re.findall(r"^      - name: .*\n(?:        .*\n|\n)*", job_block("Project checks"), re.M)
        for step in steps[-2:]:
            self.assertIn("if: github.event_name == 'pull_request' && needs.changes.outputs.code == 'true'\n", step)
        self.assertIn("name: tested-${{ needs.changes.outputs.key }}\n", steps[-1])
        self.assertFalse([step for step in steps[:-2] if "tested-" in step or "continue-on-error" in step])

    def test_the_documented_collecting_job_accepts_a_skip_only_when_changes_said_so(self):
        guide = (ROOT / "docs/setup.md").read_text(encoding="utf-8")
        recipe = textwrap.dedent(re.search(r"^ *jq -e --arg event .*?<<< \"\$JOBS\"$", guide, re.M | re.S)[0])
        for event, changes, code, build, passes in (
            ("pull_request", "success", "false", "skipped", True), ("push", "success", "false", "skipped", True),
            ("push", "success", "true", "success", True), ("merge_group", "skipped", "", "success", True),
            ("push", "success", "false", "failure", False), ("push", "success", "true", "skipped", False),
            ("push", "failure", "", "skipped", False), ("push", "success", "false", "cancelled", False),
            ("merge_group", "skipped", "", "skipped", False), ("pull_request", "skipped", "", "success", False),
        ):
            with self.subTest(event=event, changes=changes, code=code, build=build):
                jobs = json.dumps({"changes": {"result": changes}, "build": {"result": build}, "lint": {"result": "success"}})
                result = subprocess.run([shutil.which("bash"), "-c", recipe], capture_output=True, text=True,
                                        env={**os.environ, "EVENT": event, "CODE": code, "JOBS": jobs})
                self.assertEqual(result.returncode == 0, passes, result.stderr)

    def test_harness_checks_use_the_changed_files_gate(self):
        harness = job_block("Harness checks")
        self.assertIn("\n    needs: changes\n", harness)
        self.assertIn("\n    if: ${{ !cancelled() && needs.changes.outputs.harness != 'false' }}\n", harness)
        # Without the files that aren't listed, a test that needs one of them fails.
        self.assertIn("sparse-checkout: ${{ env.HARNESS_FILES }}\n          sparse-checkout-cone-mode: false\n",
                      step_block(harness, "Check out"))
        # "/*" would hide such a failure in the template's CI (#607). A project may list what it wants.
        if os.environ.get("GITHUB_REPOSITORY") == "PerfectThymeTech/agentic-engineering":
            self.assertNotIn("/*", HARNESS_FILES)

    def test_harness_checks_run_if_one_of_their_files_differs_from_the_default_branch(self):
        self.commit("harness", {"tooling/a.py": "1\n", "docs/setup.md": "1\n", ".github/a.yml": "1\n"})
        self.git("branch", "-f", "main", "feature")
        self.git("branch", "parent", "main")
        for why, harness, files, options in (
            ("product", "false", {"src/app.py": "2\n", "docs/a.md": "1\n", "src/tooling/a.py": "1\n"}, {}),
            ("tests", "true", {"tooling/a.py": "2\n"}, {}),
            ("workflow", "true", {"src/app.py": "2\n", ".github/a.yml": "2\n"}, {}),
            ("one document", "true", {"docs/setup.md": "2\n"}, {}),
            ("moved away", "true", {"tooling/a.py": None, "src/a.py": "1\n"}, {}),
            ("a listed file is new", "true", {"AGENTS.md": "1\n"}, {}),
            ("only specs", "false", {"specs/001-a/spec.md": "2\n"}, {}),
            ("every file counts in the template", "true", {"src/app.py": "2\n"}, {"HARNESS_FILES": "/tooling/\n/*\n"}),
            ("default branch unavailable", "true", {"src/app.py": "2\n"}, {"DEFAULT_BRANCH": "gone"}),
            ("direct push", "true", {"src/app.py": "2\n"}, {"GITHUB_EVENT_NAME": "push"}),
        ):
            with self.subTest(why):
                self.git("checkout", "-q", "-B", "feature", "main")
                self.commit(why, files)
                self.assertEqual(self.decide(output="harness", **options), f"harness={harness}")

        def behind(ahead, **options):
            self.git("checkout", "-q", "-B", "parent", "main")
            self.commit("ahead", ahead)
            self.git("checkout", "-q", "-B", "feature", "parent")
            self.commit("product", {"src/app.py": "2\n"})
            return self.decide(output="harness", **options)

        for ahead, harness in (({"src/b.py": "1\n"}, "false"), ({"tooling/a.py": "2\n"}, "true")):
            with self.subTest("in the queue, or on another pull request's branch", ahead=ahead):
                self.assertEqual(behind(ahead, merge=False, GITHUB_EVENT_NAME="merge_group"), f"harness={harness}")
                self.assertEqual(behind(ahead, base="parent"), f"harness={harness}")

    def test_dependent_jobs_run_when_the_decision_is_missing(self):
        self.assertIn("\n    if: github.event_name != 'workflow_dispatch'\n", self.job)
        jobs = re.findall(r"^  [\w-]+:\n(?:    .*\n|\n)+", CI.split("\njobs:\n", 1)[1], re.M)
        users = [job for job in jobs if "needs.changes." in job]
        self.assertTrue(users, "no job uses the decision")
        for job in users:
            with self.subTest(job.splitlines()[0].strip()):
                condition = re.search(r"^    if: (.*)$", job, re.M)
                self.assertIsNotNone(condition)
                # An always-running job may use the decision in its steps to collect results.
                if condition.group(1) in ("always()", "${{ always() }}"):
                    continue
                self.assertRegex(condition.group(1), r"!cancelled\(\)|always\(\)")
                self.assertRegex(condition.group(1), r"needs\.changes\.outputs\.(code|harness) != 'false'")


class PowerShellLintTests(unittest.TestCase):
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



class AzureEnvironmentTests(unittest.TestCase):
    """azure.yml: without a preview place, a pull request gets no failed run and no comment."""

    ONLY_MAIN = {"branch_policies": [{"type": "branch", "name": "main"}]}

    def setUp(self):
        workflow = ROOT / ".github/workflows/azure.yml"
        if not workflow.exists():
            self.skipTest("this project has removed azure.yml")
        self.step = step_block(workflow.read_text(encoding="utf-8"), "Find the pull request and check the GitHub environments")
        for tool in ("bash", "jq"):
            if not shutil.which(tool):
                if os.environ.get("GITHUB_ACTIONS") == "true":
                    self.fail(f"{tool} is required in CI")
                self.skipTest(f"{tool} is not installed")

    def decide(self, environments, event="pull_request", changed="infra/app/main.tf"):
        """Runs the step with a stand-in for `gh`. `environments` are names with their branch rules; None: GitHub fails."""
        answers = {"pulls": [{"number": 7, "head": {"sha": "commit"}}], "pulls_7_files": [{"filename": changed}]}
        if environments is not None:
            answers["environments"] = {"environments": [{"name": name} for name in environments]}
            answers.update({f"environments_{name.lower()}_deployment-branch-policies": rule for name, rule in environments.items()})
        with tempfile.TemporaryDirectory() as tmp:
            for name, answer in answers.items():
                Path(tmp, f"{name}.json").write_text(json.dumps(answer), encoding="utf-8")
            gh = Path(tmp, "gh")
            gh.write_text("""#!/bin/bash
query=.
while (($#)); do
  case "$1" in repos/*) url="${1#repos/octo/repo/}" ;; --jq) query="$2"; shift ;; esac
  shift
done
url="${url%%\\?*}"
jq -r "${query}" "${ANSWERS}/${url//\\//_}.json" | tr -d '\\r'; exit "${PIPESTATUS[0]}"  # On Windows, jq writes CRLF.
""", encoding="utf-8", newline="\n")
            gh.chmod(0o755)
            script, output = Path(tmp, "step.sh"), Path(tmp, "output")
            script.write_text(run_script(self.step), encoding="utf-8", newline="\n")
            output.touch()
            result = subprocess.run(
                [shutil.which("bash"), "-e", script.as_posix()], capture_output=True, text=True, timeout=60,
                env={**os.environ, "PATH": f"{tmp}{os.pathsep}{os.environ['PATH']}", "ANSWERS": Path(tmp).as_posix(),
                     "GITHUB_REPOSITORY": "octo/repo", "GITHUB_REPOSITORY_OWNER": "octo", "GITHUB_REF_NAME": "main",
                     "GITHUB_OUTPUT": output.as_posix(), "APP": "infra/example", "COMMIT": "commit",
                     "EVENT": event, "BRANCH": "feature"})
            return result.returncode, output.read_text(encoding="utf-8").splitlines()

    def test_a_missing_preview_place_ends_quietly(self):
        for changed in ("infra/app/main.tf", "infra/base/main.tf"):
            with self.subTest(changed):
                self.assertEqual(self.decide({"int": self.ONLY_MAIN}, changed=changed), (0, []))

    def test_an_existing_preview_place_starts(self):
        for name in ("preview-1", "Preview-1"):  # GitHub ignores upper and lower case here
            with self.subTest(name):
                self.assertEqual(self.decide({"int": self.ONLY_MAIN, name: self.ONLY_MAIN}), (0, ["pr=7", "copy=preview-1"]))
        self.assertEqual(self.decide({"preview-1": self.ONLY_MAIN}, changed="infra/base/main.tf"), (0, ["pr=7", "result=not testable here"]))

    def test_a_wrong_rule_or_a_failed_request_still_stops(self):
        for rule in ({"branch_policies": []}, {"branch_policies": [{"type": "branch", "name": "*"}]},
                     {"branch_policies": [{"type": "tag", "name": "main"}]}):
            with self.subTest(rule):
                self.assertEqual(self.decide({"preview-1": rule}), (1, ["pr=7"]))
                self.assertEqual(self.decide({"int": rule, "preview-1": self.ONLY_MAIN}), (1, ["pr=7"]))
        self.assertNotEqual(self.decide(None)[0], 0)

    def test_int_still_needs_its_environment(self):
        self.assertEqual(self.decide({"int": self.ONLY_MAIN}, event="push"), (0, ["copy=app"]))
        self.assertEqual(self.decide({}, event="push"), (1, []))


if __name__ == "__main__":
    unittest.main()
