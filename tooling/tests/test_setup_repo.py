import os
import subprocess
import tempfile
import unittest
from pathlib import Path


SCRIPT = Path(__file__).resolve().parents[1] / "repo/setup-repo.sh"

# Run setup with a local function in place of the GitHub CLI. Never contact GitHub.
MOCK_SETUP = r'''
gh() {
    case "$*" in
        'label create '*|'repo edit '*) ;;
        'api graphql '*) printf '%s\n' ideas q-a ;;
        'api repos/example/project --jq .owner.type')
            if [[ "${MOCK_OWNER_TYPE:-}" == 'read error' ]]; then return 1; fi
            echo "${MOCK_OWNER_TYPE:-Organization}"
            ;;
        'api repos/example/project --jq '*) echo 'enabled enabled' ;;
        'api --paginate repos/example/project/actions/variables?per_page=100 --jq .variables[] | select(.name == "SDD_INTAKE_ASSIGN") | .value')
            if [[ "${MOCK_INTAKE_READ_FAIL:-}" == 1 ]]; then return 1; fi
            if [[ -n "${MOCK_INTAKE_ASSIGN:-}" ]]; then echo "$MOCK_INTAKE_ASSIGN"; fi
            ;;
        'variable set SDD_INTAKE_ASSIGN --repo example/project --body '*) echo "$*" >>"${MOCK_VAR_LOG:-/dev/null}" ;;
        'api --paginate repos/example/project/actions/variables?per_page=100 --jq .variables[] | select(.name == "SDD_AUTO_CONTINUE") | .value')
            if [[ -n "${MOCK_AUTO_CONTINUE:-}" ]]; then echo "$MOCK_AUTO_CONTINUE"; fi
            ;;
        'variable set SDD_AUTO_CONTINUE --repo example/project --body '*) echo "$*" >>"${MOCK_VAR_LOG:-/dev/null}" ;;
        'api --paginate repos/example/project/actions/variables?per_page=100 --jq .variables[] | select(.name == "SDD_TRIAGE") | .value') echo "${MOCK_TRIAGE:-}" ;;
        'variable set SDD_TRIAGE --repo example/project --body '*) echo "$*" >>"${MOCK_VAR_LOG:-/dev/null}" ;;
        'api --paginate repos/example/project/actions/variables?per_page=100 --jq .variables[] | select(.name == "GH_AW_DEFAULT_MAX_DAILY_AI_CREDITS") | "  \(.value) (unchanged)"')
            if [[ "${MOCK_AI_LIMIT:-}" == 'read error' ]]; then return 1; fi
            if [[ -n "${MOCK_AI_LIMIT:-}" ]]; then echo "$MOCK_AI_LIMIT"; fi
            ;;
        'api --paginate repos/example/project/actions/organization-variables?per_page=100 --jq .variables[] | select(.name == "GH_AW_DEFAULT_MAX_DAILY_AI_CREDITS") | "  \(.value) (unchanged)"')
            if [[ "${MOCK_ORG_AI_LIMIT:-}" == 'read error' || "${MOCK_OWNER_TYPE:-}" == User ]]; then return 1; fi
            if [[ -n "${MOCK_ORG_AI_LIMIT:-}" ]]; then echo "$MOCK_ORG_AI_LIMIT"; fi
            ;;
        'api -X POST repos/example/project/actions/variables -f name=GH_AW_DEFAULT_MAX_DAILY_AI_CREDITS -f value=15000'|\
        'variable set GH_AW_DEFAULT_MAX_DAILY_AI_CREDITS --repo example/project --body '*)
            echo "$*" >>"${MOCK_VAR_LOG:-/dev/null}"
            ;;
        'api repos/example/project/actions/permissions --jq '*)
            if [[ "${MOCK_ACTIONS_POLICY:-}" == 'read error' ]]; then return 1; fi
            echo "${MOCK_ACTIONS_POLICY:-true all}"
            ;;
        'api repos/example/project/rulesets?includes_parents=false&per_page=100')
            python3 -c 'import json; print(json.dumps(
                [{"name": f"unrelated {n}", "id": n} for n in range(1, 31)]
                + [{"name": "main: SDD protection", "id": 31},
                   {"name": "tags: admins only", "id": 32}]))'
            ;;
        'api -X PUT repos/example/project/rulesets/31 --input '*'/main.json'|\
        'api -X PUT repos/example/project/rulesets/32 --input '*'/tags.json')
            if [[ "${MOCK_RULESETS_FAIL:-}" == 1 ]]; then
                echo '{"message":"temporary error"}' >&2
                return 1
            fi
            ;;
        'api -X PATCH repos/example/project '*)
            if [[ "$*" == *' --input -' ]]; then cat >/dev/null; fi
            ;;
        'api -X PATCH repos/example/project/copilot/code-review/settings '*|\
        'api -X PATCH repos/example/project/code-scanning/default-setup '*|\
        'api -X PUT repos/example/project/actions/permissions/workflow '*|\
        'api -X PUT repos/example/project/actions/permissions/fork-pr-contributor-approval '*|\
        'api -X PUT repos/example/project/private-vulnerability-reporting'|\
        'api -X PUT repos/example/project/immutable-releases') ;;
        'api -X PUT repos/example/project/actions/permissions '*) echo "$*" >>"${MOCK_LOG:-/dev/null}" ;;
        'repo view example/project --json templateRepository '*)
            if [[ "${MOCK_TEMPLATE:-}" == 'error' ]]; then return 1; fi
            echo "${MOCK_TEMPLATE:-}"
            ;;
        'api repos/owner/template/contents/specs --jq '*) printf '%s\n' README.md 037-template-feature 038-other-feature ;;
        'api repos/owner/template/contents/.specify/assessments --jq '*) echo 003-template-idea ;;
        'api repos/owner/nofeatures/contents/specs --jq '*) echo 'gh: Not Found (HTTP 404)'; return 1 ;;
        'api repos/owner/nofeatures/contents/.specify/assessments --jq '*) echo 003-template-idea ;;
        'api repos/owner/unreadable/contents/'*) echo 'gh: Server Error (HTTP 502)'; return 1 ;;
        *) printf 'Unexpected gh call: %s\n' "$*" >&2; return 1 ;;
    esac
}
source "$0"
'''


MOCK_ENABLE = r'''
gh() {
    case "$*" in
        'secret list --repo example/project '*) printf '%s\n' COPILOT_GITHUB_TOKEN GH_AW_AGENT_TOKEN ;;
        'api repos/example/project --jq '*) echo 'User public' ;;
        'repo view example/project --json defaultBranchRef '*) echo main ;;
        'api repos/example/project/contents/.github/workflows/'*'.lock.yml?ref=main --silent') ;;
        'variable set AGENTIC_WORKFLOWS --repo example/project --body on') echo 'turned on' ;;
        *) printf 'Unexpected gh call: %s\n' "$*" >&2; return 1 ;;
    esac
}
source "$0"
'''


class EnableAgenticWorkflowsTest(unittest.TestCase):
    def test_turns_on_in_a_public_repository_without_an_option(self):
        """#502: it asked for the old Copilot Automations, which GitHub doesn't list in a public repository."""
        for options, code in (([], 0), (["--skip-automations"], 0), (["--delete-automations"], 2)):
            with self.subTest(options=options):
                result = subprocess.run(
                    ["bash", "-c", MOCK_ENABLE, str(SCRIPT.with_name("enable-agentic-workflows.sh")), *options, "example/project"],
                    capture_output=True, text=True)
                self.assertEqual((result.returncode, "turned on" in result.stdout), (code, code == 0), result.stderr)


class SetupRepoTest(unittest.TestCase):
    def run_setup(self, **env):
        result = subprocess.run(
            ["bash", "-c", MOCK_SETUP, str(SCRIPT), "example/project"],
            capture_output=True, text=True, env={**os.environ, **env},
        )
        self.assertEqual(result.returncode, 0, result.stderr)
        return result.stdout, result.stderr

    def test_intake_assignment_variable_keeps_the_current_value_or_sets_the_requested_one(self):
        with tempfile.TemporaryDirectory() as tmp:
            log = Path(tmp) / "calls.txt"
            for current, requested, expected, logged in (
                ("", "", "auto", "variable set SDD_INTAKE_ASSIGN --repo example/project --body auto"),
                ("manual", "", "manual (unchanged)", ""),
                ("AUTO", "", "AUTO (unchanged)", ""),
                ("auto", "Manual", "Manual", "variable set SDD_INTAKE_ASSIGN --repo example/project --body Manual"),
                ("manual", "sometimes", "auto", "variable set SDD_INTAKE_ASSIGN --repo example/project --body auto"),
            ):
                with self.subTest(current=current, requested=requested):
                    log.write_text("")
                    output, stderr = self.run_setup(MOCK_INTAKE_ASSIGN=current, SDD_INTAKE_ASSIGN=requested,
                                                    MOCK_VAR_LOG=str(log))
                    section = output.split("== Intake assignment (repository variable SDD_INTAKE_ASSIGN)\n", 1)[1]
                    self.assertEqual(section.splitlines()[0], f"  {expected}")
                    self.assertEqual([line for line in log.read_text().splitlines() if "SDD_INTAKE_ASSIGN" in line],
                                     [logged] if logged else [])
                    self.assertEqual("must be 'auto' or 'manual'" in stderr, requested == "sometimes")

    def test_automatic_continuation_is_off_unless_turned_on(self):
        with tempfile.TemporaryDirectory() as tmp:
            log = Path(tmp) / "calls.txt"
            for current, requested, expected, logged in (
                ("", "", "off", "variable set SDD_AUTO_CONTINUE --repo example/project --body off"),
                ("on", "", "on (unchanged)", ""),
                ("off", "on", "on", "variable set SDD_AUTO_CONTINUE --repo example/project --body on"),
                ("on", "always", "off", "variable set SDD_AUTO_CONTINUE --repo example/project --body off"),
            ):
                with self.subTest(current=current, requested=requested):
                    log.write_text("")
                    output, stderr = self.run_setup(MOCK_AUTO_CONTINUE=current, SDD_AUTO_CONTINUE=requested,
                                                    SDD_INTAKE_ASSIGN="", MOCK_VAR_LOG=str(log))
                    section = output.split("== Automatic continuation (repository variable SDD_AUTO_CONTINUE)\n", 1)[1]
                    self.assertEqual(section.splitlines()[0], f"  {expected}")
                    self.assertEqual([line for line in log.read_text().splitlines() if "SDD_AUTO_CONTINUE" in line],
                                     [logged] if logged else [])
                    self.assertEqual("must be 'off' or 'on'" in stderr, requested == "always")

    def test_review_triage_keeps_on_request_and_replaces_an_unknown_value(self):
        for current, expected in (("", "auto"), ("on-request", "on-request (unchanged)"), ("sometimes", "auto")):
            with self.subTest(current=current):
                output, stderr = self.run_setup(MOCK_TRIAGE=current)
                section = output.split("== Review triage (repository variable SDD_TRIAGE)\n", 1)[1]
                self.assertEqual(section.splitlines()[0], f"  {expected}")
                self.assertEqual("must be 'auto' or 'on-request'" in stderr, current == "sometimes")

    def test_the_daily_ai_limit_is_set_only_when_none_exists(self):
        with tempfile.TemporaryDirectory() as tmp:
            log = Path(tmp) / "calls.txt"
            for owner, current, organization, expected, warning, creates in (
                ("Organization", "", "", "  15000", "", True),
                ("User", "", "", "  15000", "", True),
                ("Organization", "  5000 (unchanged)", "read error", "  5000 (unchanged)", "", False),
                ("Organization", "", "  20000 (unchanged)", "  20000 (unchanged)", "", False),
                ("Organization", "", "  (unchanged)", "  (unchanged)", "", False),
                ("Organization", "read error", "", None, "couldn't read the GH_AW_DEFAULT_MAX_DAILY_AI_CREDITS variable", False),
                ("Organization", "", "read error", None, "couldn't read the organization GH_AW_DEFAULT_MAX_DAILY_AI_CREDITS variable", False),
                ("read error", "", "", None, "couldn't verify the repository owner type", False),
            ):
                with self.subTest(owner=owner, current=current, organization=organization):
                    log.write_text("")
                    output, stderr = self.run_setup(MOCK_OWNER_TYPE=owner, MOCK_AI_LIMIT=current,
                                                    MOCK_ORG_AI_LIMIT=organization, MOCK_VAR_LOG=str(log))
                    if expected:
                        self.assertIn(f"GH_AW_DEFAULT_MAX_DAILY_AI_CREDITS)\n{expected}\n", output)
                    if warning:
                        self.assertIn(f"{warning}; left unchanged", stderr)
                    else:
                        self.assertEqual(stderr, "")
                    self.assertEqual([line for line in log.read_text().splitlines() if "AI_CREDITS" in line],
                                     ["api -X POST repos/example/project/actions/variables -f name=GH_AW_DEFAULT_MAX_DAILY_AI_CREDITS -f value=15000"] * creates)

    def test_intake_assignment_leaves_the_existing_value_alone_when_lookup_fails(self):
        with tempfile.TemporaryDirectory() as tmp:
            log = Path(tmp) / "calls.txt"
            log.write_text("")
            output, stderr = self.run_setup(MOCK_INTAKE_ASSIGN="manual", MOCK_INTAKE_READ_FAIL="1",
                                            SDD_INTAKE_ASSIGN="", MOCK_VAR_LOG=str(log))
            self.assertEqual([line for line in log.read_text().splitlines() if "SDD_INTAKE_ASSIGN" in line], [],
                             "A failed read is not an absent setting")
            self.assertIn("couldn't read the SDD_INTAKE_ASSIGN variable; left unchanged", stderr)
            self.assertIn("Variables: set SDD_INTAKE_ASSIGN to 'auto' or 'manual'", output)

    def test_intake_assignment_honors_an_explicit_override_when_lookup_fails(self):
        with tempfile.TemporaryDirectory() as tmp:
            log = Path(tmp) / "calls.txt"
            _, stderr = self.run_setup(MOCK_INTAKE_ASSIGN="auto", MOCK_INTAKE_READ_FAIL="1",
                                       SDD_INTAKE_ASSIGN="manual", MOCK_VAR_LOG=str(log))
            self.assertEqual([line for line in log.read_text().splitlines() if "SDD_INTAKE_ASSIGN" in line],
                             ["variable set SDD_INTAKE_ASSIGN --repo example/project --body manual"])
            self.assertIn("using the explicit override", stderr)

    def test_sha_pinning_keeps_the_existing_actions_policy(self):
        with tempfile.TemporaryDirectory() as tmp:
            log = Path(tmp) / "calls.txt"
            for allowed in ("selected", "local_only", "all"):
                with self.subTest(allowed=allowed):
                    log.write_text("")
                    self.run_setup(MOCK_ACTIONS_POLICY=f"true {allowed}", MOCK_LOG=str(log))
                    self.assertIn(f"-F enabled=true -f allowed_actions={allowed} -F sha_pinning_required=true", log.read_text())
            log.write_text("")
            output, stderr = self.run_setup(MOCK_ACTIONS_POLICY="false null", MOCK_LOG=str(log))
            self.assertEqual(log.read_text(), "", "Actions that are turned off stay off")
            self.assertIn("GitHub Actions are turned off", stderr)
            self.assertIn("allow actions (the SDD checks and the agentic workflows need them)", output)

    def test_sha_pinning_skips_unreadable_or_incomplete_actions_policy(self):
        with tempfile.TemporaryDirectory() as tmp:
            log = Path(tmp) / "calls.txt"
            for policy in ("read error", "true null"):
                with self.subTest(policy=policy):
                    log.write_text("")
                    output, stderr = self.run_setup(MOCK_ACTIONS_POLICY=policy, MOCK_LOG=str(log))
                    self.assertEqual(log.read_text(), "", "Do not write an unknown policy")
                    self.assertIn("could not read the Actions policy; left unchanged", stderr)
                    self.assertIn("select 'Require actions to be pinned to a full-length commit SHA'", output)

    def test_updates_repository_rulesets_beyond_the_default_page(self):
        output, stderr = self.run_setup()
        self.assertEqual(stderr, "")
        self.assertIn("updated 'main: SDD protection' (31)", output)
        self.assertIn("updated 'tags: admins only' (32)", output)

    def test_failed_ruleset_updates_print_the_manual_import_paths(self):
        output, _ = self.run_setup(MOCK_RULESETS_FAIL="1")
        manual = output.split("== Manual steps (not performed by this script)\n", 1)[1]
        for filename in ("main.json", "tags.json"):
            with self.subTest(filename=filename):
                self.assertRegex(manual, rf"import \S*tooling/repo/rulesets/{filename} under Settings > Rules > Rulesets\.")

    def test_flags_only_the_template_history_in_a_repository_created_from_it(self):
        with tempfile.TemporaryDirectory() as root:
            for path in ("specs/037-template-feature", "specs/001-own-feature", ".specify/assessments/003-template-idea"):
                Path(root, path).mkdir(parents=True)
            output, stderr = self.run_setup(MOCK_TEMPLATE="owner/template", SETUP_REPO_ROOT=root)
            self.assertIn("2 feature or assessment directories came from owner/template", stderr)
            manual = output.split("== Manual steps (not performed by this script)\n", 1)[1]
            self.assertIn("git rm -r specs/037-template-feature .specify/assessments/003-template-idea,", manual)
            self.assertNotIn("001-own-feature", manual)
            output, _ = self.run_setup()
            self.assertIn("not created from a template", output)
    def test_template_history_distinguishes_absent_from_unreadable(self):
        with tempfile.TemporaryDirectory() as root:
            Path(root, ".specify/assessments/003-template-idea").mkdir(parents=True)
            output, stderr = self.run_setup(MOCK_TEMPLATE="owner/nofeatures", SETUP_REPO_ROOT=root)
            self.assertIn("1 feature or assessment directories came from owner/nofeatures", stderr)
            self.assertNotIn("couldn't read", stderr)
            output, stderr = self.run_setup(MOCK_TEMPLATE="owner/unreadable", SETUP_REPO_ROOT=root)
            self.assertIn("couldn't read specs .specify/assessments in owner/unreadable", stderr)
            self.assertNotIn("none left", output)
            self.assertIn("Check that specs .specify/assessments holds no directories copied from owner/unreadable", output)
    def test_template_lookup_failure_is_not_reported_as_no_template(self):
        output, stderr = self.run_setup(MOCK_TEMPLATE="error")
        self.assertIn("couldn't tell whether example/project was created from a template", stderr)
        self.assertNotIn("not created from a template", output)
        self.assertIn("If this repository was created from a template, check that specs/", output)